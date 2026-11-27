# graphrag-service

Production-grade **GraphRAG service** built on **LangChain**, **Neo4j** (with the Graph
Data Science plugin) and **Langfuse**, with a **Gradio** UI mounted into the API.

This site is the living reference for the repo. Where to look for what:

| Question | Go to |
|---|---|
| How do I set it up and run it? | [Getting started](getting-started.md) |
| How is the code organized and why? | [Architecture](architecture.md) + [decision records](adr/index.md) |
| What changed, when? | [Changelog](changelog.md) |
| How do I add a migration / ADR / release? | [Working on this repo](working-on-this-repo.md) |
| What does a module expose? | [API reference](api/config.md) |

## Status

- ✅ **Phase 1 — skeleton**: settings, logging, tracing, Neo4j driver + migrations,
  FastAPI, Gradio chat, CLI, CI, Docker.
- **Phase 2 — ingestion** (loaders → chunking → extraction → writer): in progress.
- Phase 3 — retrieval, citations, evals. Phase 4 — async worker, communities.
  Phase 5 — hardening. See [Working on this repo](working-on-this-repo.md#roadmap).

## The one-minute tour

```bash
uv sync --all-extras --group dev            # uv installs Python 3.12 itself
cp .env.example .env                        # add OPENAI + Langfuse keys
docker compose -f docker/docker-compose.yml up -d   # Neo4j + GDS
uv run graphrag db migrate                  # schema
uv run graphrag hello                       # traced LLM round-trip
```

API on `:8000` (`/docs` for OpenAPI, `/ui` for Gradio). Every chain call is traced
to Langfuse when keys are configured.
