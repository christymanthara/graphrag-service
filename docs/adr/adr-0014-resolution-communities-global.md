# ADR-0014: Entity resolution, communities and global search

**Status:** Accepted · **Date:** 2026-11-28

## Context

LLM extraction produces near-duplicate entities ("OpenAI Global" / "OpenAI Globals"),
and broad questions ("what is this corpus about?") cannot be answered from chunks
alone — GraphRAG's answer is to group entities into communities and reason over
summaries.

## Decision

**Entity resolution** (`ingestion/resolution.py`, `graphrag resolve`):
- Clustering is *deterministic and conservative*: names normalized, partitioned by
  type, greedily grouped when adjacent `difflib` similarity ≥ 0.92 (configurable).
- The canonical entity is the group member with the most chunk mentions (degree),
  tie-broken by shorter name; `MENTIONED_IN` edges are re-pointed, `RELATED` edges
  recreated with direction preserved (`kind` on the generic edge makes this safe),
  duplicates `DETACH DELETE`d.
- LLM confirmation is deliberately deferred — false merges are worse than missed
  merges; the threshold is the tuning knob.

**Communities** (`ingestion/communities.py`, `graphrag communities`):
- GDS **Leiden** over an undirected projection of `(:Entity)-[:RELATED]`, writing
  `communityId` per entity; the projection is dropped after each run.
- One LLM summary per community (≥ 2 members): member names + up to 5 chunk
  excerpts → 3–5 sentence summary on `(:Community {id: "community:<n>", summary})`
  with `(:Entity)-[:IN_COMMUNITY]->(:Community)`. Rebuilds delete stale Community
  nodes first — detection output replaces, never appends.
- Requires the GDS plugin (compose installs it); an empty graph degrades to a
  logged no-op, never an error.

**Global search** (`retrieval/global_search.py`):
- A fourth hybrid leg: embed the question and the community summaries, rank by
  cosine, return the top summaries as context blocks (`origin="global"`). Fusion
  is the same RRF as the other legs, so broad questions blend summary-level and
  chunk-level evidence; citations point at `community:<n>` sources.
- Scale limit: all summaries are embedded per query — bounded by community count
  (small); move to a Community vector index if that ever stops being true.

## Consequences

- `resolve` and `communities` are graph-maintenance commands, not per-ingest
  steps — run them (or the worker tasks) after ingesting a batch.
- Community summaries call the chat model; cost scales with community count.
- Global-search citations reference summaries, not source documents — the
  inspector shows the summary text itself.
