import json
from types import SimpleNamespace

from medibot_app.core import Hit, Passage
from medibot_app.providers import make_generator


def test_hugging_face_adapter_receives_question_and_evidence(monkeypatch):
    import huggingface_hub
    seen = {}
    class Client:
        def __init__(self, **kwargs):
            seen['client_args'] = kwargs
        def chat_completion(self, **kwargs):
            seen['request'] = kwargs
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"answer":"Text [1]","citations":[1]}'))])
    monkeypatch.setattr(huggingface_hub, 'InferenceClient', Client)
    generate = make_generator('test-only', 'model-id', history=[{'role': 'user', 'content': 'Prior topic'}])
    hit = Hit(Passage('1', 'Test article', 'Original software fixture.', 'Test source', page=9), 1.)
    generate('Current question', [hit])
    payload = json.loads(seen['request']['messages'][1]['content'])
    assert payload['question'] == 'Current question'
    assert payload['evidence'][0]['text'] == 'Original software fixture.'
    assert payload['evidence'][0]['page'] == 9
    assert payload['prior_conversation'][0]['content'] == 'Prior topic'
    assert seen['request']['model'] == 'model-id'
    assert seen['client_args']['timeout'] == 45


def test_missing_token_does_not_create_a_fake_generator():
    assert make_generator('') is None


def test_provider_errors_are_redacted(monkeypatch):
    import huggingface_hub
    import pytest
    from medibot_app.providers import ModelServiceError, DEFAULT_MODEL
    class Client:
        def __init__(self, **kwargs): pass
        def chat_completion(self, **kwargs):
            assert kwargs['model'] == DEFAULT_MODEL
            exc = RuntimeError('sensitive provider response')
            exc.response = SimpleNamespace(status_code=403)
            raise exc
    monkeypatch.setattr(huggingface_hub, 'InferenceClient', Client)
    with pytest.raises(ModelServiceError) as caught:
        make_generator('test-only')('question', [])
    assert caught.value.code == 'permission'
    assert 'sensitive' not in str(caught.value)
