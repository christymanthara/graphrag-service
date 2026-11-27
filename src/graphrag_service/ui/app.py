"""Gradio Blocks app.

Phase 1: chat tab streaming the history-aware answer chain (ADR-0007). The
Gradio session hash keys the conversation thread, so every exchange in one
page load shares memory and one Langfuse session. Phase 3/4 add the retrieval
inspector (chunks, Cypher, provenance) and document ingest tab.
"""

from collections.abc import Iterator
from typing import Any

from graphrag_service.rag.answer import stream_answer


def _chat(message: str, history: list[Any], request: Any) -> Iterator[str]:
    """Gradio chat callback: stream tokens with server-side thread memory."""
    session_hash = getattr(request, "session_hash", None)
    session_id = f"gr-{session_hash}" if session_hash else "gr-anonymous"
    yield from stream_answer(message, session_id=session_id)


def build_demo() -> Any:
    """Build the Gradio Blocks demo (import gradio lazily)."""
    import gradio as gr  # noqa: PLC0415

    with gr.Blocks(title="graphrag-service") as demo:
        gr.Markdown(
            "# graphrag-service\n"
            "Phase 1 demo: answers come straight from the LLM — graph retrieval "
            "arrives in phase 3. Every exchange is traced to Langfuse."
        )
        gr.ChatInterface(
            _chat,
            examples=["What is GraphRAG in one sentence?"],
        )
    return demo


def create_ui_asgi_app() -> Any:
    """Return a standalone FastAPI app hosting the demo at / (dev mode)."""
    import fastapi  # noqa: PLC0415
    from gradio import mount_gradio_app  # noqa: PLC0415

    app = fastapi.FastAPI(title="graphrag-service-ui")
    mount_gradio_app(app, build_demo(), path="/")
    return app
