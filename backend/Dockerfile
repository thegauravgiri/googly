# syntax=docker/dockerfile:1.7

# =============================================================================
# Stage 1: Builder — install Python dependencies into an isolated venv
# =============================================================================
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libffi-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# =============================================================================
# Stage 2: Runtime — minimal non-root production image (Cloud Run ready)
# =============================================================================
FROM python:3.12-slim AS runner

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000 \
    DATABASE_URL="sqlite+aiosqlite:///./data/googly.db" \
    DEVFEST_SEED_DIR="/app/seed_bundle/devfest-nepal-2026"

WORKDIR /app

# Create non-root system user and persistent data/seed directories
RUN groupadd --gid 10001 googly \
    && useradd --uid 10001 --gid googly --shell /usr/sbin/nologin --create-home googly \
    && mkdir -p /app/data /app/seed_bundle /seed \
    && chown -R googly:googly /app /seed

# Copy virtualenv from builder
COPY --from=builder /opt/venv /opt/venv

# Copy application source, migrations, and curated non-PII Cloud Run seed bundle
COPY --chown=googly:googly alembic.ini pyproject.toml ./
COPY --chown=googly:googly alembic ./alembic
COPY --chown=googly:googly app ./app
COPY --chown=googly:googly seed_bundle ./seed_bundle

VOLUME ["/app/data"]

USER googly

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD sh -c 'python -c "import os, sys, urllib.request; port = os.environ.get(\"PORT\", \"8000\"); resp = urllib.request.urlopen(f\"http://127.0.0.1:{port}/api/v1/health\", timeout=4); sys.exit(0 if resp.status == 200 else 1)"'

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
