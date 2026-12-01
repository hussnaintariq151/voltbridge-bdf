FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install mdbtools for native C-speed Arbin (.res) Jet/ACE DB extraction
RUN apt-get update && \
    apt-get install -y --no-install-recommends mdbtools && \
    rm -rf /var/lib/apt/lists/*

COPY apps/backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY packages/constants/bdf_spec.json /app/bdf_spec.json
COPY apps/backend/src /app/src

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
