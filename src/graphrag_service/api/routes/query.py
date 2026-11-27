"""Query endpoints (phase 1: direct answer, no retrieval yet)."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from graphrag_service.rag.answer import answer_question

router = APIRouter(tags=["query"])


class QueryRequest(BaseModel):
    """A user question."""

    question: str = Field(min_length=1, max_length=4000)


class QueryResponse(BaseModel):
    """The phase-1 answer (no citations until retrieval lands in phase 3)."""

    answer: str


@router.post("/query", response_model=QueryResponse)
async def post_query(body: QueryRequest) -> QueryResponse:
    """Answer a question through the traced chain."""
    return QueryResponse(answer=await _answer_in_thread(body.question))


async def _answer_in_thread(question: str) -> str:
    import asyncio

    return await asyncio.to_thread(answer_question, question)
