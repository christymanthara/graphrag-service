# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); the project adheres to
[semantic versioning](https://semver.org/) from the first release.

## [Unreleased]

### Added
- **Versioning & governance** (ADR-0015, designs borrowed from
  [deeplethe/utopia](https://github.com/deeplethe/utopia), issue #1): re-ingesting
  a changed document creates a supersession chain (`SUPERSEDED_BY`) and retrieval
  excludes superseded chunks; entity merges now go through a human-review queue
  (`graphrag resolve propose|list|approve|reject|apply-all`, `(:MergeProposal)`
  nodes — the worker proposes, never auto-merges); entity-level differences
  between document versions are recorded as open `(:Conflict)` items
  (`graphrag conflicts [--resolve id]`). Migration `0006`.
  **Breaking CLI change:** `graphrag resolve` (auto-merge) → `resolve propose` /
  `resolve apply-all`.
- **Phase 4 — async pipeline, entity resolution, communities, global search**
  (ADR-0013/0014): Redis/ARQ worker (`make worker`; compose `redis` + `worker`
  services) running the same pipeline functions; `POST /v1/documents` enqueues
  (202 + job_id) with `GET /v1/documents/jobs/{id}` status, and
  `POST /v1/documents/sync` keeps the synchronous path; `graphrag resolve`
  deterministically merges near-duplicate entities (type-partitioned difflib
  clustering, degree-based canonical choice, edge re-pointing); `graphrag
  communities` runs GDS Leiden over the entity graph and writes LLM summaries to
  `(:Community)` nodes with `IN_COMMUNITY` links; a fourth hybrid retrieval leg
  (`global`) ranks community summaries by embedding similarity so broad questions
  blend summary- and chunk-level evidence.
- **Local embeddings** (ADR-0012): `GRAPHRAG_EMBEDDING_BACKEND=local` switches
  embeddings to sentence-transformers on this machine (default
  `google/embeddinggemma-2`, 768 dims, task-prompt conventions applied, vectors
  L2-normalized); new `local-embeddings` extra; migration `0005` re-creates the
  vector index at 768 dims; new `graphrag reembed` command re-embeds all chunks
  after a backend/model switch.
- **Phase 3 — hybrid retrieval & citations** (ADR-0010): three retrieval legs
  (vector / keyword fulltext / entity expansion via `MENTIONED_IN`) fused with
  reciprocal rank fusion; migration `0004_chunk_fulltext`; retrieval-augmented
  answer chain whose responses carry a structured citation list (source, RRF
  score, origin, video timestamps, snippet).
- `POST /v1/search`: raw hybrid retrieval without the LLM (debugging/inspector
  surface); `POST /v1/query` responses now include `citations`.
- Gradio inspector tab: answer + the exact retrieved context blocks with
  provenance, scores and time ranges.
- `graphrag ask <question>`: retrieval-backed CLI answers with sources.
- **Golden-set eval harness** (ADR-0011): bundled corpus + `golden.jsonl`,
  deterministic retrieval gate + optional LLM-as-judge grounding check,
  `graphrag eval` exits non-zero below threshold (regression gate).
- `OPENAI_EMBEDDING_BASE_URL` override for providers serving embeddings on a
  different endpoint than chat (e.g. Z.AI/GLM coding plan); model factories
  always pass an explicit base URL so SDK env-sniffing can't surprise us.
- `OPENAI_BASE_URL` support: point chat, embeddings and transcription at any
  OpenAI-compatible endpoint (OpenRouter, LiteLLM/vLLM proxies, Ollama, LM Studio…);
  empty/unset keeps the official OpenAI API. Azure-style auth remains out of scope.
- **Phase 2 — ingestion pipeline** (ADR-0009): single path load → (transcribe) →
  chunk → embed → extract → write. Loaders for txt/md/pdf and audio/video;
  hierarchical chunking (markdown/paragraph structure) with opt-in semantic mode
  (`--semantic`, embedding-breakpoint cuts); ontology-constrained graph extraction
  via `LLMGraphTransformer`; idempotent MERGE writes with entity→chunk provenance
  (`MENTIONED_IN`) and generic `:RELATED {kind}` edges.
- Media ingestion (ADR-0008): audio/video files persisted to `GRAPHRAG_MEDIA_DIR`
  (default `data/media`), transcribed via `OPENAI_TRANSCRIBE_MODEL` (whisper-1,
  timestamped segments grouped to ~60 s), chunks linked to `(:VideoSegment)` for
  time-based citations. ffmpeg needed only for video containers.
- Graph migration `0003_vector_index.cypher` (`:chunk_embedding`, 1536 dims, cosine).
- CLI: `graphrag ingest <path> [--semantic]`.
- API: `POST /v1/documents` (text ingestion; synchronous, worker offload in phase 4).
- Conversation memory, tier 1 (ADR-0007): Neo4j-backed chat threads
  (`(:ChatSession)-[:HAS_MESSAGE]->(:ChatMessage)`), history-aware prompts in
  `rag.answer`, thread ids on `POST /v1/query` (server-generated, echoed back),
  Gradio chat keyed by page-load session hash. Session id doubles as the Langfuse
  session id; window configurable via `GRAPHRAG_CHAT_HISTORY_WINDOW` (default 10).
- Graph migration `0002_chat_memory.cypher`; integration tests for the memory store
  and the ingestion pipeline (idempotency, vector index) against Neo4j testcontainers.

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
