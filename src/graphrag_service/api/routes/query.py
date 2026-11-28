"""Query endpoints (phase 3): retrieval-augmented answers with citations."""

import asyncio
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel, Field

from graphrag_service.rag.answer import answer_question
from graphrag_service.rag.schemas import Citation

router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    """A user question, optionally continuing an existing thread."""

    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=100)
    retrieve: bool = Field(default=True, description="Set false to skip retrieval")
    k: int = Field(default=6, ge=1, le=20, description="Context blocks to retrieve")


class QueryResponse(BaseModel):
    """Answer with citations, plus the thread id for follow-ups."""

    answer: str
    citations: list[Citation]
    session_id: str
    question: str


@router.post("/query", response_model=QueryResponse)
async def post_query(body: QueryRequest) -> QueryResponse:
    """Answer a question through the retrieval-augmented, traced chain."""
    session_id = body.session_id or uuid4().hex
    result = await asyncio.to_thread(
        answer_question, body.question, session_id, body.retrieve, body.k
    )
    return QueryResponse(
        answer=result.answer,
        citations=result.citations,
        session_id=session_id,
        question=result.question,
    )
