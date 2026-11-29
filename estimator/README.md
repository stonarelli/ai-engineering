# Estimator CAG - Servicio de Estimacion de Software con IA

Servicio de estimacion de proyectos de software impulsado por IA, utilizando una arquitectura **Cache Augmented Generation (CAG)**.

## Que es CAG y por que lo usamos

CAG (Cache Augmented Generation) es un patron de arquitectura donde el contexto relevante se inyecta directamente en el prompt del LLM como texto estatico. En esta fase del proyecto, las estimaciones de referencia se incluyen como ejemplos dentro del prompt del sistema, sin necesidad de una base de datos vectorial ni busqueda semantica.

Este enfoque es ideal para empezar porque:
- Es simple de implementar y depurar
- No requiere infraestructura adicional (ni embeddings, ni vector stores)
- Funciona bien cuando el volumen de contexto es manejable (pocos ejemplos)

En modulos posteriores del master, este servicio evolucionara a una arquitectura **RAG** (Retrieval Augmented Generation) con base de datos vectorial para manejar un volumen mayor de ejemplos.

## Requisitos previos

- **Docker** y **Docker Compose** instalados
- Una **API key** de OpenAI o Anthropic
- El backend puede ejecutarse en Docker. Para ejecutar el chat de Streamlit localmente, instala Python 3.11 o superior y uv.

## Inicio rapido con Docker (recomendado)

1. Clonar el repositorio y entrar al directorio:
   ```bash
   cd estimator
   ```

2. Copiar el archivo de variables de entorno y configurar las API keys:
   ```bash
   cp .env.example .env
   # Editar .env y poner tu API key real
   ```

3. Construir y levantar el servicio:
   ```bash
   docker compose up --build
   ```

4. El servicio estara disponible en `http://localhost:8000`

## Alternativa: ejecucion local sin Docker

```bash
uv sync
# Configurar .env con tus API keys
uv run uvicorn app.main:app --reload
```

## Probar el servicio

```bash
curl -X POST http://localhost:8000/api/v1/estimate \
  -H "Content-Type: application/json" \
  -d '{
    "transcription": "The client wants to build a mobile app for managing restaurant reservations. They need user registration, a restaurant search with filters by cuisine and location, a real-time reservation system with availability checking, push notifications for reservation confirmations and reminders, and an admin panel for restaurant owners to manage their listings and view analytics."
  }'
```

## Estructura del proyecto

```
estimator/
├── app/
│   ├── main.py            # Aplicacion FastAPI, health check, CORS
│   ├── config.py           # Configuracion con Pydantic Settings
│   ├── routers/
│   │   └── estimations.py  # Endpoint POST /api/v1/estimate
│   ├── services/
│   │   └── llm_service.py  # Logica de negocio, llamadas al LLM
│   ├── schemas/
│   │   └── estimation.py   # Modelos Pydantic (request/response)
│   └── context/
│       └── examples.py     # Ejemplos de estimacion (contexto CAG)
├── tests/
│   └── test_health.py      # Tests basicos
├── Dockerfile              # Build multi-stage con uv
├── docker-compose.yml      # Configuracion para desarrollo local
├── streamlit_app.py        # Chat web y panel CAG
└── pyproject.toml          # Dependencias y configuracion
```

## Documentacion interactiva

Con el servicio corriendo, accede a la documentacion Swagger UI en:

- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

## Sesión 3 — Chat de estimación con Streamlit

La interfaz de `streamlit_app.py` permite escribir o pegar una transcripción de reunión de al menos 50 caracteres. FastAPI reutiliza la lógica de estimación CAG para llamar al modelo y envía los fragmentos por `POST /api/v1/estimate/stream`. El chat muestra la respuesta del asistente a medida que llega con `st.write_stream` y la guarda en el historial de la sesión.

El panel lateral muestra el **system prompt activo** en solo lectura y las **estimaciones de ejemplo** que se inyectan en ese prompt. Ambos se leen de `GET /api/v1/estimate/context`. Cuando termina el streaming, el panel muestra el **modelo utilizado**, los **tokens de entrada y salida** y el **tiempo de respuesta** de la última estimación completada.

LiteLLM registra los modelos que tienen credenciales configuradas. Si solo configuras `OPENAI_API_KEY`, el chat usa OpenAI con `PRIMARY_MODEL=gpt-4o-mini`. Si ambos modelos tienen credenciales, LiteLLM usa el secundario como respaldo. Redis reutiliza estimaciones para solicitudes equivalentes con el mismo prompt, modelo y parámetros. El panel identifica las respuestas de caché y muestra cero tokens nuevos.

### Ejecutar y probar el chat

1. Desde `estimator`, configura `.env` a partir de `.env.example` y levanta FastAPI y Redis.

   ```bash
   docker compose up --build
   ```

2. En otra terminal, también desde `estimator`, instala las dependencias y arranca Streamlit.

   ```bash
   uv sync
   uv run streamlit run streamlit_app.py
   ```

3. Abre [el chat](http://localhost:8501) y pega una transcripción. Por ejemplo, `El cliente necesita un portal web para consultar sus facturas, filtrarlas por fecha y descargarlas en PDF. El sistema de facturación ya dispone de una API.`

Streamlit usa `ESTIMATOR_API_BASE_URL` para conectarse a FastAPI. El valor predeterminado es `http://localhost:8000`.

### Probar el streaming y la caché desde la terminal

```bash
curl -N -X POST http://localhost:8000/api/v1/estimate/stream \
  -H 'Content-Type: application/json' \
  -d '{"transcription": "We need a small CRM with auth, contacts and roles. MVP six weeks."}'
```

El flujo SSE envía eventos `token`, seguidos de `metrics` y `done` al completarse. Con Redis disponible, repite la misma solicitud para comprobar que el evento `metrics` informa `cache_hit: true`. También puedes probar el streaming en la [demo HTML](http://localhost:8000/static/sse_demo.html).

---

> Este proyecto forma parte del **Master en AI Engineering** y servira como base para evolucionar hacia una arquitectura RAG con base de datos vectorial en modulos posteriores.
