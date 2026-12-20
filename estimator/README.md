# Estimator · Sesión 5

Este servicio estima proyectos de software a partir de una transcripción y, si los hay, documentos adjuntos.

## Adjuntos — Camino B

Elegi extraer el texto en el servicio IA para controlar cuánto contenido enviamos al modelo y poder cambiar de proveedor sin depender de su API de archivos.

Usamos `pypdf` para PDF y `python-docx` para DOCX. El modelo recibe hasta 60 000 caracteres de texto por archivo, después de la transcripción. Los PDF escaneados sin texto requieren OCR, que el servicio todavía no incluye.

Así queda el mensaje con un adjunto.

```text
Queremos estimar una tienda en línea.

--- attachment: requisitos.pdf ---
La tienda debe aceptar pagos con Stripe.
--- end attachment ---
```

## Memoria del proyecto

Elegí un **LLM extractor** porque puede reconocer el mismo dato expresado de distintas maneras, por ejemplo, «somos tres» y «el equipo tiene 3 integrantes». Esto suma una llamada por turno, con su costo y tiempo de espera.

El primer prompt incluye `<project_metadata></project_metadata>`. Después de cada estimación, el extractor lee la transcripción y la respuesta, y devuelve un JSON con el nombre del proyecto, el tamaño del equipo, las tecnologías y el alcance acordado. El servicio valida los datos con Pydantic y los incorpora al siguiente prompt. Si la extracción falla, conserva los datos anteriores.

Podés consultar los datos guardados en `GET /sessions/{session_id}`, dentro de `metadata`.

## Ventana deslizante

Cada turno reúne un mensaje del usuario y la respuesta del asistente. Al completar el séptimo turno, se descarta el primero. Podés cambiar el límite con `MAX_CONVERSATION_TURNS=6` en `.env`.

`to_messages_list()` arma cada petición con el mensaje de sistema actualizado, los últimos seis pares y la nueva consulta. El mensaje de sistema queda fuera del recorte.

## Ejecutar en local

Desde `ai-engineering/estimator`, configurá `OPENAI_API_KEY` en `.env`. Si el archivo todavía no existe, copiá `.env.example` como `.env`.

```powershell
uv run uvicorn app.main:app --reload
```

## Cliente Streamlit

Con la API activa, abrí otra terminal en `ai-engineering/estimator` y ejecutá `uv run streamlit run streamlit_app.py`. Si usás otro puerto para la API, ajustá `ESTIMATOR_API_BASE_URL` en `.env` antes de iniciar el cliente.

En [Streamlit](http://127.0.0.1:8501), escribí la transcripción y agregá los PDF o DOCX que quieras. Al pulsar **Estimar proyecto**, el panel lateral muestra los datos del proyecto y cuántos turnos conserva el historial. **Nueva conversación** crea otra sesión y limpia el formulario y el resultado.

## Probar en [Swagger](http://127.0.0.1:8000/docs)

1. Ejecutá `POST /sessions` y copiá el `session_id`.
2. Abrí `POST /sessions/{session_id}/estimate` y pegá el identificador.
3. Escribí al menos 20 caracteres en `transcript`. Si querés, agregá uno o varios PDF o DOCX en `attachments`.
4. Pulsá **Execute**. Reutilizá el mismo identificador para continuar la conversación.

Las sesiones se guardan en memoria y se pierden al reiniciar el servicio.
