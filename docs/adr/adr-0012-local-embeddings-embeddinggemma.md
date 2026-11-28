# ADR-0012: Local embeddings with google/embeddinggemma-2

**Status:** Accepted · **Date:** 2026-11-28

## Context

The embedding provider choice was open: Z.AI's `embedding-3` (2048 dims) vs keeping
OpenAI's `text-embedding-3-small` (1536 dims) alongside a Z.AI chat model. The user
decided: **google/embeddinggemma-2** (Apache 2.0, HuggingFace), run **locally** —
no embedding API calls, no per-token embedding cost, embeddings never leave the
machine.

## Decision

- **Backend setting** `GRAPHRAG_EMBEDDING_BACKEND` = `"openai"` (default) | `"local"`.
  The `"local"` backend wraps sentence-transformers
  (`GRAPHRAG_LOCAL_EMBEDDING_MODEL`, default `google/embeddinggemma-2`) behind the
  same LangChain `Embeddings` interface — retrieval and ingestion code are
  unchanged. Requires the `local-embeddings` extra (`uv sync --extra local-embeddings`).
- **Task prompts are applied per EmbeddingGemma conventions** (they materially
  affect retrieval quality):
  - queries: `task: search result | query: {text}`
  - documents: the model's `Document` prompt — `title: none | text: {content}`
- Vectors are **L2-normalized** at encode time (cosine index; also required after
  any MRL truncation). Precision stays float32 (the card forbids float16).
- **Dimension change**: EmbeddingGemma-2 outputs **768 dims** — migration `0005`
  drops and recreates `chunk_embedding` at 768/cosine. The dimension is schema
  (ADR-0009); embeddings from different models are never mixed.
- **`graphrag reembed`** re-embeds all stored chunks with the active backend
  (batched, idempotent) — run it after switching models or backends.
- Chat/extraction stay on the OpenAI-compatible API (Z.AI `glm-5.3-flash` via
  `OPENAI_BASE_URL`); only embeddings moved local. Transcription unchanged.

## Consequences

- First local run downloads model weights once (~740M; text-only path is ~270M);
  subsequent runs are offline and fast on CPU/MPS.
- Embedding quality trade-off vs `text-embedding-3-small` is accepted deliberately
  for privacy + cost; the golden-set eval gate (ADR-0011) measures the effect —
  re-run `graphrag eval` after switching.
- Old chunks carry stale 1536-dim vectors until `graphrag reembed` completes;
  vector search on unmigrated chunks is meaningless in that window (re-ingesting
  is the alternative).
- Future dimension changes follow the same pattern: new migration + reembed.
