"""Unit tests for the history-aware answer chain (ADR-0007)."""

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import MessagesPlaceholder

from graphrag_service.config import Settings
from graphrag_service.rag.answer import build_answer_prompt


def test_prompt_contains_history_placeholder() -> None:
    prompt = build_answer_prompt()
    placeholders = [m for m in prompt.messages if isinstance(m, MessagesPlaceholder)]
    assert len(placeholders) == 1
    assert placeholders[0].variable_name == "history"


def test_prompt_accepts_message_history() -> None:
    prompt = build_answer_prompt()
    value = prompt.invoke(
        {"question": "what about that?", "history": [HumanMessage("hi"), AIMessage("hello")]}
    )
    assert value.messages[0].content.startswith("You are")
    assert value.messages[1].content == "hi"
    assert value.messages[2].content == "hello"
    assert value.messages[3].content == "what about that?"


def test_history_window_setting_default() -> None:
    assert Settings().app.chat_history_window == 10
