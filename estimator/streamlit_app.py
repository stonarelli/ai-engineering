"""Streamlit chat UI for the estimator.

Streamlit acts as an HTTP client of the FastAPI service: it POSTs to
``/api/v1/estimate/stream`` and renders the SSE chunks live with
``st.write_stream``. The endpoint URL is read from ``ESTIMATOR_API_BASE_URL``
(loaded from the same ``.env`` as the API), so the same UI works against a
local uvicorn or against docker-compose.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("ESTIMATOR_API_BASE_URL", "http://localhost:8000").rstrip("/")
STREAM_ENDPOINT = f"{API_BASE_URL}/api/v1/estimate/stream"
CONTEXT_ENDPOINT = f"{API_BASE_URL}/api/v1/estimate/context"

st.set_page_config(page_title="Software Estimator", page_icon="📊")
st.title("Software Estimator")
st.caption(
    "Paste a meeting transcription. The answer streams token by token from the "
    "FastAPI service over Server-Sent Events."
)


def stream_estimation(transcription: str) -> Iterator[str]:
    """POST to the SSE endpoint and yield text chunks as they arrive.

    Per the SSE spec, a single message with internal newlines is serialised as
    multiple ``data:`` lines, and the client must join them with ``\\n`` to
    reconstruct the original payload. A blank line terminates the message.
    """
    payload = {"transcription": transcription}
    with httpx.stream(
        "POST",
        STREAM_ENDPOINT,
        json=payload,
        timeout=httpx.Timeout(120.0, connect=10.0),
        headers={"Accept": "text/event-stream"},
    ) as response:
        response.raise_for_status()
        current_event = "token"
        data_lines: list[str] = []
        metrics = None
        for raw_line in response.iter_lines():
            if raw_line == "":
                if data_lines:
                    payload_text = "\n".join(data_lines)
                    data_lines = []
                    if current_event == "token":
                        yield payload_text
                    elif current_event == "error":
                        yield f"\n\n[error] {payload_text}"
                    elif current_event == "metrics":
                        metrics = json.loads(payload_text)
                    elif current_event == "done":
                        if metrics is not None:
                            st.session_state.last_metrics = metrics
                        return
                current_event = "token"
                continue
            if raw_line.startswith("event:"):
                current_event = raw_line[6:].strip()
            elif raw_line.startswith("data:"):
                # The SSE spec defines exactly one space after `data:` as
                # framing, not payload — preserve any further whitespace.
                data_lines.append(
                    raw_line[6:] if raw_line.startswith("data: ") else raw_line[5:]
                )


if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Paste your meeting transcription here..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        try:
            with placeholder.container():
                response = st.write_stream(stream_estimation(prompt))
        except httpx.HTTPError as exc:
            response = f"Could not reach the estimator at `{STREAM_ENDPOINT}`: {exc}"
            placeholder.error(response)

    st.session_state.messages.append({"role": "assistant", "content": response})


with st.sidebar:
    st.header("CAG")
    try:
        context_response = httpx.get(CONTEXT_ENDPOINT, timeout=3)
        context_response.raise_for_status()
        context = context_response.json()
    except (httpx.HTTPError, ValueError):
        st.caption("No se pudo cargar el contexto de FastAPI.")
    else:
        with st.expander("System prompt activo"):
            st.code(context["system_prompt"], language=None, wrap_lines=True)
        with st.expander("Contexto estático inyectado"):
            st.markdown(context["examples"])

    st.subheader("Última estimación completada")
    if metrics := st.session_state.get("last_metrics"):
        st.markdown(f"**Modelo**  \n{metrics['model']}")
        if metrics["cache_hit"]:
            st.caption("Respuesta de la caché. Se muestra el modelo de origen.")
        for label, key in (
            ("Tokens de entrada", "input_tokens"),
            ("Tokens de salida", "output_tokens"),
        ):
            value = metrics[key]
            st.metric(label, value if value is not None else "No disponible")
        st.metric("Tiempo de respuesta", f"{metrics['latency_ms']:,} ms")
    else:
        st.caption("Las métricas aparecerán al completar una estimación.")

    if st.button("Clear chat history"):
        st.session_state.messages = []
        st.session_state.pop("last_metrics", None)
        st.rerun()
