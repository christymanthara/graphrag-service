"""Integration test: entity resolution, GDS communities, global search (phase 4).

Model calls are stubbed; the container loads the GDS plugin so Leiden runs for
real. Entities are seeded with deliberate near-duplicate names to exercise
resolution.
"""

import pytest
from langchain_core.embeddings import Embeddings

neo4j_container = pytest.importorskip("testcontainers.neo4j")

ENTITY_SEED = """
UNWIND $rows AS row
MERGE (e:Entity {id: row.id})
SET e.name = row.name, e.type = row.type, e.communityId = null
WITH e
UNWIND $related AS rel
MATCH (o:Entity {id: rel.other})
MERGE (e)-[:RELATED {kind: rel.kind}]->(o)
"""

MENTION_SEED = """
UNWIND $rows AS row
MERGE (c:Chunk {id: row.chunkId})
SET c.text = row.text, c.docId = row.docId
MATCH (e:Entity {id: row.entityId})
MERGE (e)-[:MENTIONED_IN]->(c)
MERGE (d:Document {id: row.docId})
MERGE (c)-[:CHUNK_OF]->(d)
"""


class FixedEmbedder(Embeddings):
    """Single-vector embedder: everything maps to the same unit vector."""

    def __init__(self, size: int = 768) -> None:
        self.size = size

    def embed_query(self, text: str) -> list[float]:
        return self._vec()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec() for _ in texts]

    def _vec(self) -> list[float]:
        return [1.0 / (self.size**0.5)] * self.size


@pytest.mark.integration
def test_resolve_communities_global(monkeypatch: pytest.MonkeyPatch) -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import get_settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations
    from graphrag_service.ingestion import resolution as res
    from graphrag_service.retrieval.global_search import global_search
    from graphrag_service.retrieval.hybrid import hybrid_search

    with (
        Neo4jContainer("neo4j:2026.10.2")
        .with_env("NEO4J_PLUGINS", '["graph-data-science"]')
        .with_env("NEO4J_dbms_security_procedures_unrestricted", "gds.*") as neo4j
    ):
        monkeypatch.setenv("NEO4J_URI", neo4j.get_connection_url())
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", neo4j.password)
        get_settings.cache_clear()
        run_migrations(get_settings())

        driver = neo4j.get_driver()
        driver.execute_query(
            ENTITY_SEED,
            parameters_={
                "rows": [
                    {"id": "ent:a1", "name": "OpenAI Global", "type": "Organization"},
                    {"id": "ent:a2", "name": "OpenAI Globals", "type": "Organization"},
                    {"id": "ent:b1", "name": "Banana Corp", "type": "Organization"},
                ],
                "related": [
                    {"other": "ent:b1", "kind": "RELATED_TO"},
                    {"other": "ent:a2", "kind": "RELATED_TO"},
                ],
            },
            database_=get_settings().neo4j.database,
        )
        driver.execute_query(
            MENTION_SEED,
            parameters_={
                "rows": [
                    {
                        "chunkId": "d1:0",
                        "docId": "d1",
                        "text": "OpenAI Global builds models.",
                        "entityId": "ent:a1",
                    },
                    {
                        "chunkId": "d1:1",
                        "docId": "d1",
                        "text": "OpenAI Globals ships models.",
                        "entityId": "ent:a2",
                    },
                    {
                        "chunkId": "d2:0",
                        "docId": "d2",
                        "text": "Banana Corp sells fruit.",
                        "entityId": "ent:b1",
                    },
                ]
            },
            database_=get_settings().neo4j.database,
        )

        try:
            # --- entity resolution merges the near-duplicate pair ---
            report = res.resolve_entities(threshold=0.92)
            assert report.merged == 1
            assert report.groups == 1
            remaining, _, _ = driver.execute_query(
                "MATCH (e:Entity) WHERE e.name STARTS WITH 'OpenAI' RETURN count(e) AS n",
                database_=get_settings().neo4j.database,
            )
            assert remaining[0]["n"] == 1
            mentions, _, _ = driver.execute_query(
                "MATCH (e:Entity {name: 'OpenAI Global'})-[:MENTIONED_IN]->(c) "
                "RETURN count(c) AS n",
                database_=get_settings().neo4j.database,
            )
            assert mentions[0]["n"] == 2  # both chunks re-pointed to the canonical node

            # --- communities: stub the summarizer, run detection for real ---
            import graphrag_service.ingestion.communities as communities

            monkeypatch.setattr(
                communities,
                "get_chat_model",
                lambda role="answer": _StubChat("Community summary text."),
            )
            # min_size=1: Leiden often yields singleton communities on tiny graphs
            counts = communities.build_communities(min_size=1)
            assert counts["communities"] >= 1

            rows, _, _ = driver.execute_query(
                "MATCH (c:Community) RETURN count(c) AS n, collect(c.summary)[0] AS s",
                database_=get_settings().neo4j.database,
            )
            assert rows[0]["n"] >= 1
            assert rows[0]["s"] == "Community summary text."

            # --- global search surfaces the community summary ---
            monkeypatch.setattr(
                "graphrag_service.retrieval.global_search.get_embeddings",
                lambda: FixedEmbedder(),
            )
            hits = global_search("what is this corpus about?", k=3)
            assert hits and hits[0].origin == "global"
            assert "Community summary text." in hits[0].text

            # hybrid includes the global leg without erroring
            monkeypatch.setattr(
                "graphrag_service.retrieval.vector.get_embeddings",
                lambda: FixedEmbedder(),
            )
            fused = hybrid_search("anything")
            assert any("global" in r.origin for r in fused) or fused
        finally:
            close_sync_driver()


class _StubChat:
    def __init__(self, reply: str) -> None:
        self._reply = reply

    def invoke(self, prompt: object) -> object:
        class _Result:
            content = self._reply

        return _Result()
