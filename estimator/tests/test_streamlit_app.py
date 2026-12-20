"""Exercise Streamlit against FastAPI with the offline estimator."""

from pathlib import Path
from urllib.parse import urlsplit

import httpx
from streamlit.testing.v1 import AppTest

from app.sessions.models import ProjectMetadata
from tests.test_sessions_attachments import _docx_bytes


def test_conversation_ui(monkeypatch, conversational_client, fake_wrapper):
    client, store = conversational_client

    def local_api(method, url, **kwargs):
        kwargs.pop("timeout")
        return client.request(method, urlsplit(url).path, **kwargs)

    monkeypatch.setattr(httpx, "request", local_api)
    fake_wrapper.add_turn(metadata=ProjectMetadata(project_name="Nimbus"))
    ui = AppTest.from_file(
        str(Path(__file__).parents[1] / "streamlit_app.py"), default_timeout=45
    ).run()
    assert not ui.exception
    first = ui.session_state["session_id"]
    assert len(store) == 1
    ui.text_area[0].set_value("Queremos estimar el proyecto Nimbus para ventas.")
    ui.file_uploader[0].set_value(
        [
            ("a.docx", _docx_bytes(["Primero"]), "application/octet-stream"),
            ("b.docx", _docx_bytes(["Segundo"]), "application/octet-stream"),
        ]
    )
    ui.main.button[0].click().run()
    assert not ui.exception
    assert not ui.error
    assert ui.session_state["session_id"] == first
    assert "Nimbus" in ui.sidebar.json[0].value
    assert ui.sidebar.metric[0].value == "1 / 6"
    assert ui.session_state["result"]
    prompt = fake_wrapper.chat_calls[0]["messages"][-1]["content"]
    assert "Primero" in prompt and "Segundo" in prompt
    assert not ui.file_uploader[0].value
    ui.text_area[0].set_value("Ahora incluí un módulo de facturación.")
    ui.main.button[0].click().run()
    assert ui.sidebar.metric[0].value == "2 / 6"
    assert "attachment:" not in fake_wrapper.chat_calls[2]["messages"][-1]["content"]
    assert len(store) == 1

    ui.text_area[0].set_value("Borrador pendiente")
    ui.file_uploader[0].upload("draft.pdf", b"draft", "application/pdf")
    ui.sidebar.button[0].click().run()
    assert not ui.exception
    assert ui.session_state["session_id"] != first
    assert len(store) == 2
    assert not ui.session_state["result"]
    assert not ui.text_area[0].value
    assert not ui.file_uploader[0].value
    assert "Nimbus" not in ui.sidebar.json[0].value
    assert ui.sidebar.metric[0].value == "0 / 6"
