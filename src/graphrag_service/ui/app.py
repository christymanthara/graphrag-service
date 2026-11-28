"""Gradio Blocks app.

Phase 3: Chat tab (retrieval-augmented, streaming) + Inspector tab (retrieval
debugger — the answer plus the exact chunks/citations the model was shown).
The Gradio session hash keys conversation memory (ADR-0007). Phase 4 adds the
document ingest tab.
"""

from collections.abc import Iterator
from typing import Any

import gradio

from graphrag_service.rag.answer import answer_question, stream_answer


def _chat(message: str, history: list[Any], request: gradio.Request) -> Iterator[str]:
    """Gradio chat callback: stream tokens with server-side thread memory.

    The ``gradio.Request`` annotation is required — Gradio injects the request
    (and its session_hash) only for parameters annotated with exactly that type.
    """
    session_hash = getattr(request, "session_hash", None)
    session_id = f"gr-{session_hash}" if session_hash else "gr-anonymous"
    yield from stream_answer(message, session_id=session_id)


def _inspect(question: str) -> tuple[str, Any]:
    """Inspector callback: retrieval-backed answer + citations table."""
    result = answer_question(question, retrieve=True)
    rows = [
        [
            c.index,
            c.source,
            f"{c.score:.4f}",
            c.origin,
            f"{c.start_s:.1f}s–{c.end_s:.1f}s" if c.start_s is not None else "—",
            c.snippet,
        ]
        for c in result.citations
    ]
    table = {
        "headers": ["#", "source", "RRF score", "origin", "time", "snippet"],
        "rows": rows or [["—", "no results", "—", "—", "—", "—"]],
    }
    return result.answer, table


def build_demo() -> Any:
    """Build the Gradio Blocks demo (import gradio lazily)."""
    import gradio as gr  # noqa: PLC0415

    with gr.Blocks(title="graphrag-service") as demo:
        gr.Markdown(
            "# graphrag-service\n"
            "Phase 3: answers are retrieval-augmented (hybrid vector + keyword + "
            "entity search) and carry citations. Every exchange is traced to Langfuse."
        )
        with gr.Tabs():
            with gr.Tab("Chat"):
                gr.ChatInterface(
                    _chat,
                    examples=["What is GraphRAG in one sentence?"],
                )
            with gr.Tab("Inspector"):
                gr.Markdown(
                    "Retrieval debugger: see the answer **and** the exact context "
                    "blocks the model was shown, with provenance and RRF scores."
                )
                question = gr.Textbox(label="Question", placeholder="Ask about the corpus…")
                run = gr.Button("Run", variant="primary")
                answer = gr.Textbox(label="Answer", lines=6)
                citations = gr.DataFrame(
                    headers=["#", "source", "RRF score", "origin", "time", "snippet"],
                    label="Retrieved context",
                    interactive=False,
                )
                run.click(_inspect, inputs=[question], outputs=[answer, citations])
                question.submit(_inspect, inputs=[question], outputs=[answer, citations])
    return demo


def create_ui_asgi_app() -> Any:
    """Return a standalone FastAPI app hosting the demo at / (dev mode)."""
    import fastapi  # noqa: PLC0415
    from gradio import mount_gradio_app  # noqa: PLC0415

    app = fastapi.FastAPI(title="graphrag-service-ui")
    mount_gradio_app(app, build_demo(), path="/")
    return app
