"""The answer chain (phase 3): retrieval → context → answer with citations.

Pass ``retrieve=False`` for the phase-1 behavior (no context). History-aware
via Neo4j-backed session memory (ADR-0007). The API, CLI and UI all call these
functions.
"""

from collections.abc import AsyncIterator, Iterator
from contextlib import nullcontext
from typing import Any

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from graphrag_service.config import get_settings
from graphrag_service.graph.repositories import chat_history
from graphrag_service.llm.factory import get_chat_model
from graphrag_service.observability.tracing import get_langfuse_handler, langfuse_session
from graphrag_service.rag.schemas import Answer, Citation
from graphrag_service.retrieval.base import Retrieved, format_timestamp
from graphrag_service.retrieval.hybrid import HybridOptions, hybrid_search

SYSTEM_PROMPT = (
    "You are the answering engine of a GraphRAG service. Answer using the CONTEXT "
    "blocks when they contain relevant information, and cite the block numbers "
    "like [1] for every claim taken from a context block. If the context is "
    "insufficient, say so and answer from general knowledge without fabricating "
    "citations. Be precise and concise."
)


def build_rag_prompt() -> ChatPromptTemplate:
    """The retrieval-augmented prompt (history + context placeholders)."""
    return ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder("history"),
            ("human", "{question}\n\nCONTEXT:\n{context}"),
        ]
    )


def build_context(retrieved: list[Retrieved]) -> tuple[str, list[Citation]]:
    """Render numbered context blocks and the matching citation list."""
    blocks: list[str] = []
    citations: list[Citation] = []
    for index, item in enumerate(retrieved, start=1):
        stamp = ""
        if item.start_s is not None:
            stamp = f" ({format_timestamp(item.start_s)}–{format_timestamp(item.end_s)})"
        blocks.append(f"[{index}] source={item.source}{stamp}\n{item.text}")
        citations.append(
            Citation(
                index=index,
                chunk_id=item.chunk_id,
                doc_id=item.doc_id,
                source=item.source,
                score=item.score,
                origin=item.origin,
                start_s=item.start_s,
                end_s=item.end_s,
                snippet=item.snippet(),
            )
        )
    return "\n\n".join(blocks), citations


def _callbacks() -> list[Any]:
    handler = get_langfuse_handler()
    return [handler] if handler is not None else []


def _recent_history(session_id: str | None) -> list[Any]:
    if not session_id:
        return []
    window = get_settings().app.chat_history_window
    return list(chat_history.load_recent_messages(session_id, window))


def retrieve_context(question: str, k: int = 6) -> list[Retrieved]:
    """One entry point for hybrid retrieval (API /v1/search, RAG, inspector)."""
    return hybrid_search(question, HybridOptions(k=k))


def answer_question(
    question: str, session_id: str | None = None, retrieve: bool = True, k: int = 6
) -> Answer:
    """Retrieve, then answer with citations (synchronous; CLI, tests, API)."""
    retrieved = retrieve_context(question, k) if retrieve else []
    context, citations = build_context(retrieved)
    chain = build_rag_prompt() | get_chat_model("answer")
    history = _recent_history(session_id)
    with langfuse_session(session_id) if session_id else nullcontext():
        result = chain.invoke(
            {"question": question, "history": history, "context": context},
            config={"callbacks": _callbacks()},
        )
    answer_text = str(result.content)
    if session_id:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", answer_text)
    return Answer(question=question, answer=answer_text, citations=citations)


def stream_answer(question: str, session_id: str | None = None, k: int = 6) -> Iterator[str]:
    """Stream answer tokens (Gradio chat tab). Retrieval context is attached;
    citations are visible in the inspector tab and the API response."""
    retrieved = retrieve_context(question, k)
    context, _citations = build_context(retrieved)
    chain = build_rag_prompt() | get_chat_model("answer")
    history = _recent_history(session_id)
    chunks: list[str] = []
    with langfuse_session(session_id) if session_id else nullcontext():
        for chunk in chain.stream(
            {"question": question, "history": history, "context": context},
            config={"callbacks": _callbacks()},
        ):
            text = str(chunk.content)
            chunks.append(text)
            yield text
    if session_id and chunks:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", "".join(chunks))


async def astream_answer(
    question: str, session_id: str | None = None, k: int = 6
) -> AsyncIterator[str]:
    """Stream answer tokens asynchronously (SSE API route)."""
    retrieved = retrieve_context(question, k)
    context, _citations = build_context(retrieved)
    chain = build_rag_prompt() | get_chat_model("answer")
    history = _recent_history(session_id)
    chunks: list[str] = []
    with langfuse_session(session_id) if session_id else nullcontext():
        async for chunk in chain.astream(
            {"question": question, "history": history, "context": context},
            config={"callbacks": _callbacks()},
        ):
            text = str(chunk.content)
            chunks.append(text)
            yield text
    if session_id and chunks:
        chat_history.append_message(session_id, "human", question)
        chat_history.append_message(session_id, "ai", "".join(chunks))
