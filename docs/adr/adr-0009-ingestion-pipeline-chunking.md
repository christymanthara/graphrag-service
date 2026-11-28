# ADR-0009: Ingestion pipeline and chunking strategy

**Status:** Accepted · **Date:** 2026-11-28

## Context

Phase 2 turns sources into graph knowledge. Requirements: one path into the graph for
all callers, idempotent re-ingestion, provenance from entity → chunk → document, and
chunking good enough for retrieval without a heavy ML dependency.

## Decision

**Pipeline** (`ingestion/pipeline.py`): ``load → (transcribe) → chunk → embed →
extract → write``. CLI (`graphrag ingest`), API (`POST /v1/documents`) and the future
worker all call these functions. Stage outputs are logged with counts; every write is
a MERGE on stable, content-derived ids, so retries are safe.

**Identity**: document id = sha256(kind|source|content-hash) truncated; chunk id =
``{doc_id}:{idx}``; entity id = ``ent:{sha256(type:normalizedName)}`` (case/whitespace-
normalized — "Alice" and "alice" dedup, first surface form is kept as the name).

**Chunking** (`ingestion/chunking.py`): hierarchical by default — markdown headings
or blank-line paragraphs define sections, then ``RecursiveCharacterTextSplitter``
enforces ``target_chars``/``overlap_chars``. ``semantic=True`` (opt-in, ``--semantic``)
embeds sentences and cuts sections where the adjacent-sentence embedding distance
exceeds the 90th percentile — real embedding-breakpoint chunking with no extra
dependency (it reuses the production embedder).

**Graph extraction** (`ingestion/extraction/`): ``LLMGraphTransformer`` (langchain-neo4j)
constrained by an ``Ontology`` (allowed node labels, relation kinds, optional extra
instructions). Relation *types* are stored as the ``kind`` property of a generic
``:RELATED`` edge — dynamic relationship types in Cypher are version-sensitive, and
``{kind}`` is fully queryable. Entities link to the chunks mentioning them via
``(:Entity)-[:MENTIONED_IN]->(:Chunk)``.

**Embeddings**: only chunk texts are embedded (``text-embedding-3-small``, 1536 dims,
``:chunk_embedding`` vector index from migration 0003). Changing the embedding model
requires a new index migration + backfill — treat the dimension as schema.

## Consequences

- Re-ingesting is a no-op at every stage; "delete + reingest" will need explicit
  teardown (phase 5 ops scripts).
- Entity resolution beyond name normalization (fuzzy/LLM confirm) is phase 4.
- Extraction quality lives or dies with the ontology — refine it per corpus; the
  defaults are deliberately generic.
