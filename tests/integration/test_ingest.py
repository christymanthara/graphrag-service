"""Integration test: the ingestion pipeline end to end into a real Neo4j.

Model calls are stubbed (no API keys needed): embeddings are deterministic
fakes, extraction is bypassed — storage, ids, chain links and idempotency are
what's under test here.
"""

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

neo4j_container = pytest.importorskip("testcontainers.neo4j")

TEXT = "GraphRAG combines knowledge graphs with retrieval. " * 80


@pytest.mark.integration
def test_ingest_pipeline_and_idempotency(monkeypatch: pytest.MonkeyPatch) -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import get_settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations
    from graphrag_service.ingestion import pipeline

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        monkeypatch.setenv("NEO4J_URI", neo4j.get_connection_url())
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", neo4j.password)
        get_settings.cache_clear()
        run_migrations(get_settings())

        fake = DeterministicFakeEmbedding(size=1536)
        monkeypatch.setattr("graphrag_service.ingestion.embeddings.get_embeddings", lambda: fake)
        monkeypatch.setattr(
            pipeline, "extract_from_chunks", lambda chunks, ontology=None: ([], [], {})
        )

        try:
            first = pipeline.ingest_text("unit-doc.md", TEXT)
            assert first.chunks > 0
            assert first.entities == 0  # extraction stubbed off

            records, _, _ = neo4j.get_driver().execute_query(
                "MATCH (d:Document)-[:CHUNK_OF]-(c:Chunk) "
                "WHERE d.id = $id RETURN count(c) AS n, "
                "       count(c.embedding) AS with_embedding",
                id=first.doc_id,
            )
            assert records[0]["n"] == first.chunks
            assert records[0]["with_embedding"] == first.chunks

            nexts, _, _ = neo4j.get_driver().execute_query(
                "MATCH (:Document {id: $id})-[:CHUNK_OF]-(a:Chunk)-[:NEXT]->(b:Chunk) "
                "RETURN count(*) AS n",
                id=first.doc_id,
            )
            assert nexts[0]["n"] == first.chunks - 1

            # vector index from 0003 exists
            indexes, _, _ = neo4j.get_driver().execute_query(
                "SHOW VECTOR INDEXES YIELD name RETURN collect(name) AS names"
            )
            assert "chunk_embedding" in indexes[0]["names"]

            # re-ingesting the same content is a no-op
            second = pipeline.ingest_text("unit-doc.md", TEXT)
            assert second.doc_id == first.doc_id
            total, _, _ = neo4j.get_driver().execute_query(
                "MATCH (c:Chunk {docId: $id}) RETURN count(c) AS n", id=first.doc_id
            )
            assert total[0]["n"] == first.chunks
        finally:
            close_sync_driver()
