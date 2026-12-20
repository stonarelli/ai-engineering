"""Exercise the real session routes and prompt pipeline with an offline LLM."""

import io
import json

import pytest
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.config import MAX_TURNS
from app.dependencies import get_estimation_service, get_session_store
from app.main import app
from app.schemas.estimation import EstimationResult
from app.services.estimation import EstimationService
from app.sessions.models import ProjectMetadata
from app.sessions.store import SessionStore
from tests.conftest import FakeLLMWrapper, make_canned_result


@pytest.fixture
async def api(fake_wrapper, monkeypatch):
    store = SessionStore(max_turns=MAX_TURNS)
    service = EstimationService(
        llm_wrapper=fake_wrapper,
        exact_cache=None,
        semantic_cache=None,
        openai_client=None,
        metadata_extractor_model="gpt-4o-mini",
    )
    monkeypatch.setitem(app.dependency_overrides, get_session_store, lambda: store)
    monkeypatch.setitem(app.dependency_overrides, get_estimation_service, lambda: service)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def new_session(api: AsyncClient) -> str:
    response = await api.post("/sessions")
    assert response.status_code == 201
    return f"/sessions/{response.json()['session_id']}"


async def estimate(api: AsyncClient, path: str, transcript: str, pdf: bytes | None = None):
    parts = [("transcript", (None, transcript))]
    if pdf is not None:
        parts.append(("attachments", ("scope.pdf", pdf, "application/pdf")))
    response = await api.post(f"{path}/estimate", files=parts)
    assert response.status_code == 200, response.text
    return response.json()["result"]


async def test_two_turns_refresh_project_metadata(api: AsyncClient, fake_wrapper: FakeLLMWrapper):
    first = ProjectMetadata(
        project_name="Nimbus", assumed_team_size=3, mentioned_technologies=["React"]
    )
    fake_wrapper.add_turn(metadata=first)
    fake_wrapper.add_turn(
        metadata=ProjectMetadata(
            assumed_team_size=4,
            mentioned_technologies=["React", "Stripe"],
            agreed_scope="CRM + billing",
        )
    )
    path = await new_session(api)
    await estimate(api, path, "Build Nimbus, a CRM in React with three developers.")
    assert (await api.get(path)).json()["metadata"] == first.model_dump()

    await estimate(api, path, "We now have four developers. Add Stripe billing to the React CRM.")
    system = fake_wrapper.chat_calls[2]["messages"][0]["content"]
    block = system.split("<project_metadata>")[1].split("</project_metadata>")[0]
    assert json.loads(block) == first.model_dump(exclude_defaults=True)
    assert (await api.get(path)).json()["metadata"] == {
        "project_name": "Nimbus",
        "assumed_team_size": 4,
        "mentioned_technologies": ["React", "Stripe"],
        "agreed_scope": "CRM + billing",
    }


def billing_pdf() -> bytes:
    """One page of selectable text, using the same PDF dependency as the service."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=500, height=300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 30 200 Td (Require Stripe recurring billing.) Tj ET")
    page.replace_contents(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


async def test_pdf_content_changes_estimate(api: AsyncClient, fake_wrapper, monkeypatch):
    # The fake prices the requirement in the prompt, independently of request order.
    complete = fake_wrapper.complete_structured_chat

    def price_scope(*, messages, response_model, **kwargs):
        result, meta = complete(messages=messages, response_model=response_model, **kwargs)
        if (
            response_model is EstimationResult
            and "Stripe recurring billing" in messages[-1]["content"]
        ):
            result = make_canned_result(total_cost_eur=30_000)
        return result, meta

    monkeypatch.setattr(fake_wrapper, "complete_structured_chat", price_scope)
    transcript = "Estimate a CRM for our sales team."
    baseline = await estimate(api, await new_session(api), transcript)
    expanded = await estimate(api, await new_session(api), transcript, billing_pdf())
    assert baseline["total_cost_eur"] == 25_000
    assert expanded["total_cost_eur"] == 30_000


async def test_eight_turns_limit_actual_llm_history(api: AsyncClient, fake_wrapper):
    path = await new_session(api)
    prior = []
    for n in range(1, 9):
        result = await estimate(api, path, f"Turn {n}: refine the CRM project estimate.")
        estimation, extraction = fake_wrapper.chat_calls[-2:]
        assert extraction["response_model"] == "ProjectMetadata"
        assert estimation["response_model"] == "EstimationResult"
        system, *history, current = estimation["messages"]
        assert system["role"] == "system"
        assert current["role"] == "user" and f"Turn {n}:" in current["content"]
        assert history == prior[-2 * MAX_TURNS :]
        prior.extend(
            [
                current,
                {"role": "assistant", "content": EstimationResult(**result).model_dump_json()},
            ]
        )
    assert (await api.get(path)).json()["message_count"] == 2 * MAX_TURNS
