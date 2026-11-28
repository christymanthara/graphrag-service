# Working on this repo

## Everyday commands

```bash
make setup        # uv sync (all extras + dev group)
make fmt          # ruff format + autofix
make lint         # ruff check + import contracts + mypy
make test         # unit tests
make dev          # API on :8000
make docs         # docs site with live reload on :8010 (mkdocs serve)
make docs-build   # strict docs build (what CI runs)
```

Everything runs through **uv** — never pip/venv directly. Python version is pinned in
`.python-version`; uv installs it. `uv.lock` is committed; CI and Docker build with
`--frozen`.

## Conventions

- **Type hints everywhere** (`mypy` runs over `src/`, `disallow_untyped_defs`).
- **Linters**: ruff (`E,F,W,I,UP,B,C4,SIM`) + import-linter contracts. See
  [ADR-0005](adr/adr-0005-import-contracts.md) before adding cross-layer imports.
- **Lazy imports** for heavy/integration modules (`gradio`, `langfuse`, `arq`) so
  minimal installs keep working.
- **Tests**: unit tests mirror `src/` under `tests/unit/`; Docker-backed tests get
  `@pytest.mark.integration`; end-to-end gets `-m e2e`. Default pytest run excludes both.

## Adding a schema migration

1. Create `src/graphrag_service/graph/migrations/NNNN_description.cypher`
   (zero-padded, monotonic — never edit an already-applied file).
2. Statements separated by `;` + newline. Comments-only blocks are ignored.
3. `uv run graphrag db migrate` applies and records `(:_Migration {id})`.
4. Add a unit test if the file introduces new splitting edge cases; integration tests
   run migrations against a real Neo4j testcontainer.

## Adding a decision record (ADR)

1. Copy the format of [ADR-0001](adr/adr-0001-uv-single-package.md) into
   `docs/adr/adr-NNNN-short-title.md` (next number, `Status: Accepted`).
2. Keep it short: Context → Decision → Consequences. ADRs are immutable once
   accepted — supersede with a new one instead of editing.
3. Link it in `mkdocs.yml` nav and from the affected code's docstring.

## Changelog discipline

Every user-visible change adds an entry under `## [Unreleased]` in the root
`CHANGELOG.md` (Keep a Changelog format: Added / Changed / Fixed / Removed).
On release, rename the section to the version and date. The docs site renders the
root file directly — edit one file only.

## Releases (from phase 5)

Tags drive the release workflow: image build/sign, deploy overlays. Until then,
`main` is the single deployment candidate and the changelog is the release record.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 | Skeleton: settings, logging, tracing, driver, migrations, API, UI, CLI, CI, Docker | ✅ shipped |
| 2 | Ingestion pipeline: loaders (incl. media), chunking, extraction, writer, `graphrag ingest` | ✅ shipped |
| 3 | Retrievers (hybrid: vector/keyword/entity, RRF), citations, evals + inspector tab | ✅ shipped |
| 4 | Redis/ARQ worker, async ingest, entity resolution, communities, global search | ✅ shipped |
| 5 | Hardening: redaction, rate limits, k8s overlays, release pipeline | next |
