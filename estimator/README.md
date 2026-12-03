# Estimator · Sesión 4

Servicio FastAPI de estimación de software con un formulario en Streamlit. El formulario envía los datos a `POST /estimate` y muestra la estimación en texto libre.

## Configuración

Ejecuta estos comandos en PowerShell desde la raíz del repositorio.

```powershell
cd estimator
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Conserva tu `.env` si ya estaba configurado. Para generar estimaciones, define al menos una clave en `OPENAI_API_KEY` o `ANTHROPIC_API_KEY`. Git ignora ese archivo.

## Arranque

Con Docker en ejecución, inicia FastAPI y Redis desde `estimator/`.

```powershell
docker compose up --build
```

Para levantar también Rails y PostgreSQL, ejecuta ese mismo comando desde la raíz del repositorio.

Si ejecutas FastAPI directamente en Windows, usa `uv` desde `estimator/`.

```powershell
$env:REDIS_URL = 'redis://127.0.0.1:6379'
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

FastAPI puede generar estimaciones sin Redis. Comprueba el servicio en [`/health`](http://localhost:8000/health) o prueba el endpoint en [Swagger](http://localhost:8000/docs).

Con la API en marcha, abre otra terminal en `estimator/` e inicia el formulario.

```powershell
uv run --locked streamlit run streamlit_app.py
```

Abre [Streamlit en el puerto 8501](http://localhost:8501). Por defecto llama a `http://localhost:8000`. Si la API usa otra dirección, cambia `ESTIMATOR_API_BASE_URL` en `.env`.

![Formulario de Streamlit y ejemplo de estimación narrativa](./Captura.png)

## Tests

Ejecuta la suite desde `estimator/`.

```powershell
$env:LITELLM_LOCAL_MODEL_COST_MAP = 'True'
uv run --locked pytest
```

La suite simula el proveedor LLM y Redis. Para ejecutar solo las pruebas de render de Jinja2, usa `uv run --locked pytest tests/test_prompts.py`.
