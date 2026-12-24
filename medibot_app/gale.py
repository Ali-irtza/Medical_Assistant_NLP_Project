"""Fetch the owner-supplied PDF and build a private, disk-based FTS5 index.

Only provenance and application code belong in Git. The PDF and full text stay in
ignored local storage. Public answers export brief previews, not full passages.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import time
import urllib.request

from medibot_app.core import Hit, Passage, ROOT, tokens
from medibot_app.indexing import chunk_text

INDEX_VERSION = 2
MAX_DOWNLOAD = 80 * 1024 * 1024


def source_config():
    return json.loads((ROOT / "data/gale_source.json").read_text())


def checksum(path: Path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def fetch_pdf(destination: Path, config: dict, *, timeout=120):
    if destination.exists():
        if checksum(destination) != config["sha256"]:
            raise ValueError("The existing PDF does not match the configured source checksum")
        return destination
    if not config["url"].startswith("https://"):
        raise ValueError("An HTTPS source is required")
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix="gale-download-", suffix=".part", dir=destination.parent)
    os.close(handle)
    temp = Path(temp_name)
    started = time.monotonic()
    try:
        request = urllib.request.Request(config["url"], headers={"User-Agent": "MediBot/1.0 PDF retrieval"})
        with urllib.request.urlopen(request, timeout=30) as response, temp.open("wb") as output:
            total = 0
            while block := response.read(1024 * 1024):
                total += len(block)
                if total > MAX_DOWNLOAD or time.monotonic() - started > timeout:
                    raise ValueError("PDF download exceeded its size or time budget")
                output.write(block)
        if temp.stat().st_size != config["bytes"] or checksum(temp) != config["sha256"]:
            raise ValueError("The remote PDF changed; review its provenance before updating the checksum")
        with temp.open("rb") as stream:
            if not stream.read(5).startswith(b"%PDF-"):
                raise ValueError("Source is not a PDF")
        temp.replace(destination)
        return destination
    finally:
        temp.unlink(missing_ok=True)


def page_sections(page, inherited_title):
    """Keep the book's two columns and article headings in reading order."""
    import pymupdf
    events = []
    middle = page.rect.width / 2
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:
        if "lines" not in block:
            continue
        for line in block["lines"]:
            if tuple(line.get("dir", (1, 0))) != (1., 0.):
                continue
            x0, y0, x1, y1 = line["bbox"]
            if y0 < 45 or y1 > page.rect.height - 35:
                continue
            text = "".join(span["text"] for span in line["spans"]).strip()
            if not text:
                continue
            heading = any(14.3 <= span["size"] <= 15.5 for span in line["spans"])
            events.append((0 if (x0 + x1) / 2 < middle else 1, y0, x0, text, heading))
    events.sort(key=lambda event: event[:3])
    sections, lines = [], []
    title = inherited_title
    previous_heading = False
    for _, _, _, text, heading in events:
        if heading:
            if previous_heading:
                title += " " + text
            else:
                if lines:
                    sections.append((title, "\n".join(lines)))
                title, lines = text, [text]
            previous_heading = True
        else:
            lines.append(text)
            previous_heading = False
    if lines:
        sections.append((title, "\n".join(lines)))
    return sections, title


def build_book_index(pdf_path: Path, destination: Path, config: dict, progress=None):
    import pymupdf
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix="gale-index-", suffix=".sqlite", dir=destination.parent)
    os.close(handle)
    temp = Path(temp_name)
    page_count = text_pages = chunks = 0
    try:
        with pymupdf.open(pdf_path) as document, closing(sqlite3.connect(temp)) as database:
            if document.page_count != config["pdf_pages"]:
                raise ValueError("PDF page count does not match the configured source")
            database.execute("CREATE VIRTUAL TABLE passages USING fts5(title, text, page UNINDEXED, chunk UNINDEXED, title_key UNINDEXED, tokenize='porter unicode61')")
            database.execute("CREATE TABLE metadata (value TEXT NOT NULL)")
            with database:
                title = config["title"]
                for number, page in enumerate(document, 1):
                    sections, title = page_sections(page, title)
                    page_chunks = 0
                    for entry, raw_text in sections:
                        text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", raw_text)
                        for piece in chunk_text(text, size=1000, overlap=150):
                            page_chunks += 1
                            database.execute("INSERT INTO passages(title, text, page, chunk, title_key) VALUES (?, ?, ?, ?, ?)",
                                             (entry, piece, number, page_chunks, " ".join(tokens(entry))))
                    page_count += 1
                    text_pages += bool(page_chunks)
                    chunks += page_chunks
                    if progress and (number % 250 == 0 or number == document.page_count):
                        progress(number, document.page_count)
                metadata = {"version": INDEX_VERSION, "title": config["title"], "edition": config["edition"],
                            "publication_year": config["publication_year"], "url": config["url"],
                            "sha256": config["sha256"], "pdf_pages": page_count,
                            "text_pages": text_pages, "chunks": chunks}
                if not chunks:
                    raise ValueError("No readable text was found")
                database.execute("INSERT INTO metadata(value) VALUES (?)", (json.dumps(metadata),))
                database.execute("INSERT INTO passages(passages) VALUES ('optimize')")
        temp.replace(destination)
        return metadata
    finally:
        temp.unlink(missing_ok=True)


class SQLiteBookRetriever:
    scope_hint = "Try a general medical reference question, or check the encyclopedia directly."

    def __init__(self, path: Path):
        self.path = path.resolve()
        with self.connect() as database:
            self.metadata = json.loads(database.execute("SELECT value FROM metadata").fetchone()[0])
        if self.metadata["version"] != INDEX_VERSION:
            raise ValueError("Rebuild the book index for this application version")

    def connect(self):
        # Each request owns a read-only connection; shared Streamlit sessions do not share cursors.
        return closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True))

    def search(self, question: str, k: int = 3):
        terms = list(dict.fromkeys(tokens(question)))[:16]
        if not terms or k <= 0:
            return []
        # Quoting normalized words prevents user-supplied FTS expressions or SQL.
        quoted = ['"' + term + '"' for term in terms]
        statements = [" AND ".join(quoted), " OR ".join(quoted)]
        rows = []
        select = "SELECT page, chunk, text, bm25(passages, 5.0, 1.0), snippet(passages, 1, '', '', ' … ', 32), title FROM passages WHERE passages MATCH ? "
        definition = bool(re.match(r"^(what (is|are)|define|definition of)\b", question.strip(), re.I)) or len(terms) <= 2
        with self.connect() as database:
            if definition:
                rows = database.execute(select + "AND (title_key = ? OR title_key = ?) ORDER BY CAST(page AS INTEGER), CAST(chunk AS INTEGER) LIMIT 40",
                                        (statements[0], " ".join(terms), " ".join(terms) + "s")).fetchall()
            if not rows:
                for expression in statements:
                    rows = database.execute(select + "ORDER BY bm25(passages, 5.0, 1.0) LIMIT 40", (expression,)).fetchall()
                    if rows:
                        break
        hits, seen = [], set()
        for page, chunk, text, rank, preview, title in rows:
            if page in seen:
                continue
            seen.add(page)
            passage = Passage(id=f"gale-p{page}-c{chunk}", title=title or f"Encyclopedia reference · PDF page {page}",
                              text=text, source=f"{self.metadata['title']}, {self.metadata['edition']} ({self.metadata['publication_year']})",
                              page=page, url=self.metadata["url"], restricted=True, preview=preview)
            hits.append(Hit(passage, round(-rank, 5)))
            if len(hits) >= k:
                break
        return hits


def ensure_gale_collection(*, cache_dir: Path | None = None, allow_download=True):
    config = source_config()
    base = cache_dir or ROOT / "vectorstore/gale"
    index_path = base / "book.sqlite"
    if index_path.exists():
        try:
            existing = SQLiteBookRetriever(index_path)
        except ValueError:
            existing = None
        if existing and existing.metadata.get("sha256") == config["sha256"]:
            return existing
    pdf_path = ROOT / "data/private/gale-encyclopedia-of-medicine-3rd-edition.pdf"
    if not pdf_path.exists() and not allow_download:
        raise FileNotFoundError("The Gale PDF is not present; download it with the setup command")
    fetch_pdf(pdf_path, config)
    build_book_index(pdf_path, index_path, config)
    return SQLiteBookRetriever(index_path)
