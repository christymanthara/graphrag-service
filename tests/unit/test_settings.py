"""Unit tests for settings loading."""

import pytest

from graphrag_service.config import Settings, get_settings


def test_defaults() -> None:
    s = Settings()
    assert s.app.env == "local"
    assert s.neo4j.uri == "bolt://localhost:7687"
    assert s.neo4j.database == "neo4j"
    assert s.langfuse.base_url == "https://cloud.langfuse.com"
    assert s.openai.model == "gpt-4o-mini"


def test_env_prefixes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GRAPHRAG_ENV", "prod")
    monkeypatch.setenv("NEO4J_URI", "bolt+s://db.example.com:7687")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o")
    s = get_settings()
    assert s.app.env == "prod"
    assert s.neo4j.uri == "bolt+s://db.example.com:7687"
    assert s.langfuse.public_key == "pk-lf-test"
    assert s.openai.model == "gpt-4o"


def test_tracing_inactive_without_keys() -> None:
    from graphrag_service.observability.tracing import tracing_active

    assert tracing_active() is False
