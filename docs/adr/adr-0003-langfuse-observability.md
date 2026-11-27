# ADR-0003: Langfuse for tracing, evaluation and prompt management

**Status:** Accepted · **Date:** 2026-11-27

## Context

A production GraphRAG needs LLM observability, offline evals, and versioned prompts.
Langfuse SDK 5.x is OpenTelemetry-based and ships the LangChain integration in the
main package (`langfuse.langchain.CallbackHandler`), plus datasets/experiments and
prompt management. Self-hosting Langfuse requires ClickHouse, Postgres, Redis and
object storage.

## Decision

- Langfuse **cloud** first (data-residency concerns may revisit self-hosting later).
- All `langfuse` imports are confined to `observability/` (and `evals/`); the handler
  is created in `observability/tracing.py` and attached to every chain call.
- Tracing degrades silently when keys are missing (`LANGFUSE_ENABLED=false` or empty
  keys → no handler, no crash) — observability must never break the service.
- Flushing happens at process shutdown and after short-lived CLI jobs.
- Evals run as Langfuse experiments against golden datasets; CI gates on regression
  once phase 3 lands.

## Consequences

- Zero-friction enable/disable per environment; no infra burden locally.
- Dependency on cloud availability for *observability only* — the serving path
  never blocks on Langfuse.
