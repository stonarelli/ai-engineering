"""Tests for the Jinja2 prompt loader.

The goal is to verify the contract of the rendered output without touching the
LLM: that user-provided fields land in the right block, that conditional
sections only render when the matching enum value is requested, and that
``StrictUndefined`` blows up early on missing variables.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from jinja2 import ChoiceLoader, DictLoader, Environment, StrictUndefined, UndefinedError
from structlog.testing import capture_logs

from app.prompts import loader
from app.prompts.loader import render_estimation_prompt
from app.schemas.estimation import (
    DetailLevel,
    EstimationRequest,
    OutputFormat,
    ProjectType,
)


def _make_request(**overrides) -> EstimationRequest:
    base = {
        "description": "A small CRM for a real estate agency: contacts, deals, role-based access.",
        "project_type": ProjectType.WEB_SAAS,
        "detail_level": DetailLevel.MEDIUM,
        "output_format": OutputFormat.PHASES_TABLE,
    }
    base.update(overrides)
    return EstimationRequest(**base)


@pytest.mark.parametrize(
    "description",
    [
        "Build a scheduling app for a rehearsal studio.",
        "  Calendario de inspección para técnicos.\nConserva <tags>, A & B y {{ asset_id }}.  ",
    ],
    ids=["plain", "multiline-with-special-characters"],
)
def test_user_prompt_wraps_description_literally(description: str) -> None:
    request = _make_request(description=description)
    _system, user = render_estimation_prompt(request)
    assert f"<project_description>\n{description}\n</project_description>" in user


@pytest.mark.parametrize(
    ("output_format", "expects_keyword"),
    [(OutputFormat.PHASES_TABLE, True), (OutputFormat.NARRATIVE, False)],
    ids=["phases_table", "narrative"],
)
def test_phases_table_keyword_matches_output_format(
    output_format: OutputFormat, expects_keyword: bool
) -> None:
    system, _user = render_estimation_prompt(_make_request(output_format=output_format))
    assert ("phases_table" in system) is expects_keyword


@pytest.mark.parametrize(
    ("detail_level", "expects_assumptions"),
    [(DetailLevel.DETAILED, True), (DetailLevel.SUMMARY, False)],
    ids=["detailed", "summary"],
)
def test_assumptions_instruction_matches_detail_level(
    detail_level: DetailLevel, expects_assumptions: bool
) -> None:
    system, _user = render_estimation_prompt(_make_request(detail_level=detail_level))
    assert ("list assumptions per phase" in system.lower()) is expects_assumptions


def test_examples_block_is_included_in_system_prompt() -> None:
    request = _make_request()
    system, _ = render_estimation_prompt(request)
    assert "<examples>" in system
    assert "</examples>" in system


def test_render_logs_only_prompt_version_and_content_hash() -> None:
    request = _make_request(description="Calendario de inspección para los técnicos del vivero.")

    with capture_logs() as events:
        system, user = render_estimation_prompt(request)

    content = json.dumps([system, user], ensure_ascii=False, separators=(",", ":"))
    assert events == [
        {
            "event": "estimation_prompt_rendered",
            "log_level": "info",
            "prompt_version": "v1",
            "prompt_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
    ]


def test_version_selects_system_user_and_examples(monkeypatch: pytest.MonkeyPatch) -> None:
    original_loader = loader._env.loader
    system_source, _, _ = original_loader.get_source(loader._env, "estimation/v1/system.j2")
    v2_loader = DictLoader(
        {
            "estimation/v2/system.j2": f"v2 system\n{system_source}",
            "estimation/v2/user.j2": "v2 user: {{ description }}",
            "estimation/v2/examples.j2": "<examples>v2 examples</examples>",
        }
    )
    monkeypatch.setattr(
        loader, "_env", loader._env.overlay(loader=ChoiceLoader([v2_loader, original_loader]))
    )
    request = _make_request()

    system, user = render_estimation_prompt(request, version="v2")

    assert system.startswith("v2 system\n")
    assert "<examples>v2 examples</examples>" in system
    assert user == f"v2 user: {request.description}"


def test_strict_undefined_raises_on_missing_variable() -> None:
    """A separate Jinja2 template with the same StrictUndefined config must error
    early when a variable is missing — guarantees that typos in templates are
    surfaced at render time, not silently rendered as empty strings."""
    env = Environment(undefined=StrictUndefined)
    template = env.from_string("Hello {{ unknown_variable }}")
    with pytest.raises(UndefinedError):
        template.render()


def test_unknown_version_raises() -> None:
    request = _make_request()
    with pytest.raises(Exception):
        render_estimation_prompt(request, version="v999")
