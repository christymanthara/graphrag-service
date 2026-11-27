# ADR-0006: MkDocs Material over Docusaurus for the docs site

**Status:** Accepted · **Date:** 2026-11-27

## Context

The repo needed a durable documentation surface: a hosted site for reference, decision
records, and a rendered changelog. Docusaurus was named as the candidate. It is
excellent — but Node-based: adding it to a Python/uv repo introduces a second
toolchain (npm install, lockfile, upgrades) whose only job is rendering Markdown.

MkDocs Material is feature-comparable for this use case (search, versioning via
`mike`, API reference pages, dark mode) and is pure Python — one more dev dependency
group instead of one more runtime.

## Decision

- **MkDocs Material** (`docs` dependency group via uv) with `mkdocstrings` for the
  Python API reference generated from `src/` docstrings.
- Docs live in `docs/` alongside code; the root `CHANGELOG.md` is embedded into the
  site via pymdownx snippets (single source, rendered on GitHub too).
- `mkdocs build --strict` runs in CI; a GitHub Pages deploy workflow publishes on
  every push to `main`.
- Versioned docs via `mike` are deferred until the first tagged release.

## Consequences

- No Node toolchain in the repo; docs and code share the lockfile and CI runner.
- Docusaurus remains the fallback if React-based docs components or i18n are ever
  genuinely needed — the content is plain Markdown and portable.
- Docstrings are user-facing: keep them accurate; `mkdocstrings` renders them.
