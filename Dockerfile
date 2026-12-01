# ==============================================================================
# Hugging Face Spaces (Docker SDK) Production Dockerfile — 16 GB RAM Free Tier
# Runs as non-root UID 1000 on port 7860 with mdbtools for Arbin (.res) support
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MALLOC_ARENA_MAX=2 \
    PORT=8000 \
    APP_ENV=production \
    CORS_ORIGINS=* \
    TMP_BATCH_DIR=/tmp/voltbridge_batches

# Install mdbtools for native C-speed Arbin (.res) Jet/ACE DB extraction
RUN apt-get update && \
    apt-get install -y --no-install-recommends mdbtools && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user UID 1000 required by Hugging Face Spaces
RUN useradd -m -u 1000 appuser && \
    mkdir -p /app /tmp/voltbridge_batches && \
    chown -R 1000:1000 /app /tmp/voltbridge_batches

WORKDIR /app

COPY --chown=1000:1000 apps/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=1000:1000 packages/constants/bdf_spec.json /app/bdf_spec.json
COPY --chown=1000:1000 apps/backend/src /app/src

USER 1000

EXPOSE 8000

CMD ["sh", "-c", "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
