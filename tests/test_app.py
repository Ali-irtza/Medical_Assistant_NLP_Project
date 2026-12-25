from pathlib import Path
import json

from streamlit.testing.v1 import AppTest

from medibot_app import gale, providers

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def test_no_credentials_gives_a_clear_setup_state_without_extra_modes(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', '')
    monkeypatch.setenv('HF_TOKEN', 'obsolete-token-must-not-enable-chat')
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    assert app.title[0].value == 'MediBot'
    assert len(app.radio) == 0 and len(app.toggle) == 0
    assert len(app.checkbox) == 0 and len(app.sidebar) == 0
    assert app.chat_input[0].disabled
    assert any('AI connection' in item.value for item in app.error)


def test_the_actual_chat_flow_always_generates_an_answer(book, monkeypatch):
    _, _, retriever = book
    monkeypatch.setenv('GROQ_API_KEY', 'test-only')
    monkeypatch.setattr(gale, 'ensure_gale_collection', lambda: retriever)
    calls = []
    def factory(token, model='', history=None):
        def generate(question, hits, **kwargs):
            calls.append({'question': question, 'title': hits[0].passage.title, 'history': history})
            return json.dumps({'answer': 'This explanation is grounded in the selected encyclopedia article. [1]', 'citations': [1]})
        return generate
    monkeypatch.setattr(providers, 'make_generator', factory)
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    app.chat_input[0].set_value('what is diabeties?').run()
    assert not app.exception and len(app.chat_message) == 2
    assert calls[0]['title'] == 'Diabetes mellitus'
    assert any(item.value.startswith('This explanation') for item in app.markdown)
    assert any(exp.label == 'Sources' for exp in app.expander)
    assert not app.radio and not app.toggle and not app.checkbox
    app.chat_input[0].set_value('how to cure fever?').run()
    assert not app.exception and len(app.chat_message) == 4
    assert calls[-1]['title'] == 'Fever'
    assert calls[-1]['history']
    app.button[0].click().run()
    assert not app.exception and not app.chat_message
