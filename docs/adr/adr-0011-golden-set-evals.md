# ADR-0011: Golden-set evals as a regression gate

**Status:** Accepted · **Date:** 2026-11-28

## Context

Retrieval and answering change often (prompts, models, fusion weights). Without a
measured baseline, regressions ship silently. The harness must run *cheaply*
everywhere (CI, laptop) while still measuring what matters.

## Decision

- **Two-layer evaluation** (`evals/`):
  1. *Retrieval gate* (always, deterministic): for each golden case, does hybrid
     retrieval surface the expected source in the top-k? No API keys needed.
  2. *Grounding judge* (when credentials exist): run the answer chain and an
     LLM-as-judge check that every factual claim is supported by the retrieved
     context. Skipped silently when no key is configured.
- **Dataset**: `evals/datasets/golden.jsonl` — one case per line
  (`question`, `expected_source`, `expected_keywords`) — paired with a small
  bundled corpus (`datasets/corpus/*.md`) so the harness runs out of the box.
  Real corpora replace it as the project grows; the format stays.
- **Gate**: `graphrag eval` ingests the bundled corpus if missing (idempotent),
  runs the cases and exits non-zero below `--threshold` (default 0.8). CI wiring
  (nightly run) lands in phase 5; locally it is a pre-commit-grade check.
- Langfuse dataset-experiment wiring is deferred: the answer chain already traces
  every eval invocation to Langfuse, so results are inspectable there without
  extra API surface. Scores will be pushed as experiments in phase 5.

## Consequences

- Adding corpus docs means adding golden cases — the dataset is the contract
  between ingestion and quality, treat changes like schema changes (review).
- The judge is advisory (model-dependent); the retrieval gate is the hard gate.
