"""Integration tests: real Neo4j via testcontainers (requires Docker)."""

import pytest

neo4j_container = pytest.importorskip("testcontainers.neo4j")


@pytest.mark.integration
def test_migrations_apply_idempotently() -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import Neo4jSettings, Settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        settings = Settings(
            neo4j=Neo4jSettings(
                uri=neo4j.get_connection_url(),
                username="neo4j",
                password=neo4j.password,
            )
        )
        try:
            first = run_migrations(settings)
            second = run_migrations(settings)
            assert first, "first run should apply migrations"
            assert second == [], "second run should be a no-op"
        finally:
            close_sync_driver()


@pytest.mark.integration
def test_chat_history_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    from langchain_core.messages import AIMessage, HumanMessage
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import get_settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations
    from graphrag_service.graph.repositories import chat_history

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        monkeypatch.setenv("NEO4J_URI", neo4j.get_connection_url())
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", neo4j.password)
        get_settings.cache_clear()

        run_migrations(get_settings())

        try:
            chat_history.append_message("sess-1", "human", "What is GraphRAG?")
            chat_history.append_message(
                "sess-1", "ai", "Graph-aware retrieval-augmented generation."
            )
            chat_history.append_message("sess-1", "human", "Give an example.")
            chat_history.append_message("sess-1", "ai", "Querying a company knowledge graph.")

            recent = chat_history.load_recent_messages("sess-1", 2)
            assert [type(m) for m in recent] == [HumanMessage, AIMessage]
            assert recent[0].content == "Give an example."

            empty = chat_history.load_recent_messages("unknown-session", 5)
            assert empty == []
        finally:
            close_sync_driver()
