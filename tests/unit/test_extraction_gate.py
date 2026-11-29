"""Unit tests for the ingestion extraction gate (ADR-0012/0015)."""

import pytest

from graphrag_service.config import get_settings
from graphrag_service.llm.factory import chat_credentials_available


def test_credentials_present_by_default_in_tests() -> None:
    assert chat_credentials_available() is True


def test_credentials_absent_when_key_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    try:
        assert chat_credentials_available() is False
    finally:
        get_settings.cache_clear()
