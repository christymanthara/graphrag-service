# ADR-0010: Hybrid retrieval strategy and the citation contract

**Status:** Accepted · **Date:** 2026-11-28

## Context

Phase 3 turns the ingested graph into answers. Questions hit different kinds of
evidence: semantically similar text (embeddings), exact terms (keywords, model
names, error codes), and graph-connected facts (entities). No single retriever
covers all three, and fusing raw scores is impossible without calibration —
cosine similarity, BM25-ish fulltext scores and match scores live on different
scales.

## Decision

- **Three legs, one fused list** (`retrieval/`):
  - *vector* — embed the question, `db.index.vector.queryNodes` over the 0003 index;
  - *keyword* — `db.index.fulltext.queryNodes` over the chunk fulltext index (0004);
  - *entity* — fulltext match on entity names (0001 index) expanded through
    `(:Entity)-[:MENTIONED_IN]->(:Chunk)` — the GraphRAG differentiator.
- **Fusion is Reciprocal Rank Fusion**: each list contributes `1/(60 + rank)`,
  merged by chunk id. Rank-based fusion needs no score calibration and is
  order-robust; joint provenance is preserved (`origin="vector+fulltext"`).
- **All Neo4j reads stay in `graph/repositories/search.py`**; the retrievers are
  thin adapters over it. User text is escaped before it reaches the Lucene
  parser (`lucene_escape`).
- **Citation contract** (`rag/schemas.py`): every answer carries
  `[{index, chunk_id, doc_id, source, score, origin, start_s, end_s, snippet}]`,
  and context blocks are numbered `[n]` so the model can cite them. The system
  prompt forbids fabricating citations when context is insufficient.
- **`POST /v1/search`** exposes raw retrieval (no LLM) — the debugging surface
  the inspector tab and evals build on.
- Media chunks carry `start_s/end_s` through retrieval, so citations can point
  into a video timeline.

## Consequences

- No cross-encoder reranker yet; RRF over three legs is the baseline. If evals
  show ranking gaps, add a reranker behind `hybrid.py` (one seam).
- Query rewriting / follow-up condensation (memory tier 2) composes in front of
  `retrieve_context` and is deferred to phase 4.
- The fulltext index makes ingestion slightly heavier; acceptable at this scale.
