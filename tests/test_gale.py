"""The public test suite builds an original two-page fixture, never downloads Gale."""
from pathlib import Path
import json

import pymupdf
import pytest

from medibot_app.core import answer_question
from medibot_app.gale import SQLiteBookRetriever, build_book_index, checksum, fetch_pdf


@pytest.fixture
def book(tmp_path):
    pdf = tmp_path / 'fixture.pdf'
    document = pymupdf.open()
    for number, line in enumerate([
        'Alpha reference. Alpha knowledge is described in this original test document. These sample words test retrieval and safe previews without reproducing an encyclopedia.',
        'Beta reference. Beta facts are described on the second page. This is a separate original fixture passage for page number and search tests.'
    ]):
        page = document.new_page()
        page.insert_text((50, 65), 'Alphas' if number == 0 else 'Beta', fontsize=14.9)
        page.insert_textbox((50, 90, 500, 500), line)
    document.save(pdf)
    document.close()
    config = {'title': 'Fixture reference', 'edition': 'test edition', 'publication_year': 2006,
              'url': 'https://example.com/reference.pdf', 'pdf_pages': 2,
              'bytes': pdf.stat().st_size, 'sha256': checksum(pdf)}
    index = tmp_path / 'book.sqlite'
    build_book_index(pdf, index, config)
    return pdf, config, SQLiteBookRetriever(index)


def test_book_search_preserves_pdf_page_and_stays_on_disk(book):
    pdf, config, retriever = book
    assert retriever.metadata['text_pages'] == 2
    hits = retriever.search('What is beta?')
    assert hits[0].passage.page == 2
    assert hits[0].passage.restricted
    assert retriever.search('xylophonicunicorn') == []
    assert not hasattr(retriever, 'passages')


def test_public_book_responses_and_exports_only_contain_brief_previews(book):
    _, _, retriever = book
    result = answer_question('alpha beta', retriever)
    assert result.method == 'Gale reference search'
    assert result.status == 'References found'
    assert sum(len(hit.passage.text.replace('…', '').split()) for hit in result.sources) <= 24
    assert all(hit.passage.preview == '' for hit in result.sources)
    exported = json.dumps(result.to_dict())
    assert 'These sample words test retrieval' not in exported


def test_existing_pdf_checksum_is_verified_without_network(book):
    pdf, config, _ = book
    assert fetch_pdf(pdf, config) == pdf
    with pytest.raises(ValueError, match='checksum'):
        fetch_pdf(pdf, {**config, 'sha256': 'wrong'})


def test_bad_book_page_count_does_not_publish_an_index(book, tmp_path):
    pdf, config, _ = book
    destination = tmp_path / 'wrong.sqlite'
    with pytest.raises(ValueError, match='page count'):
        build_book_index(pdf, destination, {**config, 'pdf_pages': 99})
    assert not destination.exists()


def test_book_generation_must_paraphrase_and_keep_safe_source_previews(book):
    _, _, retriever = book
    copied = retriever.search('alpha')[0].passage.text
    result = answer_question('alpha', retriever, lambda q, h: json.dumps({'answer': copied + ' [1]', 'citations': [1]}))
    assert result.method == 'Gale reference search' and result.notice
    result = answer_question('alpha', retriever, lambda q, h: json.dumps({'answer': 'This fixture discusses a named reference concept. [1]', 'citations': [1]}))
    assert result.method == 'Hugging Face synthesis'
    assert sum(len(hit.passage.text.split()) for hit in result.sources) <= 25


def test_book_query_operators_are_treated_as_words(book):
    _, _, retriever = book
    hits = retriever.search('"alpha" OR "beta"; DROP TABLE passages; --')
    assert isinstance(hits, list)
    assert retriever.search('beta')[0].passage.page == 2


def test_book_collection_loads_and_searches_in_streamlit_without_network(book, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from medibot_app import gale
    _, _, retriever = book
    monkeypatch.setenv('MEDIBOT_ENABLE_GALE', 'true')
    monkeypatch.setenv('ALLOW_GENERATION', 'false')
    monkeypatch.setattr(gale, 'ensure_gale_collection', lambda: retriever)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=20).run()
    assert not app.exception
    assert app.radio[0].value == 'Gale encyclopedia'
    app.chat_input[0].set_value('What is beta?').run()
    assert not app.exception
    assert len(app.chat_message) == 2
    assert any('References found' in item.value for item in app.caption)
    app.radio[0].set_value('Public health starter').run()
    assert not app.exception
    assert len(app.chat_message) == 0


def test_exact_article_title_handles_a_plural_heading(book):
    _, _, retriever = book
    hit = retriever.search('What is alpha?')[0]
    assert hit.passage.title == 'Alphas' and hit.passage.page == 1
