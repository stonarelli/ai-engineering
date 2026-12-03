"""Streamlit form for the estimator.

Streamlit acts as an HTTP client of the FastAPI service: it submits a typed
``EstimationRequest`` to ``POST /estimate`` and renders the response
text. The endpoint URL is read from ``ESTIMATOR_API_BASE_URL`` (loaded from
the same ``.env`` as the API), so the same UI works against a local uvicorn
or against docker-compose.
"""

from __future__ import annotations

import os

import httpx
import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError

from app.schemas.estimation import (
    DetailLevel,
    EstimationRequest,
    EstimationResponse,
    OutputFormat,
    ProjectType,
)

load_dotenv()

API_BASE_URL = os.getenv("ESTIMATOR_API_BASE_URL", "http://localhost:8000")
ESTIMATE_ENDPOINT = f"{API_BASE_URL.rstrip('/')}/estimate"

PHASE_TABLE_STYLE = """
<style>
.st-key-phase_estimate table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    border: 1px solid color-mix(in srgb, currentColor 16%, transparent);
    border-radius: 0.75rem;
    overflow: hidden;
}
.st-key-phase_estimate table :is(th, td) {
    padding: 0.65rem 0.75rem;
    border: 0;
    border-bottom: 1px solid color-mix(in srgb, currentColor 12%, transparent);
    overflow-wrap: anywhere;
}
.st-key-phase_estimate table thead {
    background-color: color-mix(in srgb, currentColor 9%, transparent);
}
.st-key-phase_estimate table tbody tr:nth-child(even) {
    background-color: color-mix(in srgb, currentColor 4%, transparent);
}
.st-key-phase_estimate table tbody tr:last-child td {
    border-bottom: 0;
}
.st-key-phase_estimate table :is(th, td):not(:first-child) {
    text-align: right;
    font-variant-numeric: tabular-nums;
}
</style>
"""

st.set_page_config(page_title="Software Estimator", page_icon="📊")
st.title("Software Estimator")
st.caption(
    "Fill in the form below to estimate a software project. "
    "The service produces a free-text estimation following the chosen format."
)


with st.form("estimation_form", clear_on_submit=False):
    description = st.text_area(
        "Project description",
        height=200,
        placeholder="Describe the project: goals, key features, constraints…",
        help="Between 20 and 2000 characters.",
    )
    project_type = st.selectbox(
        "Project type",
        options=[t.value for t in ProjectType],
        index=1,
    )
    detail_level = st.radio(
        "Detail level",
        options=[d.value for d in DetailLevel],
        index=1,
        horizontal=True,
    )
    output_format = st.selectbox(
        "Output format",
        options=[f.value for f in OutputFormat],
        index=0,
    )
    submitted = st.form_submit_button("Generate estimation", type="primary")


if submitted:
    try:
        request = EstimationRequest(
            description=description.strip(),
            project_type=project_type,
            detail_level=detail_level,
            output_format=output_format,
        )
    except ValidationError:
        st.error("The description must be between 20 and 2000 characters long.")
    else:
        with st.spinner("Calling the estimator service…"):
            try:
                response = httpx.post(
                    ESTIMATE_ENDPOINT,
                    json=request.model_dump(mode="json"),
                    timeout=httpx.Timeout(120.0, connect=10.0),
                )
                response.raise_for_status()
                estimation = EstimationResponse.model_validate_json(response.content)
            except httpx.HTTPStatusError as exc:
                st.error(f"Service returned {exc.response.status_code}: {exc.response.text}")
            except httpx.HTTPError as exc:
                st.error(f"Could not reach the estimator at `{ESTIMATE_ENDPOINT}`: {exc}")
            except ValidationError:
                st.error("The estimator returned an invalid response.")
            else:
                st.markdown(f"**Prompt version:** `{estimation.prompt_version}`")
                if request.output_format is OutputFormat.PHASES_TABLE:
                    st.html(PHASE_TABLE_STYLE)
                    with st.container(key="phase_estimate"):
                        st.markdown(estimation.text)
                else:
                    st.markdown(estimation.text)


with st.sidebar:
    st.header("Service")
    st.code(ESTIMATE_ENDPOINT, language="text")
    primary = os.getenv("PRIMARY_MODEL", "gpt-4o-mini")
    fallback = os.getenv("FALLBACK_MODEL", "claude-haiku-4-5-20251001")
    st.markdown(f"**Primary model:** `{primary}`")
    st.markdown(f"**Fallback model:** `{fallback}`")
    st.markdown(f"**Cache TTL:** `{os.getenv('CACHE_TTL', '86400')}s`")
