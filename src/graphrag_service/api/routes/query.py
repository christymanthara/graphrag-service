"""Query endpoints (phase 1: direct answer, no retrieval yet).

Conversation memory (ADR-0007): pass ``session_id`` to continue a thread; omit
it to start one — the response always returns the id so callers can resume.
"""

import asyncio
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel, Field

from graphrag_service.rag.answer import answer_question

router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    """A user question, optionally continuing an existing thread."""

    question: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=100)


class QueryResponse(BaseModel):
    """The answer plus the thread id for follow-ups."""

    answer: str
    session_id: str


@router.post("/query", response_model=QueryResponse)
async def post_query(body: QueryRequest) -> QueryResponse:
    """Answer a question through the traced chain, remembering the thread."""
    session_id = body.session_id or uuid4().hex
    answer = await asyncio.to_thread(answer_question, body.question, session_id)
    return QueryResponse(answer=answer, session_id=session_id)
