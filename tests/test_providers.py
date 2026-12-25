import json

import httpx
import pytest

from medibot_app.core import Hit, Passage, answer_question
from medibot_app.providers import DEFAULT_MODEL, ModelServiceError, make_generator


def install_mock_api(monkeypatch, handler):
    """Exercise the real Groq SDK and JSON wire format without network calls."""
    import groq
    real_client = groq.Groq
    seen = {}
    def factory(**kwargs):
        seen.update(kwargs)
        return real_client(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(groq, 'Groq', factory)
    return seen


def test_groq_adapter_sends_evidence_history_and_strict_schema(monkeypatch):
    seen_request = {}
    def handler(request):
        seen_request.update(json.loads(request.content))
        assert request.url.host == 'api.groq.com'
        return httpx.Response(200, json={
            'id': 'test', 'object': 'chat.completion', 'created': 0, 'model': DEFAULT_MODEL,
            'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {
                'role': 'assistant', 'content': '{"answer":"Text [1]","citations":[1],"answerable":true}',
                'reasoning': 'Private provider field that must not be returned.'}}]})
    seen_client = install_mock_api(monkeypatch, handler)
    generate = make_generator('test-only', history=[{'role': 'user', 'content': 'Prior topic'}])
    hit = Hit(Passage('1', 'Test article', 'Original software fixture.', 'Test source', page=9), 1.)
    result = generate('Current question', [hit])
    payload = json.loads(seen_request['messages'][1]['content'])
    assert payload['question'] == 'Current question'
    assert payload['evidence'][0]['text'] == 'Original software fixture.'
    assert payload['evidence'][0]['page'] == 9
    assert payload['prior_conversation'][0]['content'] == 'Prior topic'
    assert seen_request['model'] == DEFAULT_MODEL
    assert seen_request['reasoning_effort'] == 'low'
    assert seen_request['include_reasoning'] is False
    assert seen_request['max_completion_tokens'] == 2048
    assert seen_request['response_format']['json_schema']['strict'] is True
    assert seen_client['timeout'] == 45 and seen_client['max_retries'] == 0
    assert 'Private provider' not in result


def test_missing_key_does_not_create_a_fake_generator():
    assert make_generator('   ') is None


@pytest.mark.parametrize('status,code', [(401, 'authentication'), (403, 'permission'),
    (402, 'credits'), (429, 'rate_limit'), (404, 'model'), (400, 'request'), (413, 'context'), (503, 'unavailable')])
def test_provider_errors_are_redacted_and_not_retried(monkeypatch, status, code):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={'error': {'message': 'sensitive provider response', 'type': 'test'}})
    install_mock_api(monkeypatch, handler)
    with pytest.raises(ModelServiceError) as caught:
        make_generator('test-only')('question', [])
    assert caught.value.code == code
    assert 'sensitive' not in str(caught.value)
    assert len(calls) == 1


def test_rate_limit_reaches_chat_without_leaking_provider_response(book, monkeypatch):
    _, _, retriever = book
    install_mock_api(monkeypatch, lambda request: httpx.Response(429, json={'error': {'message': 'sensitive response'}}))
    result = answer_question('What is diabetes?', retriever, make_generator('test-only'))
    assert result.status == 'generation_failed'
    assert 'Groq' in result.text and 'limit' in result.text
    assert 'sensitive' not in result.text and not result.citations
