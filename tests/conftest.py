from pathlib import Path

import pymupdf
import pytest

from medibot_app.gale import SQLiteBookRetriever, build_book_index, checksum


@pytest.fixture
def book(tmp_path):
    """Original test text: no Gale download or model call occurs in CI."""
    pdf = tmp_path / 'fixture.pdf'
    document = pymupdf.open()
    entries = [
        ('Diabetes mellitus', 'This original fixture describes a condition involving blood sugar regulation. It exists only for software testing, not as medical advice.'),
        ('Fever', 'This original fixture covers a symptom and describes why its underlying cause matters. It is a software test document rather than medical guidance. These additional original words exercise the long quotation guard in the answer validator.'),
        ('Asthma', 'This original fixture covers a breathing condition. It supplies an independent article for citation selection tests.')
    ]
    for title, line in entries:
        page = document.new_page()
        page.insert_text((50, 65), title, fontsize=14.9)
        page.insert_textbox((50, 90, 500, 500), line)
    document.save(pdf)
    document.close()
    config = {'title': 'Fixture reference', 'edition': 'test edition', 'publication_year': 2006,
              'url': 'https://example.com/reference.pdf', 'pdf_pages': len(entries),
              'bytes': pdf.stat().st_size, 'sha256': checksum(pdf)}
    index = tmp_path / 'book.sqlite'
    build_book_index(pdf, index, config)
    return pdf, config, SQLiteBookRetriever(index)
