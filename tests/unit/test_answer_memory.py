"""Unit tests for the history-aware answer chain (ADR-0007/0010)."""

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import MessagesPlaceholder

from graphrag_service.config import Settings
from graphrag_service.rag.answer import build_rag_prompt


def test_prompt_contains_history_placeholder() -> None:
    prompt = build_rag_prompt()
    placeholders = [m for m in prompt.messages if isinstance(m, MessagesPlaceholder)]
    assert len(placeholders) == 1
    assert placeholders[0].variable_name == "history"


def test_prompt_accepts_history_and_context() -> None:
    prompt = build_rag_prompt()
    value = prompt.invoke(
        {
            "question": "what about that?",
            "history": [HumanMessage("hi"), AIMessage("hello")],
            "context": "[1] source=x\ncontext text",
        }
    )
    assert value.messages[0].content.startswith("You are")
    assert value.messages[1].content == "hi"
    assert value.messages[2].content == "hello"
    assert "what about that?" in value.messages[3].content
    assert "[1] source=x" in value.messages[3].content


def test_history_window_setting_default() -> None:
    assert Settings().app.chat_history_window == 10
