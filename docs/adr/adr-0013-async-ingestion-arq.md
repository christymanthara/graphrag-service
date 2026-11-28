# ADR-0013: Async ingestion on Redis/ARQ with a job-status API

**Status:** Accepted · **Date:** 2026-11-28

## Context

Ingestion (especially audio/video with transcription and later community rebuilds)
is slow, and synchronous HTTP requests time out. The API needs to hand work to a
background worker without creating a second path into the graph.

## Decision

- **ARQ on Redis** is the job queue (compose gains `redis` + `worker` services;
  the worker container runs `arq graphrag_service.worker.app.WorkerSettings`,
  locally `make worker`). ARQ is asyncio-native, tiny, and reads settings from
  `GRAPHRAG_REDIS_URL`.
- **Worker tasks call the same functions as the CLI/API** — `ingest_document`,
  `resolve_entities`, `build_communities` — there is still exactly one path into
  the graph.
- **API contract**: `POST /v1/documents` now *enqueues* (202, returns `job_id`);
  `GET /v1/documents/jobs/{job_id}` reports status/result from Redis;
  `POST /v1/documents/sync` keeps the old synchronous behavior for environments
  without Redis (503 with a hint when the queue is unreachable).
- Job results expire after 24h (`keep_result`); clients should poll while
  `in_progress` and store the returned `doc_id`.
- Worker shutdown flushes Langfuse; each task runs under the standard logging
  setup so job logs are structured like API logs.

## Consequences

- Two processes to run locally (worker + Redis) — `docker compose up -d` starts
  both; the compose `worker` service builds the same image with a different command.
- Job status lives in Redis only; a flushed queue means "unknown job" — acceptable
  for a dev-tier queue, revisit with a durable store if production demands it.
