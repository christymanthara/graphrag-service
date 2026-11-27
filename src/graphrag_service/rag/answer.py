"""The answer chain.

Phase 1: a traced LCEL chain without retrieval — proves model wiring and
Langfuse tracing end to end. Retrieval is composed into this chain in phase 3
by prepending retriever steps; the API, CLI and UI all call these functions.
"""

from collections.abc import AsyncIterator, Iterator
from typing import Any

from langchain_core.prompts import ChatPromptTemplate

from graphrag_service.llm.factory import get_chat_model
from graphrag_service.observability.tracing import get_langfuse_handler

SYSTEM_PROMPT = (
    "You are the answering engine of a GraphRAG service. Be precise and concise. "
    "When sources are provided, cite them; in phase 1 no retrieval is attached yet, "
    "so answer from general knowledge and say so."
)


def build_answer_chain() -> Any:
    """Return the base LCEL answer chain."""
    prompt = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT), ("human", "{question}")])
    return prompt | get_chat_model("answer")


def _callbacks() -> list[Any]:
    handler = get_langfuse_handler()
    return [handler] if handler is not None else []


def answer_question(question: str) -> str:
    """Run the answer chain synchronously (CLI, tests, worker)."""
    chain = build_answer_chain()
    result = chain.invoke({"question": question}, config={"callbacks": _callbacks()})
    return str(result.content)


def stream_answer(question: str) -> Iterator[str]:
    """Stream answer tokens synchronously (Gradio chat tab)."""
    chain = build_answer_chain()
    for chunk in chain.stream({"question": question}, config={"callbacks": _callbacks()}):
        yield str(chunk.content)


async def astream_answer(question: str) -> AsyncIterator[str]:
    """Stream answer tokens asynchronously (SSE API route)."""
    chain = build_answer_chain()
    async for chunk in chain.astream({"question": question}, config={"callbacks": _callbacks()}):
        yield str(chunk.content)
