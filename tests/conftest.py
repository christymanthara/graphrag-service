"""Shared test fixtures."""

import pytest

from graphrag_service.config import get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests hermetic: neutralize settings from env AND the local .env file.

    Key-like settings are set to empty rather than deleted, because pydantic-settings
    still reads them from the ``.env`` file when they are absent from the environment
    (placeholder keys in .env would otherwise make tracing look configured).
    """
    for var in (
        "GRAPHRAG_ENV",
        "NEO4J_URI",
        "NEO4J_USERNAME",
        "NEO4J_PASSWORD",
        "NEO4J_DATABASE",
        "OPENAI_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)
    for var in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "OPENAI_API_KEY"):
        monkeypatch.setenv(var, "")
    get_settings.cache_clear()
    yield  # type: ignore[misc]
    get_settings.cache_clear()
