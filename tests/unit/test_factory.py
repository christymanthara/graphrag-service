"""Unit tests for the model factories, incl. OpenAI-compatible base URLs."""

import pytest
from openai import OpenAI

from graphrag_service.llm.factory import get_audio_client, get_chat_model, get_embeddings


@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """A key is required at client-construction time; empty base URLs = official OpenAI."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "")
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "")


def test_chat_model_uses_default_endpoint_without_base_url() -> None:
    model = get_chat_model()
    assert getattr(model, "openai_api_base", None) is None


def test_chat_model_honors_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1234/v1")
    model = get_chat_model("extraction")
    assert model.openai_api_base == "http://localhost:1234/v1"


def test_embeddings_honor_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
    embeddings = get_embeddings()
    assert embeddings.openai_api_base == "https://openrouter.ai/api/v1"


def test_embeddings_fall_back_to_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "")
    embeddings = get_embeddings()
    assert embeddings.openai_api_base == "https://api.example.com/v1"


def test_embeddings_endpoint_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    """Z.AI-style split: chat on the coding endpoint, embeddings on the PaaS endpoint."""
    monkeypatch.setenv("OPENAI_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4")
    monkeypatch.setenv("OPENAI_EMBEDDING_BASE_URL", "https://open.bigmodel.cn/api/paas/v4")
    assert get_embeddings().openai_api_base == "https://open.bigmodel.cn/api/paas/v4"
    assert get_chat_model().openai_api_base == "https://open.bigmodel.cn/api/coding/paas/v4"


def test_audio_client_honors_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:4000/v1")
    client = get_audio_client()
    assert isinstance(client, OpenAI)
    assert str(client.base_url).rstrip("/") == "http://localhost:4000/v1"


def test_audio_client_default_endpoint() -> None:
    client = get_audio_client()
    assert "api.openai.com" in str(client.base_url)
