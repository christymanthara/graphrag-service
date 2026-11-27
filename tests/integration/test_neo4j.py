"""Integration tests: real Neo4j via testcontainers (requires Docker)."""

import pytest

neo4j_container = pytest.importorskip("testcontainers.neo4j")


@pytest.mark.integration
def test_migrations_apply_idempotently() -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import Neo4jSettings, Settings
    from graphrag_service.graph.migrate import run_migrations

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        settings = Settings(
            neo4j=Neo4jSettings(
                uri=neo4j.get_connection_url(),
                username="neo4j",
                password=neo4j.password,
            )
        )
        first = run_migrations(settings)
        second = run_migrations(settings)
        assert first, "first run should apply migrations"
        assert second == [], "second run should be a no-op"
