# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project adheres to
[semantic versioning](https://semver.org/) from the first release.

## [Unreleased]

### Added
- Conversation memory, tier 1 (ADR-0007): Neo4j-backed chat threads
  (`(:ChatSession)-[:HAS_MESSAGE]->(:ChatMessage)`), history-aware prompts in
  `rag.answer`, thread ids on `POST /v1/query` (server-generated, echoed back),
  Gradio chat keyed by page-load session hash. Session id doubles as the Langfuse
  session id; window configurable via `GRAPHRAG_CHAT_HISTORY_WINDOW` (default 10).
- Graph migration `0002_chat_memory.cypher`; integration test for the store
  round-trip against a Neo4j testcontainer.

## [0.1.0] — 2026-11-27

Phase 1 skeleton.

### Added
- uv-managed project (`uv_build`, Python 3.12 pinned, committed lockfile).
- Settings via pydantic-settings (`GRAPHRAG_` / `NEO4J_` / `LANGFUSE_` / `OPENAI_` prefixes).
- structlog JSON logging with request-id correlation.
- Langfuse tracing wired in one module (`observability/tracing.py`), attached to every chain call.
- Neo4j layer: sync/async driver management, numbered Cypher migrations with
  `(:_Migration)` tracking (`0001_init.cypher`: constraints + entity full-text index).
- Phase-1 traced answer chain (`rag/answer.py`) with sync/stream/astream entry points.
- FastAPI app: `/healthz`, `/readyz`, `/v1/query`; request-id middleware; lifespan
  driver management; Gradio UI mounted at `/ui` when the `ui` extra is installed.
- Gradio chat tab streaming the phase-1 chain.
- Operator CLI: `graphrag db migrate | db check | hello | ui | version`.
- CI (ruff, import contracts, mypy, unit tests), pre-commit hooks.
- Docs: MkDocs Material site, ADR-0001…0006, API reference via mkdocstrings,
  GitHub Pages deploy workflow.
