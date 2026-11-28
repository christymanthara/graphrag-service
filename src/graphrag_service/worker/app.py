"""ARQ worker: async ingestion and graph-maintenance jobs (phase 4, ADR-0013).

One path into the graph still holds — the worker calls the same pipeline and
maintenance functions as the CLI and API. Jobs are identified by ARQ job ids;
``GET /v1/documents/jobs/{job_id}`` reads their status from Redis.

Run locally: ``make worker`` (i.e. ``uv run arq
graphrag_service.worker.app.WorkerSettings``; needs Redis, see docker-compose).
"""

from typing import Any

from arq.connections import RedisSettings

from graphrag_service.config import get_settings
from graphrag_service.observability.logging import get_logger
from graphrag_service.observability.tracing import flush_observability

logger = get_logger(__name__)


async def ingest_document(
    ctx: dict[str, Any], source: str, text: str, semantic: bool = False
) -> dict[str, Any]:
    """Ingest a text document through the standard pipeline (async entry)."""
    import asyncio  # noqa: PLC0415

    from graphrag_service.ingestion.chunking import ChunkingConfig  # noqa: PLC0415
    from graphrag_service.ingestion.pipeline import ingest_text  # noqa: PLC0415

    def run() -> dict[str, Any]:
        result = ingest_text(source, text, config=ChunkingConfig(semantic=semantic))
        return {
            "doc_id": result.doc_id,
            "source": result.source,
            "kind": result.kind,
            "chunks": result.chunks,
            "entities": result.entities,
            "relations": result.relations,
            "segments": result.segments,
        }

    return await asyncio.to_thread(run)


async def resolve_entities(ctx: dict[str, Any], threshold: float = 0.92) -> dict[str, Any]:
    """Merge duplicate entities across the whole graph (fuzzy name matching)."""
    import asyncio  # noqa: PLC0415

    from graphrag_service.ingestion.resolution import resolve_entities as resolve  # noqa: PLC0415

    def run() -> dict[str, Any]:
        report = resolve(threshold=threshold)
        return {"merged": report.merged, "groups": report.groups}

    return await asyncio.to_thread(run)


async def build_communities(ctx: dict[str, Any], min_size: int = 2) -> dict[str, Any]:
    """Detect communities (GDS Leiden) and write LLM summaries."""
    import asyncio  # noqa: PLC0415

    from graphrag_service.ingestion.communities import build_communities as build  # noqa: PLC0415

    def run() -> dict[str, Any]:
        return build(min_size=min_size)

    return await asyncio.to_thread(run)


async def shutdown(ctx: dict[str, Any]) -> None:
    flush_observability()


class WorkerSettings:
    """ARQ configuration — run with ``arq graphrag_service.worker.app.WorkerSettings``."""

    functions = [ingest_document, resolve_entities, build_communities]
    on_shutdown = shutdown
    max_jobs = 4
    job_timeout = 1800  # video ingestion + summarization can be slow
    keep_result = 86400
    # plain attribute (ARQ reads .host/.port off it directly); built at import time
    redis_settings: RedisSettings = RedisSettings.from_dsn(get_settings().app.redis_url)
