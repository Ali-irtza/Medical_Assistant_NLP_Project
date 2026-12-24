"""PDF ingestion and FAISS search with JSON metadata, without pickle loading."""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re

from medibot_app.core import Hit, Passage, load_passages

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def chunk_text(text: str, size: int = 700, overlap: int = 100) -> list[str]:
    if size <= overlap or overlap < 0:
        raise ValueError("Chunk size must exceed nonnegative overlap")
    text = re.sub(r"\s+", " ", text).strip()
    chunks = []
    for start in range(0, len(text), size - overlap):
        chunks.append(text[start:start + size])
        if start + size >= len(text):
            break
    return chunks


def pdf_passages(directory: Path) -> list[Passage]:
    from pypdf import PdfReader
    result = []
    for path in sorted(directory.glob("*.pdf")):
        reader = PdfReader(path)
        for page_number, page in enumerate(reader.pages, 1):
            for chunk_number, text in enumerate(chunk_text(page.extract_text() or ""), 1):
                result.append(Passage(f"{path.stem}-p{page_number}-c{chunk_number}",
                                      path.stem, text, path.name, page=page_number))
    if not result:
        raise ValueError("No text found in PDFs. Add text-based PDFs; scanned pages require OCR first.")
    return result


def build_index(documents: list[Passage], destination: Path, model_name: str = EMBEDDING_MODEL, embedder=None):
    import faiss
    import numpy as np
    if embedder is None:
        from sentence_transformers import SentenceTransformer
        embedder = SentenceTransformer(model_name)
    model = embedder
    vectors = np.asarray(model.encode([d.text for d in documents], normalize_embeddings=True), dtype="float32")
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    destination.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(destination / "index.faiss"))
    metadata = json.dumps([asdict(d) for d in documents], ensure_ascii=False, indent=2)
    (destination / "passages.json").write_text(metadata, encoding="utf-8")
    (destination / "manifest.json").write_text(json.dumps({
        "model": model_name, "count": len(documents), "dimension": int(vectors.shape[1]),
        "metadata_sha256": hashlib.sha256(metadata.encode()).hexdigest(),
        "index_sha256": hashlib.sha256((destination / "index.faiss").read_bytes()).hexdigest()
    }, indent=2), encoding="utf-8")


class SemanticRetriever:
    def __init__(self, directory: Path, minimum_score: float = .4, embedder=None):
        import faiss
        manifest = json.loads((directory / "manifest.json").read_text())
        for filename, key in (("passages.json", "metadata_sha256"), ("index.faiss", "index_sha256")):
            if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != manifest[key]:
                raise ValueError("Index files do not match manifest; rebuild the local index")
        self.passages = load_passages(directory / "passages.json")
        self.index = faiss.read_index(str(directory / "index.faiss"))
        if self.index.ntotal != len(self.passages) or self.index.ntotal != manifest["count"] or self.index.d != manifest["dimension"]:
            raise ValueError("Index and passage metadata do not match")
        if embedder is None:
            from sentence_transformers import SentenceTransformer
            embedder = SentenceTransformer(manifest["model"])
        self.model = embedder
        if self.model.get_sentence_embedding_dimension() != self.index.d:
            raise ValueError("Embedding model dimensions do not match")
        self.minimum_score = minimum_score

    def search(self, question: str, k: int = 3):
        import numpy as np
        vector = np.asarray(self.model.encode([question], normalize_embeddings=True), dtype="float32")
        scores, indices = self.index.search(vector, min(k, len(self.passages)))
        return [Hit(self.passages[int(idx)], float(score)) for score, idx in zip(scores[0], indices[0])
                if idx >= 0 and score >= self.minimum_score]
