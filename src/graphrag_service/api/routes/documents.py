"""Document ingestion endpoints (phase 4): async via the ARQ worker.

``POST /v1/documents`` enqueues an ingest job (202 + job_id);
``GET /v1/documents/jobs/{job_id}`` reports status and the result when done.
The synchronous path remains available as ``POST /v1/documents/sync`` for
environments without Redis.
"""

import asyncio
from typing import Any, Literal
from uuid import uuid4

from arq import create_pool
from arq.jobs import Job
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from graphrag_service.config import get_settings
from graphrag_service.ingestion.pipeline import ingest_text

router = APIRouter(tags=["documents"])


class IngestTextRequest(BaseModel):
    """A raw text document to ingest."""

    source: str = Field(min_length=1, max_length=200, description="Human label (e.g. filename)")
    text: str = Field(min_length=1, max_length=2_000_000)


class IngestAccepted(BaseModel):
    job_id: str
    status: Literal["queued"] = "queued"


class IngestResponse(BaseModel):
    """Synchronous ingestion result (POST /v1/documents/sync)."""

    doc_id: str
    source: str
    kind: str
    chunks: int
    entities: int
    relations: int
    segments: int = 0


class JobStatus(BaseModel):
    job_id: str
    status: str
    result: dict[str, Any] | None = None
    error: str | None = None


_pool: Any = None


async def _pool_or_503() -> Any:
    """Lazily create the ARQ Redis pool; raise 503 when Redis is unreachable."""
    global _pool
    if _pool is None:
        try:
            _pool = await create_pool(_redis_settings())
        except Exception as exc:  # noqa: BLE001 — Redis down is an operational state
            raise HTTPException(
                status_code=503,
                detail=(
                    f"queue unavailable ({exc}); start Redis (docker compose up redis) "
                    "or use POST /v1/documents/sync"
                ),
            ) from exc
    return _pool


def _redis_settings() -> Any:
    from arq.connections import RedisSettings  # noqa: PLC0415

    return RedisSettings.from_dsn(get_settings().app.redis_url)


@router.post("/documents", response_model=IngestAccepted, status_code=202)
async def post_document(body: IngestTextRequest) -> IngestAccepted:
    """Enqueue an ingestion job on the worker."""
    pool = await _pool_or_503()
    job = await pool.enqueue_job("ingest_document", body.source, body.text, _job_id=uuid4().hex)
    return IngestAccepted(job_id=str(job.job_id))


@router.get("/documents/jobs/{job_id}", response_model=JobStatus)
async def get_document_job(job_id: str) -> JobStatus:
    """Report the status/result of an ingestion job."""
    pool = await _pool_or_503()
    job = Job(job_id, pool)
    status = str(await job.status()).rsplit(".", 1)[-1]  # "JobStatus.complete" → "complete"
    result: dict[str, Any] | None = None
    error: str | None = None
    if status == "complete":
        info = None
        try:
            info = await job.result_info()
        except Exception:  # noqa: BLE001 — failed results store pickled exceptions that
            # may not deserialize in this process (e.g. provider error classes)
            status = "failed"
            error = "job failed; result unavailable in the API process (see worker logs)"
        if info is not None:
            if info.success and isinstance(info.result, dict):
                result = dict(info.result)
            elif not info.success:
                status = "failed"
                error = str(info.result)[:500] if info.result is not None else "job failed"
    elif status == "not_found":
        error = "unknown job id (result may have expired)"
    return JobStatus(job_id=job_id, status=status, result=result, error=error)


@router.post("/documents/sync", response_model=IngestResponse)
async def post_document_sync(body: IngestTextRequest) -> IngestResponse:
    """Ingest a text document synchronously (no queue required)."""
    result = await asyncio.to_thread(ingest_text, body.source, body.text)
    return IngestResponse(
        doc_id=result.doc_id,
        source=result.source,
        kind=result.kind,
        chunks=result.chunks,
        entities=result.entities,
        relations=result.relations,
        segments=result.segments,
    )
