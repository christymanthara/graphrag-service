"""The answer chain.

History-aware via Neo4j-backed session memory (tier 1, ADR-0007): pass a
``session_id`` to continue a thread, omit it for a stateless single-turn call.
Retrieval composes into this chain in phase 3; the API, CLI and UI all call
these functions.
"""

from collections.abc import AsyncIterator, Iterator
from contextlib import nullcontext
from typing import Any

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from graphrag_service.config import get_settings
from graphrag_service.graph.repositories import chat_history
from graphrag_service.llm.factory import get_chat_model
from graphrag_service.observability.tracing import get_langfuse_handler, langfuse_session

SYSTEM_PROMPT = (
    "You are the answering engine of a GraphRAG service. Be precise and concise. "
    "When sources are provided, cite them. Use the conversation history to resolve "
    "references like 'that' or 'the second one'; retrieval is not attached yet, so "
    "answer from general knowledge when no sources are given."
)


def build_answer_prompt() -> ChatPromptTemplate:
    """Return the answer prompt (history placeholder included); testable without a model."""
    return ChatPromptTemplate.from_messages(
        [("system", SYSTEM_PROMPT), MessagesPlaceholder("history"), ("human", "{question}")]
    )


def build_answer_chain() -> Any:
    """Return the LCEL answer chain (prompt | model)."""
    return build_answer_prompt() | get_chat_model("answer")


def _callbacks() -> list[Any]:
    handler = get_langfuse_handler()
    return [handler] if handler is not None else []


def _recent_history(session_id: str | None) -> list[Any]:
    if not session_id:
        return []
    window = get_settings().app.chat_history_window
    return list(chat_history.load_recent_messages(session_id, window))


def answer_question(question: str, session_id: str | None = None) -> str:
    """Run the answer chain synchronously (CLI, tests, worker)."""
    chain = build_answer_chain()
    history = _recent_history(session_id)
    with langfuse_session(session_id) if session_id else nullcontext():
        result = chain.invoke(
            {"question": question, "history": history}, config={"callbacks": _callbacks()}
        )
    if session_id:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", str(result.content))
    return str(result.content)


def stream_answer(question: str, session_id: str | None = None) -> Iterator[str]:
    """Stream answer tokens synchronously (Gradio chat tab)."""
    chain = build_answer_chain()
    history = _recent_history(session_id)
    chunks: list[str] = []
    with langfuse_session(session_id) if session_id else nullcontext():
        for chunk in chain.stream(
            {"question": question, "history": history}, config={"callbacks": _callbacks()}
        ):
            text = str(chunk.content)
            chunks.append(text)
            yield text
    if session_id and chunks:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", "".join(chunks))


async def astream_answer(question: str, session_id: str | None = None) -> AsyncIterator[str]:
    """Stream answer tokens asynchronously (SSE API route)."""
    chain = build_answer_chain()
    history = _recent_history(session_id)
    chunks: list[str] = []
    with langfuse_session(session_id) if session_id else nullcontext():
        async for chunk in chain.astream(
            {"question": question, "history": history}, config={"callbacks": _callbacks()}
        ):
            text = str(chunk.content)
            chunks.append(text)
            yield text
    if session_id and chunks:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", "".join(chunks))
