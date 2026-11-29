"""Integration test: document versioning, conflicts, and merge governance (ADR-0015).

Re-ingesting the same source with changed content must supersede the old
version, exclude old chunks from retrieval, record conflicts, and route entity
merges through a human-review proposal.
"""

import pytest
from langchain_core.embeddings import Embeddings

neo4j_container = pytest.importorskip("testcontainers.neo4j")

V1 = "# GraphRAG\n\nGraphRAG is a Concept for graph-aware retrieval. " * 10
V2 = "# GraphRAG\n\nGraphRAG is a Technology combining graphs and retrieval. " * 10


class FixedEmbedder(Embeddings):
    def __init__(self, size: int = 768) -> None:
        self.size = size

    def embed_query(self, text: str) -> list[float]:
        return [0.1] * self.size

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * self.size for _ in texts]


@pytest.mark.integration
def test_versioning_and_merge_governance(monkeypatch: pytest.MonkeyPatch) -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import get_settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations
    from graphrag_service.graph.repositories import versioning as vrepo
    from graphrag_service.ingestion import pipeline
    from graphrag_service.ingestion.models import ExtractedEntity
    from graphrag_service.ingestion.resolution import (
        approve_proposal,
        list_pending_proposals,
        propose_merges,
    )

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        monkeypatch.setenv("NEO4J_URI", neo4j.get_connection_url())
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", neo4j.password)
        get_settings.cache_clear()
        run_migrations(get_settings())

        embedder = FixedEmbedder()
        monkeypatch.setattr(
            "graphrag_service.ingestion.embeddings.get_embeddings", lambda: embedder
        )
        monkeypatch.setattr("graphrag_service.retrieval.vector.get_embeddings", lambda: embedder)

        def fake_extract(chunks, ontology=None):
            # v1 declares GraphRAG as Concept; v2 (same name) as Technology —
            # a deliberate type conflict between versions.
            entity_type = "Technology" if "Technology" in chunks[0].text else "Concept"
            entities = [ExtractedEntity(id=f"ent:{entity_type}", name="GraphRAG", type=entity_type)]
            mentions = {c.id: [f"ent:{entity_type}"] for c in chunks}
            return entities, [], mentions

        monkeypatch.setattr(pipeline, "extract_from_chunks", fake_extract)

        try:
            first = pipeline.ingest_text("versioned-doc.md", V1)
            second = pipeline.ingest_text("versioned-doc.md", V2)

            # --- supersession chain ---
            assert second.doc_id != first.doc_id
            rows, _, _ = neo4j.get_driver().execute_query(
                "MATCH (old:Document {id: $old})-[:SUPERSEDED_BY]->(new:Document {id: $new}) "
                "RETURN count(*) AS n",
                old=first.doc_id,
                new=second.doc_id,
            )
            assert rows[0]["n"] == 1

            # --- retrieval excludes superseded chunks ---
            from graphrag_service.retrieval.fulltext import fulltext_search

            hits = fulltext_search("graph-aware retrieval", k=5)
            assert hits, "current version should be retrievable"
            assert all(h.doc_id != first.doc_id for h in hits)
            assert any(h.doc_id == second.doc_id for h in hits)

            # --- conflicts recorded between versions ---
            conflicts = vrepo.list_open_conflicts()
            types = {c["type"] for c in conflicts}
            assert "entity_type_changed" in types

            # --- merge governance: propose → approve ---
            # (the two GraphRAG entities differ in type, so grouping — which is
            # type-partitioned by design — won't propose them; seed same-type
            # near-duplicates instead)
            def fake_dup_extract(chunks, ontology=None):
                entities = [
                    ExtractedEntity(id=f"ent:{name}", name=name, type="Organization")
                    for name in ("OpenAI Global", "OpenAI Globals")
                ]
                mentions = {chunks[0].id: [e.id for e in entities]}
                return entities, [], mentions

            monkeypatch.setattr(pipeline, "extract_from_chunks", fake_dup_extract)
            third = pipeline.ingest_text(
                "companies.md", "OpenAI Global and OpenAI Globals are the same company. " * 10
            )
            propose_merges(threshold=0.95)
            pending = list_pending_proposals()
            assert pending, "expected at least one pending proposal"
            proposal = pending[0]
            result = approve_proposal(str(proposal["id"]))
            assert result is not None and result["merged"] >= 1
            assert all(p["status"] == "approved" for p in list_pending_proposals())
            remaining, _, _ = neo4j.get_driver().execute_query(
                "MATCH (e:Entity {type: 'Organization', name: 'OpenAI Global'}) "
                "-[:MENTIONED_IN]->(c) "
                "WHERE c.docId = $docId RETURN count(DISTINCT c) AS n",
                docId=third.doc_id,
            )
            assert remaining[0]["n"] == 1  # both mentions re-pointed to the canonical
        finally:
            close_sync_driver()
