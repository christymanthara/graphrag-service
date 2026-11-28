# graphrag-service

Production-grade GraphRAG service built on **LangChain**, **Neo4j** and **Langfuse**.

- **LangChain** fronts every model call (one instrumentation surface for Langfuse).
- **Neo4j** (with the Graph Data Science plugin) stores the knowledge graph; the
  `neo4j` driver is confined to the `graph/` layer.
- **Langfuse** traces every chain, scores feedback, and runs eval experiments.
- **Gradio** provides a demo/inspection UI mounted at `/ui`.

## Setup

```bash
# uv installs Python 3.12 itself (see .python-version) — no system Python needed
uv sync --all-extras --group dev          # or: make setup
cp .env.example .env                      # then fill in keys
docker compose -f docker/docker-compose.yml up -d   # local Neo4j + GDS
```

## Run

```bash
make migrate      # apply graph schema migrations
make dev          # API on :8000 (UI at /ui, docs at /docs)
make ui           # standalone Gradio UI on :7860 (dev)
uv run graphrag hello   # smoke test: traced LLM round-trip
```

Smoke test order: `compose-up` → wait for Neo4j → `migrate` → set `OPENAI_API_KEY`
(+ Langfuse keys) in `.env` → `graphrag hello` → see the trace in Langfuse.

## Documentation

Full docs live in [`docs/`](docs/) and are published to GitHub Pages on every push
to `main` — **https://christymanthara.github.io/graphrag-service/**.

- **Architecture** (`docs/architecture.md`) — layers, request flow, data model
- **Decision records** (`docs/adr/`) — why the stack looks like this (ADR-0001…0006)
- **Changelog** (`CHANGELOG.md`) — what changed, when (Keep a Changelog)
- **Working on this repo** (`docs/working-on-this-repo.md`) — conventions, migrations,
  how to add an ADR
- `AGENTS.md` — repo conventions for AI-assisted work

Locally: `make docs` (live-reload) or `make docs-build` (strict build, same as CI).

## Layout

| Path | Role |
|---|---|
| `src/graphrag_service/graph/` | Neo4j driver, schema migrations, repositories (only layer touching Neo4j) |
| `src/graphrag_service/ingestion/` | documents → knowledge graph pipeline (phase 2) |
| `src/graphrag_service/retrieval/` | vector / local / global / Cypher retrievers (phase 3) |
| `src/graphrag_service/rag/` | LangChain answer chain, agent, schemas |
| `src/graphrag_service/llm/` | model factories per role, rate/cost gating |
| `src/graphrag_service/prompts/` | YAML prompts shared with Langfuse prompt management |
| `src/graphrag_service/observability/` | structlog logging, Langfuse tracing, redaction |
| `src/graphrag_service/api/` | FastAPI app: `/healthz`, `/readyz`, `/v1/query` |
| `src/graphrag_service/ui/` | Gradio frontend (chat, inspector, ingest, feedback) |
| `src/graphrag_service/worker/` | ARQ worker for async ingestion (phase 4) |
| `src/graphrag_service/cli/` | `graphrag` operator CLI |
| `src/graphrag_service/evals/` | golden datasets + Langfuse experiments (phase 3) |

Architecture contracts are enforced by import-linter (see `pyproject.toml`):
only `graph/` imports the Neo4j driver; `langfuse` is confined to
`observability/` and `evals/`.

## Tests

```bash
make test          # unit tests (integration/e2e deselected by default)
uv run pytest -m integration   # spins up Neo4j in Docker via testcontainers
```

## Roadmap

1. ✅ Skeleton: settings, logging, tracing, driver, migrations, health, phase-1 chain
2. ✅ Ingestion pipeline (loaders incl. audio/video, chunking, extraction, writer) + `graphrag ingest` + `POST /v1/documents`
3. ✅ Hybrid retrieval (vector/keyword/entity, RRF fusion), citations on `/v1/query`, inspector tab, golden-set eval gate
4. ✅ Redis/ARQ worker, async ingest with job status, entity resolution, communities (GDS Leiden + summaries), global search
5. Hardening: redaction, rate limits, k8s overlays, release pipeline

## Security

Never commit `.env`, corpora (`data/`), or keys. The repo is public — assume
anything pushed is readable by everyone.
