# Build from the repository root so data/ (seed policies) is in the context:
#   docker build -f backend/Dockerfile .
# In the image the layout mirrors the repo (/app/backend, /app/data) because
# app.config resolves the project root relative to backend/app/.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/backend

WORKDIR /app/backend

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app /app/backend/app
COPY backend/alembic /app/backend/alembic
COPY backend/alembic.ini /app/backend/alembic.ini
COPY data/policies /app/data/policies
COPY data/synthetic_data /app/data/synthetic_data

# Embedded Qdrant writes under /app/data/qdrant (a compose volume); the seed
# CSV export writes under data/synthetic_data. Both need a writable data dir.
RUN useradd --create-home appuser \
    && mkdir -p /app/data/qdrant \
    && chown -R appuser:appuser /app/data
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/api/health', timeout=4)"

# JWT_SECRET, DATABASE_URL (and optionally an LLM API key) must be supplied
# at run time; no secrets are baked into the image. Migrations and seeding
# are explicit steps, e.g.:
#   docker compose --profile app run --rm backend python -m alembic upgrade head
#   docker compose --profile app run --rm backend python -m app.database.seed
# Shell form so hosts that inject $PORT (e.g. Render) are honoured;
# local/Docker default stays 8000.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
