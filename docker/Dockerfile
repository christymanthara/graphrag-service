# syntax=docker/dockerfile:1
# Multi-stage build using uv (https://docs.astral.sh/uv/guides/integration/docker/)

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /app

# Install dependencies first for better layer caching.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project --extra ui

COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --extra ui

FROM python:3.12-slim-bookworm

RUN groupadd -r app && useradd -r -g app --home-dir /app app
WORKDIR /app

COPY --from=builder --chown=app:app /app/.venv /app/.venv

ENV PATH="/app/.venv/bin:$PATH" \
    GRAPHRAG_ENV=prod \
    PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

CMD ["uvicorn", "graphrag_service.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
