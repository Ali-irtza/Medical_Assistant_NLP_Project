from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def test_recruiter_can_ask_and_inspect_evidence_without_token(monkeypatch):
    for key in ('HF_TOKEN', 'HF_MODEL', 'ALLOW_GENERATION', 'MEDIBOT_INDEX_PATH'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('MEDIBOT_ENABLE_GALE', 'false')
    app = AppTest.from_file(APP, default_timeout=20).run()
    assert not app.exception
    assert app.title[0].value == 'MediBot'
    app.button(key="example_0").click().run()
    assert not app.exception
    assert len(app.chat_message) == 2
    assert any('20 seconds' in item.value for item in app.markdown)
    assert any(item.label == 'Inspect retrieved evidence' for item in app.expander)
    app.button(key="clear").click().run()
    assert not app.exception
    assert len(app.chat_message) == 0
    app.radio[0].set_value('Local PDF collection').run()
    assert not app.exception
    assert any('No local PDF index' in item.value for item in app.info)
