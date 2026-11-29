# ADR-0015: Bitemporal versioning, merge governance, and conflict detection

**Status:** Accepted · **Date:** 2026-11-29

## Context

The designs were borrowed from [deeplethe/utopia](https://github.com/deeplethe/utopia)
per [issue #1](https://github.com/christymanthara/graphrag-service/issues/1) (Option A of
the evaluation). Three gaps in our graph: re-ingesting a changed document left two
unrelated versions with no linkage; `graphrag resolve` merged entities with no human
oversight; and entity-level differences between document versions were silently lost.

## Decision

**1. Document supersession chains.** Re-ingesting the same `source`/`kind` with
different content creates a new Document version and links
`(old)-[:SUPERSEDED_BY]->(new)` with `supersededAt` on the old node. Identical
content stays a no-op (existing content-hash idempotency). Retrieval (vector,
keyword, entity legs) excludes chunks of superseded documents — current knowledge
only, history preserved in the graph.

**2. Merge governance.** The default flow is *propose → review → approve/reject*:
`graphrag resolve propose` scans for near-duplicates and creates
`(:MergeProposal {id, keepId, dupIds, status: 'pending'})` nodes (deterministic ids
prevent duplicate proposals); `graphrag resolve list/approve/reject` operate on
them; `apply-all` keeps the old auto-merge behavior for the no-governance path.
The worker task proposes rather than merges. Canonical selection logic (degree,
then shorter name) is unchanged from ADR-0014.

**3. Conflict detection.** When a version supersedes another, entity-level
differences between the versions are recorded as
`(:Conflict {id, type, detail, status: 'open'})` with
`[:CONFLICTS_WITH]->(:Document)`: `entity_type_changed` (same normalized name,
different declared type) and `entity_absent` (entity no longer mentioned in the new
version). `graphrag conflicts` lists open items; `--resolve <id>` closes them.
Statement-level (NLI) conflict detection needs chat-LLM budget and is deferred.

## Consequences

- Re-ingestion is no longer purely additive: changed content *replaces* the active
  version while preserving history. Direct doc-id links (e.g. old citations) keep
  working — the old version remains queryable by id.
- `resolve` without subcommand is gone (breaking CLI change): use
  `resolve propose` / `resolve apply-all`. The worker now proposes, never merges.
- Conflicts accumulate as open items; they are advisory, not blocking — resolution
  is a review action, and `entity_absent` will fire on every legitimate trim.
- Migration `0006` adds uniqueness constraints for proposals and conflicts.
