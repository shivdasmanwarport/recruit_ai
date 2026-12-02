# syntax=docker/dockerfile:1.7

FROM node:22-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim AS python-deps
COPY --from=ghcr.io/astral-sh/uv:0.10.0 /uv /bin/uv

ENV UV_LINK_MODE=copy

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv venv /opt/venv --python python \
    && uv pip install --python /opt/venv/bin/python --editable .

FROM python:3.14-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    PYTHONPATH=/app/src

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=python-deps /opt/venv /opt/venv
COPY src/ ./src/

COPY --from=frontend-build /build/frontend/dist ./frontend/dist

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/data /app/src/recruit_ai/data/resumes /app/src/recruit_ai/data/chroma \
    && chown -R app:app /app/data /app/src/recruit_ai/data

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=90s --retries=3 \
    CMD ["/opt/venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["/opt/venv/bin/uvicorn", "recruit_ai.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]