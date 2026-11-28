"""Document ingestion endpoints (synchronous path; worker offload lands in phase 4)."""

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel, Field

from graphrag_service.ingestion.pipeline import ingest_text

router = APIRouter(tags=["documents"])


class IngestTextRequest(BaseModel):
    """A raw text document to ingest."""

    source: str = Field(min_length=1, max_length=200, description="Human label (e.g. filename)")
    text: str = Field(min_length=1, max_length=2_000_000)


class IngestResponse(BaseModel):
    """Summary of the ingestion run; re-posting the same text is a no-op."""

    doc_id: str
    source: str
    kind: str
    chunks: int
    entities: int
    relations: int
    segments: int = 0


@router.post("/documents", response_model=IngestResponse)
async def post_document(body: IngestTextRequest) -> IngestResponse:
    """Ingest a text document through the single pipeline path."""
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
