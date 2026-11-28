# Architecture

## Layers

| Path | Role | May import |
|---|---|---|
| `graph/` | Neo4j driver, migrations, repositories — **only** layer touching Neo4j | `neo4j`, `langchain_neo4j` |
| `ingestion/` | documents → knowledge graph pipeline | `graph/`, `llm/`, `prompts/` |
| `retrieval/` | vector / local / global / Cypher retrievers | `graph/`, `llm/` |
| `rag/` | LangChain chains, agent, structured outputs | `retrieval/`, `llm/`, `observability/` |
| `llm/` | model factories per role, rate/cost gating | `langchain` |
| `prompts/` | YAML prompts shared with Langfuse prompt management | — |
| `observability/` | structlog, Langfuse handler, redaction | `langfuse` |
| `evals/` | golden datasets, Langfuse experiments | `langfuse`, `rag/` |
| `api/` | FastAPI app, routes, middleware | `rag/`, `observability/` (not `graph/` internals beyond driver mgmt) |
| `ui/` | Gradio frontend (thin client) | `rag/`, `ingestion/` |
| `worker/` | ARQ tasks for async ingestion | `ingestion/`, `observability/` |
| `cli/` | operator commands | anything, via layers |

These boundaries are enforced by [import-linter](https://import-linter.readthedocs.io/)
— see [ADR-0005](adr/adr-0005-import-contracts.md). `make lint` runs them.

## Request flow (phase 1)

```mermaid
flowchart LR
    C[Client] -->|POST /v1/query| API[FastAPI app]
    B[Browser] -->|/ui| G[Gradio mount] --> API
    API --> RAG[rag.answer chain]
    G --> RAG
    RAG -->|models| O[OpenAI]
    RAG -->|callbacks| LF[Langfuse]
    API -.->|driver| N[(Neo4j)]
    CLI[graphrag CLI] --> M[graph.migrate] --> N
```

## Ingestion flow (phase 2)

```mermaid
flowchart LR
    CLI[graphrag ingest] --> P[ingestion.pipeline]
    API[POST /v1/documents] --> P
    P --> L[loaders: text/pdf/media]
    L -->|audio/video| T[transcription: whisper + segments]
    T --> CH[chunking: hierarchical / semantic]
    L --> CH
    CH --> E[embeddings]
    CH --> X[extraction: ontology-constrained LLM]
    P --> W[graph/repositories/ingest]
    E --> W
    X --> W
    W --> N[(Neo4j: Document, Chunk, Entity, VideoSegment)]
```

Phase 3 inserts retrieval between `API` and `RAG`; phase 4 adds the worker between
the ingest endpoint and `ingestion/`.

## Retrieval flow (phase 3)

```mermaid
flowchart LR
    Q[question] --> H[retrieval.hybrid]
    H --> V[vector: db.index.vector.queryNodes]
    H --> F[keyword: chunk fulltext index]
    H --> E[entity: name fulltext → MENTIONED_IN]
    V & F & E --> RRF[fuse: reciprocal rank fusion]
    RRF --> CTX[build_context: numbered blocks + citations]
    CTX --> A[answer chain → Answer answer, citations]
```

`POST /v1/search` runs the left half only (no LLM); `POST /v1/query` returns the
full `Answer` with citations; the Gradio inspector tab shows both side by side.

## Conversation memory (ADR-0007)

Threads are stored in Neo4j: `(:ChatSession {id})-[:HAS_MESSAGE]->(:ChatMessage)`.
`rag.answer` loads the last `GRAPHRAG_CHAT_HISTORY_WINDOW` messages into the prompt
and appends each turn afterwards. The session id is shared with Langfuse, so traces
group by conversation. The API generates/echoes thread ids on `/v1/query`; the
Gradio chat keys threads by page-load session hash.

## Single-path principle

Every caller — API route, CLI command, Gradio callback, worker task — goes through
the same layer functions (`rag.answer`, later `ingestion.pipeline`). There is exactly
one path into the graph; retries, re-ingestion and evals reuse it.

## Data model (current)

- `0001_init.cypher` — uniqueness constraints on `(:Document)`, `(:Chunk)`,
  `(:Entity)`, `(:Community)` plus a full-text index on entity names.
- `0002_chat_memory.cypher` — `(:ChatSession)` constraint for conversation memory.
- `0003_vector_index.cypher` — `:chunk_embedding` vector index (1536 dims, cosine;
  tied to `text-embedding-3-small` — see ADR-0009).
- Ingested graph: `(d:Document)-[:CHUNK_OF]→(c:Chunk)` with `c.embedding` and a
  `[:NEXT]` chain; media adds `(g:VideoSegment)-[:SEGMENT_OF]→(d)` and
  `(c)-[:SEGMENT]→(g)` with timestamps; extraction adds `(e:Entity)` with
  `(e)-[:MENTIONED_IN]→(c)` and `(a)-[:RELATED {kind}]→(b)`. All writes are MERGEs
  on stable ids (ADR-0009).
- Applied migrations are tracked as `(: _Migration {id})` nodes; re-running is a no-op.
