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

## Ejecutar en local

Desde `ai-engineering/estimator`, configurá `OPENAI_API_KEY` en `.env`. Si el archivo todavía no existe, copiá `.env.example` como `.env`.

```powershell
uv run uvicorn app.main:app --reload
```

## Probar en [Swagger](http://127.0.0.1:8000/docs)

1. Ejecutá `POST /sessions` y copiá el `session_id`.
2. Abrí `POST /sessions/{session_id}/estimate` y pegá el identificador.
3. Escribí al menos 20 caracteres en `transcript`. Si querés, agregá uno o varios PDF o DOCX en `attachments`.
4. Pulsá **Execute**. Reutilizá el mismo identificador para continuar la conversación.

Las sesiones se guardan en memoria y se pierden al reiniciar el servicio.
