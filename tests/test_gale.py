import pytest

from medibot_app.gale import build_book_index, fetch_pdf


def test_user_misspelling_finds_the_correct_article(book):
    _, _, retriever = book
    hits = retriever.search('what is diabeties?')
    assert hits[0].passage.title == 'Diabetes mellitus'
    assert hits[0].passage.page == 1


def test_fever_question_searches_gale_not_a_small_demo(book):
    _, _, retriever = book
    hits = retriever.search('how to cure fever?')
    assert hits[0].passage.title == 'Fever' and hits[0].passage.page == 2


def test_typo_correction_does_not_break_correct_terms(book):
    _, _, retriever = book
    assert retriever.search('What is asthma?')[0].passage.title == 'Asthma'
    assert retriever.search('xylophonicunicorn') == []


def test_checksum_verifies_the_supplied_book_without_network(book):
    pdf, config, _ = book
    assert fetch_pdf(pdf, config) == pdf
    with pytest.raises(ValueError, match='checksum'):
        fetch_pdf(pdf, {**config, 'sha256': 'wrong'})


def test_invalid_input_does_not_publish_an_index(book, tmp_path):
    pdf, config, _ = book
    target = tmp_path / 'invalid.sqlite'
    with pytest.raises(ValueError, match='page count'):
        build_book_index(pdf, target, {**config, 'pdf_pages': 99})
    assert not target.exists()


def test_query_operators_cannot_mutate_the_database(book):
    _, _, retriever = book
    assert isinstance(retriever.search('"diabetes" OR "fever"; DROP TABLE passages; --'), list)
    assert retriever.search('fever')[0].passage.page == 2
    assert not hasattr(retriever, 'passages')


def test_treatment_question_prioritizes_that_section(book):
    import sqlite3
    _, _, retriever = book
    with sqlite3.connect(retriever.path) as database:
        database.execute("INSERT INTO passages(title,text,page,chunk,title_key) VALUES (?,?,?,?,?)",
                         ('Fever', 'Fever treatment. This original fixture section discusses treatment as a test marker.', 2, 2, 'fever'))
    result = retriever.search('how to cure fever?')
    assert result[0].passage.title == 'Fever'
    assert result[0].passage.text.startswith('Fever treatment.')
