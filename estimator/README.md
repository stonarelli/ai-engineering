# Estimator CAG

FastAPI genera estimaciones de software a partir de transcripciones de reuniones. El enfoque CAG incluye estimaciones de referencia en el prompt del modelo.

## Sesión 3

- **Chat de Streamlit.** Escribe o pega una transcripción y recibe la estimación en Markdown. El chat muestra los fragmentos a medida que llegan desde FastAPI con `st.write_stream`.
- **Panel lateral.** Consulta el system prompt activo en solo lectura, las estimaciones de ejemplo inyectadas y las métricas de la última respuesta completada (modelo, tokens de entrada y salida, y tiempo de respuesta).
- **Selección de proveedor.** LiteLLM registra los modelos que tienen credenciales configuradas. Si solo configuras la clave de OpenAI, el chat usa OpenAI.

## Ejecutar en local

Desde `estimator`, crea `.env` a partir de `.env.example` si aún no existe y configura tu clave en `OPENAI_API_KEY` o `ANTHROPIC_API_KEY`. Usa `REDIS_URL=redis://localhost:6379` para la configuración local. La caché de Redis es opcional.

1. Con Python 3.11 o superior y `uv`, arranca FastAPI.

   ```bash
   uv sync
   uv run uvicorn app.main:app --reload
   ```

2. En otra terminal, desde `estimator`, arranca Streamlit.

   ```bash
   uv run streamlit run streamlit_app.py
   ```

3. Abre [el chat](http://localhost:8501) y pega una transcripción de al menos 50 caracteres. Puedes usar este ejemplo.

   > El cliente necesita un portal web para consultar sus facturas, filtrarlas por fecha y descargarlas en PDF.

[Documentación de FastAPI](http://localhost:8000/docs)