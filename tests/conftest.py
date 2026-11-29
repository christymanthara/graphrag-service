"""Shared test fixtures."""

import os

# Container startup budget (testcontainers reads these at import time — must be
# set before any test module imports testcontainers). The GDS plugin download
# makes Neo4j containers slower than the 120s default.
os.environ.setdefault("TC_MAX_TRIES", "300")
os.environ.setdefault("TC_POOLING_INTERVAL", "2")

import pytest

from graphrag_service.config import get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests hermetic: neutralize settings from env AND the local .env file.

    pydantic-settings reads the ``.env`` file whenever a variable is absent from the
    environment, so anything a test depends on must be explicitly *set* here (deleting
    is not enough — the file's values would leak in). Values below are the documented
    defaults; the machine's real .env (provider keys, base URLs, model names) must not
    influence test outcomes.
    """
    for var in (
        "GRAPHRAG_ENV",
        "NEO4J_URI",
        "NEO4J_USERNAME",
        "NEO4J_PASSWORD",
        "NEO4J_DATABASE",
        "OPENAI_TRANSCRIBE_MODEL",
        "GRAPHRAG_EMBEDDING_BACKEND",
        "GRAPHRAG_LOCAL_EMBEDDING_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)
    for var, value in {
        "LANGFUSE_PUBLIC_KEY": "",
        "LANGFUSE_SECRET_KEY": "",
        # a dummy chat key: the extraction gate checks credentials, and the
        # extraction-stubbing tests must reach their stubs
        "OPENAI_API_KEY": "test-key",
        "OPENAI_BASE_URL": "",
        "OPENAI_EMBEDDING_BASE_URL": "",
        "OPENAI_MODEL": "gpt-4o-mini",
        "OPENAI_EMBEDDING_MODEL": "text-embedding-3-small",
        "GRAPHRAG_MEDIA_DIR": "data/media",
        "GRAPHRAG_EMBEDDING_BACKEND": "openai",
        "GRAPHRAG_LOCAL_EMBEDDING_MODEL": "google/embeddinggemma-2",
    }.items():
        monkeypatch.setenv(var, value)
    get_settings.cache_clear()
    yield  # type: ignore[misc]
    get_settings.cache_clear()
