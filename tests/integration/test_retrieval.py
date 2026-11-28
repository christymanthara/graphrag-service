"""Integration test: retrieval legs over a real Neo4j with a keyword-aware embedder.

Model calls are stubbed: a hash-based embedder makes semantically related texts
produce similar vectors (so vector search is assertable), and extraction returns
one entity per chunk so the entity leg has MENTIONED_IN edges to expand.
"""

import hashlib

import pytest
from langchain_core.embeddings import Embeddings

neo4j_container = pytest.importorskip("testcontainers.neo4j")

DOC_BANANA = "# Bananas\n\nThe banana is a yellow fruit rich in potassium. " * 20
DOC_MOTO = "# Motorcycles\n\nThe motorcycle is a two-wheeled motor vehicle. " * 20


class KeywordHashEmbedder(Embeddings):
    """Deterministic embedder: similar word sets → similar vectors."""

    def __init__(self, size: int = 256) -> None:
        self.size = size

    def _vec(self, text: str) -> list[float]:
        vector = [0.0] * self.size
        for word in text.lower().split():
            index = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.size
            vector[index] += 1.0
        return vector

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


@pytest.mark.integration
def test_hybrid_retrieval_legs(monkeypatch: pytest.MonkeyPatch) -> None:
    from testcontainers.neo4j import Neo4jContainer

    from graphrag_service.config import get_settings
    from graphrag_service.graph.driver import close_sync_driver
    from graphrag_service.graph.migrate import run_migrations
    from graphrag_service.ingestion import pipeline
    from graphrag_service.ingestion.models import ExtractedEntity

    with Neo4jContainer("neo4j:2026.10.2") as neo4j:
        monkeypatch.setenv("NEO4J_URI", neo4j.get_connection_url())
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", neo4j.password)
        get_settings.cache_clear()
        run_migrations(get_settings())

        embedder = KeywordHashEmbedder(
            size=768
        )  # must match the chunk_embedding index dims (0005: EmbeddingGemma-2)
        monkeypatch.setattr(
            "graphrag_service.ingestion.embeddings.get_embeddings", lambda: embedder
        )
        monkeypatch.setattr("graphrag_service.retrieval.vector.get_embeddings", lambda: embedder)

        def fake_extract(chunks, ontology=None):
            entities = [
                ExtractedEntity(
                    id=f"ent:{c.doc_id[:8]}-{c.idx}",
                    name=f"Keyword{c.doc_id[:6]}{c.idx}",
                    type="Concept",
                )
                for c in chunks
            ]
            mentions = {c.id: [f"ent:{c.doc_id[:8]}-{c.idx}"] for c in chunks}
            return entities, [], mentions

        monkeypatch.setattr(pipeline, "extract_from_chunks", fake_extract)

        try:
            first = pipeline.ingest_text("bananas.md", DOC_BANANA)
            second = pipeline.ingest_text("motorcycles.md", DOC_MOTO)
            assert first.chunks and second.chunks

            from graphrag_service.retrieval.fulltext import fulltext_search
            from graphrag_service.retrieval.hybrid import hybrid_search
            from graphrag_service.retrieval.local import entity_search
            from graphrag_service.retrieval.vector import vector_search

            vector_hits = vector_search("yellow banana fruit potassium", k=2)
            assert vector_hits, "vector leg should return chunks"
            assert vector_hits[0].source == "bananas.md"

            keyword_hits = fulltext_search("motorcycle", k=2)
            assert keyword_hits and keyword_hits[0].source == "motorcycles.md"

            entity_hits = entity_search(f"Keyword{first.doc_id[:6]}0", k=10)
            assert entity_hits
            assert {hit.source for hit in entity_hits} == {"bananas.md"}

            fused = hybrid_search("banana fruit")
            assert fused, "hybrid should merge legs"
            assert fused[0].source == "bananas.md"
            assert any("fulltext" in r.origin or "vector" in r.origin for r in fused)
        finally:
            close_sync_driver()
