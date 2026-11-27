# AGENTS.md — working conventions for AI agents (and humans)

Scope: repository-wide. Read this before changing code or docs.

- **Python via uv only.** `uv sync`, `uv run`, `uv add` (groups: `dev`, `docs`;
  extras: `ui`, `anthropic`, `bedrock`). Python 3.12 via `.python-version` — never
  the system Python. CI/images build with `uv sync --frozen`.
- **Verify before claiming done:** `uv run ruff format . && uv run ruff check . &&
  uv run lint-imports && uv run mypy src && uv run pytest`.
- **Architecture contracts** (import-linter, see ADR-0005): only `graph/` imports
  `neo4j`/`langchain_neo4j`; only `observability/`+`evals/` import `langfuse`. New
  top-level packages must be added to both contracts' `source_modules` lists.
- **Model calls** go through `llm/factory.py` as LangChain calls (ADR-0002).
- **Migrations:** numbered `graph/migrations/NNNN_*.cypher`, never edit applied files;
  runner records `(:_Migration)` nodes.
- **One path into the graph:** API, CLI, UI and worker all call the same layer
  functions; no business logic in `ui/` or `api/routes/`.
- **Docs:** user-facing changes update root `CHANGELOG.md` under `[Unreleased]`;
  decisions get an ADR (`docs/adr/`, immutable — supersede, don't edit); docstrings
  are rendered into the API reference. `uv run mkdocs build --strict` must pass.
- **Secrets:** never commit `.env` or corpora (`data/`). This repo is **public**.
- **Commits:** conventional, imperative subject; include changelog/ADR when relevant.
