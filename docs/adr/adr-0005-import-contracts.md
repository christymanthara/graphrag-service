# ADR-0005: Architecture boundaries enforced by import-linter

**Status:** Accepted · **Date:** 2026-11-27

## Context

The layer structure in [Architecture](../architecture.md) — Neo4j confined to `graph/`,
Langfuse confined to `observability/`/`evals/` — is the main maintainability lever
(swapping providers or stores must stay local). Conventions drift without enforcement.

## Decision

`import-linter` (dev group, run in `make lint` and CI) enforces two `forbidden`
contracts configured in `pyproject.toml`:

1. Only `graph/` may import `neo4j` / `langchain_neo4j`.
2. Only `observability/` / `evals/` may import `langfuse`.

Both run with `include_external_packages = true` (external forbidden modules require
it) and **`allow_indirect_imports = true`**: going *through* the sanctioned layer is
fine; importing the third-party package *directly* from anywhere else fails the build.

## Consequences

- The first contract draft failed because the default forbidden contract also checks
  *indirect* chains — hence `allow_indirect_imports`. Remember this if adding
  contracts.
- Adding a new top-level package means updating both contracts' `source_modules`
  lists (CI will remind you).
- New heavy third-party libs (a vector store, a queue client) should get the same
  treatment: one owning layer, one contract.
