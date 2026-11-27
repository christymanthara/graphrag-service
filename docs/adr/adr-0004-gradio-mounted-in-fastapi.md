# ADR-0004: Gradio UI mounted into the FastAPI app

**Status:** Accepted · **Date:** 2026-11-27

## Context

The repo needs a demo/inspection surface (chat, retrieval inspector, ingest, feedback)
without building a separate frontend. Options: Gradio standalone, Gradio mounted into
FastAPI, Streamlit, custom SPA.

## Decision

- **Gradio 6.x** (`ui` extra, so API-only deployments don't ship it), demo built in
  `ui/app.py`, mounted by the API at `/ui` via `gr.mount_gradio_app`.
- Authentication is the API's job (middleware); Gradio's built-in `auth=` only applies
  to standalone `launch()` and must not be relied on.
- `graphrag ui` runs the demo standalone for local dev only.
- UI callbacks are thin clients over `rag/` and `ingestion/` — no business logic in
  the UI package.

## Consequences

- One origin (no CORS), shared middleware (request-id), one container.
- Gradio session maps to a Langfuse `session_id`; thumbs feedback becomes Langfuse
  scores on that message's trace — the UI doubles as an eval harness.
- Inspect tab (phase 3) exposes chunks, Cypher and provenance for debugging.
