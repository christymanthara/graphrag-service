# ADR-0002: LangChain as the only model-call surface; Neo4j libraries layered

**Status:** Accepted · **Date:** 2026-11-27

## Context

Three libraries touch models or Neo4j: `langchain` (+ provider packages), the raw
`neo4j` driver, and `neo4j-graphrag` (which also ships its own LLM/embedder base
classes). `langchain-neo4j` sits on top of `neo4j-graphrag` but pulls
`langchain-classic` (legacy chains). Langfuse's LangChain callback handler only sees
calls that go through LangChain.

## Decision

- **Every model call is created in `llm/factory.py` and executed as a LangChain
  call** — one instrumentation surface for Langfuse, one place to swap providers.
- The raw `neo4j` driver is confined to `graph/` (storage, migrations, analytics).
- `langchain-neo4j` is used only where it saves real work (e.g. `LLMGraphTransformer`
  inside `ingestion/extraction/`); imports stay in that subpackage.
- `neo4j-graphrag` retrievers/pipelines may be adopted inside `retrieval/`/`ingestion/`
  with their LLM hooks wired to LangChain-backed adapters, keeping Langfuse visibility.

## Consequences

- Tracing, cost accounting and retries are uniform; provider swaps touch one file.
- Some `neo4j-graphrag` ergonomics are traded for consistency; fine at this scale.
- Upgrades of `langchain-neo4j`/`langchain-classic` remain isolated in `ingestion/`.
