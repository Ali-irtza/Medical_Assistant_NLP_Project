import json

import pytest

from medibot_app.core import answer_question, chunk_text, validate_generated


def valid_answer(question, hits, **kwargs):
    return json.dumps({'answer': 'This is a general explanation based on the cited reference. [1]', 'citations': [1], 'answerable': True})


def test_question_produces_answer_before_optional_citations(book):
    _, _, retriever = book
    seen = []
    def generator(question, hits, **kwargs):
        seen.append((question, hits))
        return valid_answer(question, hits)
    result = answer_question('what is diabeties?', retriever, generator)
    assert result.status == 'answered'
    assert result.text.startswith('This is a general explanation')
    assert len(seen) == 1 and seen[0][1][0].passage.title == 'Diabetes mellitus'
    assert result.citations[0].page == 1
    assert "text" not in result.to_dict()["citations"][0]
    assert 'Found encyclopedia references' not in result.text


def test_generation_is_required_and_sources_are_not_an_answer(book):
    _, _, retriever = book
    result = answer_question('What is fever?', retriever, None)
    assert result.status == 'needs_setup'
    assert result.citations == []


def test_provider_failure_never_turns_into_source_listing(book):
    _, _, retriever = book
    def fail(*args, **kwargs):
        raise RuntimeError('secret-token-and-provider-response')
    result = answer_question('What is fever?', retriever, fail)
    assert result.status == 'generation_failed' and result.citations == []
    assert 'secret' not in result.text


def test_bad_response_is_repaired_once(book):
    _, _, retriever = book
    attempts = []
    def generator(question, hits, **kwargs):
        attempts.append(kwargs['feedback'])
        return 'bad json' if len(attempts) == 1 else valid_answer(question, hits)
    result = answer_question('What is fever?', retriever, generator)
    assert result.status == 'answered'
    assert len(attempts) == 2 and attempts[1]


def test_invalid_citations_do_not_reach_users(book):
    _, _, retriever = book
    result = answer_question('What is fever?', retriever,
                             lambda *a, **k: json.dumps({'answer': 'Unverified claim [99]', 'citations': [99]}))
    assert result.status == 'generation_failed' and not result.citations


def test_no_evidence_does_not_call_model(book):
    _, _, retriever = book
    def never(*args, **kwargs):
        raise AssertionError('Model should not be invoked')
    result = answer_question('xylophonicunicorn', retriever, never)
    assert result.status == 'no_evidence'
    assert 'hand hygiene' not in result.text


def test_model_can_abstain_without_fake_citations(book):
    _, _, retriever = book
    result = answer_question('What is fever?', retriever,
                             lambda *a, **k: json.dumps({'answerable': False, 'answer': '', 'citations': []}))
    assert result.status == 'no_evidence' and not result.citations


def test_educational_stroke_question_is_not_treated_as_an_emergency(book):
    _, _, retriever = book
    result = answer_question('What is stroke?', retriever, valid_answer)
    assert result.status != 'safety'


@pytest.mark.parametrize('query', ['I cannot breathe', 'I have chest pain', 'What dosage should I take?'])
def test_urgent_and_dosing_requests_are_routed_before_retrieval(query):
    class NoSearch:
        def search(self, *args, **kwargs):
            raise AssertionError('No retrieval expected')
    assert answer_question(query, NoSearch(), valid_answer).status == 'safety'


def test_followup_search_keeps_the_topic(book):
    _, _, retriever = book
    result = answer_question('What are its symptoms?', retriever, valid_answer, previous_question='Diabetes mellitus')
    assert result.status == 'answered'
    assert result.citations[0].title == 'Diabetes mellitus'


def test_displayed_citation_numbers_match_the_answer(book):
    _, _, retriever = book
    hits = retriever.search('diabetes fever', k=3)
    assert len(hits) >= 2
    class Fixed:
        def search(self, *args, **kwargs):
            return hits
    result = answer_question('Explain these conditions', Fixed(),
                             lambda *a, **k: json.dumps({'answer': 'The second retrieved article supports this explanation. [2]', 'citations': [2]}))
    assert result.status == 'answered' and [c.number for c in result.citations] == [2]
    assert result.citations[0].page == hits[1].passage.page


def test_long_copied_source_is_rejected(book):
    _, _, retriever = book
    hits = retriever.search('fever')
    with pytest.raises(ValueError, match='paraphrase'):
        validate_generated(json.dumps({'answer': hits[0].passage.text + ' [1]', 'citations': [1]}), hits)


def test_chunk_boundaries_preserve_overlap():
    assert chunk_text('abcdefghijklmnopqrstuv', 10, 3) == ['abcdefghij', 'hijklmnopq', 'opqrstuv']
    with pytest.raises(ValueError):
        chunk_text('x', 10, 10)


def test_a_short_shared_phrase_does_not_block_a_valid_answer(book):
    _, _, retriever = book
    hits = retriever.search('fever')
    phrase = ' '.join(hits[0].passage.text.split()[:9])
    result = validate_generated(json.dumps({'answer': phrase + ' An additional paraphrased explanation follows. [1]', 'citations': [1]}), hits)
    assert result is not None


def test_repair_feedback_identifies_the_actual_failure(book, caplog):
    _, _, retriever = book
    feedbacks = []
    def generate(question, hits, *, feedback=''):
        feedbacks.append(feedback)
        if not feedback:
            return json.dumps({'answer': 'Explanation with a conflicting reference. [2]', 'citations': [1]})
        return json.dumps({'answer': 'A fresh explanation of the selected topic. [1]', 'citations': [1]})
    result = answer_question('What is diabetes?', retriever, generate)
    assert result.status == 'answered'
    assert 'without inline citation markers' in feedbacks[1]
    assert 'citation_mismatch' in caplog.text
    assert 'missing inline reference' not in caplog.text


def test_structured_citation_ids_are_rendered_when_inline_markers_are_absent(book):
    _, _, retriever = book
    hits = retriever.search('diabetes')
    text, refs = validate_generated(json.dumps({'answer': 'An original explanation of this topic.', 'citations': [1], 'answerable': True}), hits)
    assert text.endswith('[1]') and refs == [1]


def test_grouped_citation_markers_are_normalized(book):
    _, _, retriever = book
    hits = retriever.search('diabetes fever', k=3)
    assert len(hits) >= 2
    text, refs = validate_generated(json.dumps({'answer': 'Two sources support this explanation. [1, 2]', 'citations': [1, 2]}), hits)
    assert text.endswith('[1] [2]') and refs == [1, 2]


def test_conflicting_inline_ids_are_rejected(book):
    _, _, retriever = book
    with pytest.raises(ValueError, match='citation_mismatch'):
        validate_generated(json.dumps({'answer': 'Conflicting reference. [2]', 'citations': [1]}), retriever.search('diabetes'))
