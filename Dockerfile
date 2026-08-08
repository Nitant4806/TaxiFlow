# Taxiflow pipeline image.
# Multi-stage not needed; keep it simple and readable.

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps for psycopg-binary + pyarrow (libpq already bundled in psycopg-binary,
# but install curl for healthchecks and libpq-dev in case the pure-python fallback
# is ever used).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install python deps first for better layer caching.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy project source.
COPY . .

# Default command: run the full pipeline.
# docker-compose overrides this for analytics- and seed-only services.
CMD ["python", "main.py"]
