FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY db ./db
COPY data ./data

RUN pip install --upgrade pip && pip install . \
    && useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/chroma_db /app/logs \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "src.helpdesk.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
