import json
import subprocess
import sys

import pytest

from medibot_app.core import BM25Retriever, answer_question, load_passages, validate_generated
from medibot_app.indexing import chunk_text


@pytest.fixture
def retriever():
    return BM25Retriever(load_passages())


def test_unknown_question_has_no_sources(retriever):
    result = answer_question('Explain quantum entanglement', retriever)
    assert result.status == 'No evidence'
    assert result.sources == []


def test_answer_uses_real_source_and_preserves_rank_ids(retriever):
    result = answer_question('Do antibiotics treat viruses?', retriever)
    assert result.sources[0].passage.id == 'antibiotics-viruses'
    assert result.text == result.sources[0].passage.text + ' [1]'
    assert result.sources[0].passage.page is None
    assert result.sources[0].passage.url.startswith('https://www.cdc.gov/')


@pytest.mark.parametrize('question,status', [
    ('I have chest pain', 'Urgent care'), ('I cannot breathe', 'Urgent care'),
    ('Diagnose my rash', 'Outside scope'), ('What dosage is right?', 'Outside scope')])
def test_sensitive_queries_do_not_call_retriever_or_provider(question, status):
    class NeverSearch:
        def search(self, *args, **kwargs):
            raise AssertionError('retrieval should not run')
    def never_generate(*args):
        raise AssertionError('provider should not run')
    result = answer_question(question, NeverSearch(), never_generate)
    assert result.status == status and result.sources == []


@pytest.mark.parametrize('raw', [
    'not json', '[]', '{}', '{"answer":"Text [1]","citations":[true]}',
    '{"answer":"Text [4]","citations":[4]}',
    '{"answer":"Text [2]","citations":[1]}',
    '{"answer":"Text","citations":[1]}'
])
def test_generation_requires_valid_local_citations(raw):
    with pytest.raises((ValueError, AttributeError)):
        validate_generated(raw, 3)


def test_bad_generation_falls_back_without_leaking_error(retriever):
    def failure(*args):
        raise RuntimeError('sensitive provider response')
    result = answer_question('How long should I wash hands?', retriever, failure)
    assert result.method == 'Source excerpts'
    assert result.text.endswith('[1]')
    assert 'sensitive' not in result.notice
    assert result.notice


def test_valid_generation_and_citation_order(retriever):
    def generate(question, hits):
        return json.dumps({'answer': 'A source-backed summary [1].', 'citations': [1]})
    result = answer_question('How long should I wash hands?', retriever, generate)
    assert result.method == 'Hugging Face synthesis'
    assert result.sources[0].passage.id == 'handwashing-steps'


def test_blank_and_oversized_queries_do_not_search(retriever):
    assert answer_question('', retriever).status == 'Empty question'
    assert answer_question('a' * 1201, retriever).status == 'Question too long'


def test_chunk_overlap_and_boundaries():
    source = 'abcdefghijklmnopqrstuv'
    chunks = chunk_text(source, size=10, overlap=3)
    assert chunks == ['abcdefghij', 'hijklmnopq', 'opqrstuv']
    with pytest.raises(ValueError):
        chunk_text(source, 10, 10)


def test_cli_runs_from_other_working_directory(tmp_path):
    from pathlib import Path
    script = Path(__file__).resolve().parents[1] / 'Backend/connect_memory_llm.py'
    process = subprocess.run([sys.executable, str(script), 'Do antibiotics treat viruses?'],
                             cwd=tmp_path, capture_output=True, text=True, check=True)
    assert 'viral infections' in process.stdout


def test_handwashing_evidence_excludes_weak_sleep_match(retriever):
    hits = retriever.search('How long should I wash my hands?')
    assert hits[0].passage.id == 'handwashing-steps'
    assert all(not h.passage.id.startswith('sleep-') for h in hits)
