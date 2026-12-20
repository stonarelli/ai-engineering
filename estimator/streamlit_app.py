"""Streamlit client for the conversational estimation service."""

from __future__ import annotations

import os

import httpx
import streamlit as st
from dotenv import load_dotenv

from app.schemas.estimation import DetailLevel, OutputFormat, ProjectType

load_dotenv()
API = os.getenv("ESTIMATOR_API_BASE_URL", "http://localhost:8000").rstrip("/")
st.set_page_config(page_title="Estimador de proyectos", page_icon="📐", layout="wide")


def request(method, path, **kwargs):
    response = httpx.request(method, API + path, timeout=150 if kwargs else 10, **kwargs)
    response.raise_for_status()
    return response.json()


def show_error(exc):
    if not isinstance(exc, httpx.HTTPStatusError):
        st.error(f"No se pudo conectar con {API}. Verificá que el servicio esté activo.")
        return
    status = exc.response.status_code
    messages = {
        404: "La sesión ya no está disponible. Iniciá una nueva conversación.",
        415: "Solo se admiten archivos PDF y DOCX.",
        422: "Revisá la transcripción y comprobá que los documentos se puedan leer.",
    }
    st.error(messages.get(status, f"El servicio devolvió un error HTTP {status}."))


state = st.session_state
st.sidebar.title("Conversación")
new = st.sidebar.button("Nueva conversación", width="stretch")
if new or "session_id" not in state:
    try:
        session_id = request("POST", "/sessions")["session_id"]
    except httpx.HTTPError as exc:
        show_error(exc)
        if "session_id" not in state:
            st.stop()
    else:
        state.session_id = session_id
        state.turn = 0
        state.result = None

path = f"/sessions/{state.session_id}"
st.title("Estimador de proyectos")
st.caption("Describí tu proyecto o refiná la estimación con nuevos requisitos.")

# A fresh key clears the draft and uploads only after success or a session change.
draft = f"{state.session_id}-{state.turn}"
with st.form(f"estimate-{draft}"):
    transcript = st.text_area(
        "Transcripción",
        key=f"text-{draft}",
        height=150,
        max_chars=80_000,
        placeholder="Queremos construir un CRM para el equipo de ventas…",
        help="Mínimo 20 caracteres.",
    )
    uploads = st.file_uploader(
        "Documentos opcionales",
        type=["pdf", "docx"],
        accept_multiple_files=True,
        key=f"files-{draft}",
    )
    with st.expander("Opciones de estimación"):
        left, middle, right = st.columns(3)
        project = left.selectbox("Tipo de proyecto", [p.value for p in ProjectType], index=1)
        detail = middle.selectbox("Nivel de detalle", [d.value for d in DetailLevel], index=1)
        output = right.selectbox("Formato", [f.value for f in OutputFormat])
    submitted = st.form_submit_button("Estimar proyecto", type="primary")

if submitted:
    if len(transcript.strip()) < 20:
        st.warning("Escribí al menos 20 caracteres para estimar el proyecto.")
    else:
        # A multipart field without a filename carries plain text, even with no uploads.
        parts = [
            ("transcript", (None, transcript.strip())),
            ("project_type", (None, project)),
            ("detail_level", (None, detail)),
            ("output_format", (None, output)),
        ]
        parts.extend(("attachments", (f.name, f.getvalue(), f.type)) for f in uploads)
        try:
            with st.spinner("Preparando la estimación y actualizando la memoria…"):
                state.result = request("POST", f"{path}/estimate", files=parts)["result"]
        except httpx.HTTPError as exc:
            show_error(exc)
        else:
            state.turn += 1
            st.rerun()

with st.sidebar:
    st.caption("ID de sesión")
    st.code(state.session_id, language=None)
    try:
        info = request("GET", path)
    except httpx.HTTPError as exc:
        show_error(exc)
    else:
        st.subheader("Memoria del proyecto")
        st.caption("project_metadata · Datos que se conservan al recortar el historial.")
        st.json(info["metadata"])
        st.divider()
        st.subheader("Historial reciente")
        st.metric("Turnos en memoria", f"{info['message_count'] // 2} / {info['max_turns']}")
        st.caption("Cada turno incluye una consulta y su respuesta.")

if state.result:
    result = state.result
    st.subheader("Última estimación")
    st.write(result["summary"])
    cost, duration, confidence = st.columns(3)
    cost.metric("Costo total", f"€ {result['total_cost_eur']:,}".replace(",", "."))
    duration.metric("Semanas", result["total_duration_weeks"])
    confidence.metric("Confianza", f"{result['confidence_pct']} %")
    for phase in result["phases"]:
        with st.expander(
            f"{phase['name']} · {phase['duration_weeks']} sem · € {phase['cost_eur']}"
        ):
            st.write(phase["summary"])
