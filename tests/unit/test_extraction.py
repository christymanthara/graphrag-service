"""Unit tests for the extraction adapter mapping (transformer is stubbed)."""

import pytest
from langchain_core.documents import Document
from langchain_neo4j.graphs.graph_document import GraphDocument, Node, Relationship

from graphrag_service.ingestion.extraction import transformer as tx
from graphrag_service.ingestion.models import Chunk, entity_id


class StubTransformer:
    def __init__(self, graph_docs: list[GraphDocument]) -> None:
        self._graph_docs = graph_docs

    def convert_to_graph_documents(self, documents: list[Document]) -> list[GraphDocument]:
        return list(self._graph_docs)


def _chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(id=chunk_id, doc_id="d:1", idx=0, text=text)


@pytest.fixture
def stub_transformer(monkeypatch: pytest.MonkeyPatch) -> None:
    graph_docs = [
        GraphDocument(
            nodes=[Node(id="Alice", type="Person"), Node(id="Acme", type="Organization")],
            relationships=[
                Relationship(
                    source=Node(id="Alice", type="Person"),
                    target=Node(id="Acme", type="Organization"),
                    type="WORKS_FOR",
                ),
                Relationship(
                    source=Node(id="Alice", type="Person"),
                    target=Node(id="Bob", type="Person"),
                    type="NOT_IN_ONTOLOGY",
                ),
            ],
            source=Document(page_content="...", metadata={"chunkId": "c:1"}),
        ),
        GraphDocument(
            nodes=[Node(id="alice", type="Person")],  # dedup: same entity, diff surface form
            relationships=[],
            source=Document(page_content="...", metadata={"chunkId": "c:2"}),
        ),
    ]
    monkeypatch.setattr(tx, "build_transformer", lambda ontology=None: StubTransformer(graph_docs))


def test_extract_maps_dedups_and_falls_back(stub_transformer: None) -> None:
    entities, relations, mentions = tx.extract_from_chunks(
        [_chunk("c:1", "Alice works at Acme."), _chunk("c:2", "alice again.")]
    )
    by_id = {e.id: e for e in entities}
    assert entity_id("Alice", "Person") in by_id
    assert entity_id("Acme", "Organization") in by_id
    assert by_id[entity_id("Alice", "Person")].name == "Alice"  # first surface form wins
    assert len([e for e in entities if e.name in {"Alice", "alice"}]) == 1

    kinds = {(r.source_id, r.target_id, r.kind) for r in relations}
    assert (entity_id("Alice", "Person"), entity_id("Acme", "Organization"), "WORKS_FOR") in kinds
    assert all(kind == "RELATED_TO" for _, _, kind in kinds if kind != "WORKS_FOR")
    assert any(k == "RELATED_TO" for _, _, k in kinds)  # unknown kind fell back

    assert mentions["c:1"] == [
        entity_id("Alice", "Person"),
        entity_id("Acme", "Organization"),
    ]
    assert mentions["c:2"] == [entity_id("Alice", "Person")]
