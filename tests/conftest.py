"""Shared test fixtures."""

import pytest

from graphrag_service.config import get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests hermetic: clear env-driven settings and the lru_cache."""
    for var in (
        "GRAPHRAG_ENV",
        "NEO4J_URI",
        "NEO4J_USERNAME",
        "NEO4J_PASSWORD",
        "NEO4J_DATABASE",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    yield  # type: ignore[misc]
    get_settings.cache_clear()
