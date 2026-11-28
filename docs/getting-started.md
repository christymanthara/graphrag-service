# Getting started

## Prerequisites

- [uv](https://docs.astral.sh/uv/) — it also installs the pinned Python 3.12 for you
  (`.python-version`); the system Python is irrelevant.
- Docker (for local Neo4j) or any reachable Neo4j 2026.10.x with the GDS plugin.

## 1. Install

```bash
git clone git@github-second:christymanthara/graphrag-service.git   # see note below
cd graphrag-service
uv sync --all-extras --group dev        # or: make setup
```

!!! note "Remote URL"
    The repo is owned by the `christymanthara` GitHub account. On machines with both
    SSH keys configured, use the `github-second` host alias for clones/pushes:
    `git@github-second:christymanthara/graphrag-service.git`.

## 2. Configure

```bash
cp .env.example .env
```

Fill in at least `OPENAI_API_KEY` (answers) and, for tracing, `LANGFUSE_PUBLIC_KEY` /
`LANGFUSE_SECRET_KEY`. All settings are env-driven with prefixes `GRAPHRAG_`, `NEO4J_`,
`LANGFUSE_`, `OPENAI_` — see [config reference](api/config.md).

!!! tip "OpenAI-compatible endpoints"
    Point `OPENAI_BASE_URL` at any OpenAI-compatible API — e.g. OpenRouter
    (`https://openrouter.ai/api/v1`), a LiteLLM/vLLM proxy, Ollama
    (`http://localhost:11434/v1`) or LM Studio (`http://localhost:1234/v1`) — and set
    `OPENAI_MODEL`/`OPENAI_EMBEDDING_MODEL` to that endpoint's model names. Chat and
    embeddings work anywhere; audio transcription additionally requires the endpoint to
    implement `audio/transcriptions`. Azure OpenAI is not plain-OpenAI-compatible and
    would need a dedicated provider extra.

    When a provider serves chat and embeddings on different endpoints, use
    `OPENAI_EMBEDDING_BASE_URL` for embeddings only — e.g. with Z.AI/GLM:
    `OPENAI_BASE_URL=https://open.bigmodel.cn/api/coding/paas/v4` (chat, e.g.
    `glm-4.6`) plus `OPENAI_EMBEDDING_BASE_URL=https://open.bigmodel.cn/api/paas/v4`
    (e.g. `embedding-3`). Remember the embedding model's vector dimension must match
    the `:chunk_embedding` index (see [ADR-0009](adr/adr-0009-ingestion-pipeline-chunking.md)).

## 3. Start Neo4j

```bash
docker compose -f docker/docker-compose.yml up -d   # or: make compose-up
```

This starts Neo4j 2026.10.2 with the GDS plugin on `bolt://localhost:7687`
(Browser on `:7474`). Password defaults to `graphrag-dev`.

## 4. Migrate and smoke test

```bash
uv run graphrag db migrate    # applies numbered Cypher migrations, tracks in (: _Migration)
uv run graphrag hello         # one traced LLM round-trip
```

If Langfuse keys are set, `hello` prints a trace link — check the trace appears in
your Langfuse project. That completes the phase-1 acceptance test.

## 5. Run the services

```bash
make dev      # API + mounted Gradio UI on :8000  (/docs, /ui)
make ui       # standalone Gradio UI on :7860 (dev only)
```

Health endpoints: `GET /healthz` (liveness), `GET /readyz` (checks Neo4j).

## Tests

```bash
make test                     # unit tests
uv run pytest -m integration  # spins up Neo4j in a testcontainer (Docker required)
make lint                     # ruff + import contracts + mypy
```

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `db check` → connection refused | Neo4j not up, or `NEO4J_URI` points elsewhere |
| Push rejected on `git@github.com` | wrong SSH alias — push via `git@github-second:` |
| UI disabled warning on startup | `ui` extra not installed: `uv sync --extra ui` |
| No traces in Langfuse | keys missing → tracing is silently skipped, by design |
