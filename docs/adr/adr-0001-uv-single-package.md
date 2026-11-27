# ADR-0001: uv and a single-package src layout

**Status:** Accepted · **Date:** 2026-11-27

## Context

The service is a Python project that must run in production (API, worker, CLI) and be
developed on machines where the system Python may be old (3.9 on this machine).
Alternative managers considered: poetry, pip + venv.

## Decision

- **uv** is the only Python toolchain: `uv sync/run/add/lock`, `uv_build` backend,
  committed `uv.lock`, Python 3.12 pinned via `.python-version` (uv downloads it).
- One package (`graphrag_service`, `src/` layout) with subpackages per concern
  (`config`, `graph`, `ingestion`, `retrieval`, `rag`, `llm`, `prompts`,
  `observability`, `api`, `ui`, `worker`, `cli`, `evals`). API, worker and CLI are
  entry points into the same package.

## Consequences

- Fast, cached installs; CI and Docker build with `uv sync --frozen` — reproducible.
- No second Python process/toolchain to keep in sync.
- If the API and ingestion pipeline ever need *independent* release schedules, split
  into a uv **workspace** then — not before (single package keeps refactors cheap).
