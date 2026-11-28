"""Search endpoint (phase 3): raw hybrid retrieval, no LLM involved.

This is the debugging/inspection surface — the same retrieval the answer chain
uses, exposed so the inspector tab and tests can see exactly what the model
would be shown.
"""

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel, Field

from graphrag_service.rag.schemas import RetrievedItem
from graphrag_service.retrieval.base import Retrieved
from graphrag_service.retrieval.hybrid import HybridOptions, hybrid_search

router = APIRouter(tags=["search"])


class SearchRequest(BaseModel):
    """A retrieval-only query."""

    question: str = Field(min_length=1, max_length=4000)
    k: int = Field(default=6, ge=1, le=20)
    semantic: bool = True
    keywords: bool = True
    entities: bool = True


@router.post("/search", response_model=list[RetrievedItem])
async def post_search(body: SearchRequest) -> list[RetrievedItem]:
    """Run hybrid retrieval and return ranked chunks with provenance."""
    options = HybridOptions(
        k=body.k, semantic=body.semantic, keywords=body.keywords, entities=body.entities
    )
    retrieved: list[Retrieved] = await asyncio.to_thread(hybrid_search, body.question, options)
    return [
        RetrievedItem(
            chunk_id=r.chunk_id,
            doc_id=r.doc_id,
            source=r.source,
            score=r.score,
            origin=r.origin,
            text=r.text,
            start_s=r.start_s,
            end_s=r.end_s,
        )
        for r in retrieved
    ]
