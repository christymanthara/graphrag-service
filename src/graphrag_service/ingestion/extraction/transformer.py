"""Extraction adapter: LLMGraphTransformer → our domain models.

The only place that imports ``langchain_neo4j`` outside ``graph/`` (sanctioned
by ADR-0002/ADR-0005; ingestion is not covered by the neo4j import contract).
Entities are deduplicated by ``entity_id(name, type)``; relations are de-duplicated
and unknown kinds fall back to ``RELATED_TO``.
"""

from langchain_core.documents import Document
from langchain_neo4j.graph_transformers.llm import LLMGraphTransformer

from graphrag_service.ingestion.extraction.ontology import DEFAULT_ONTOLOGY, Ontology
from graphrag_service.ingestion.models import Chunk, ExtractedEntity, ExtractedRelation, entity_id
from graphrag_service.llm.factory import get_chat_model


def build_transformer(ontology: Ontology = DEFAULT_ONTOLOGY) -> LLMGraphTransformer:
    """Build the ontology-constrained transformer over the extraction-role model."""
    kwargs: dict[str, object] = {
        "llm": get_chat_model(),
        "allowed_nodes": list(ontology.node_labels),
        "allowed_relationships": list(ontology.relation_kinds),
        "strict_mode": True,
    }
    if ontology.additional_instructions:
        kwargs["additional_instructions"] = ontology.additional_instructions
    return LLMGraphTransformer(**kwargs)  # type: ignore[arg-type]


def extract_from_chunks(
    chunks: list[Chunk], ontology: Ontology = DEFAULT_ONTOLOGY
) -> tuple[list[ExtractedEntity], list[ExtractedRelation], dict[str, list[str]]]:
    """Extract entities/relations from chunks.

    Returns ``(entities, relations, mentions)`` where mentions maps chunk id →
    entity ids mentioned in that chunk (provenance edges).
    """
    if not chunks:
        return [], [], {}
    transformer = build_transformer(ontology)
    documents = [
        Document(page_content=chunk.text, metadata={"chunkId": chunk.id, "docId": chunk.doc_id})
        for chunk in chunks
    ]
    graph_documents = transformer.convert_to_graph_documents(documents)

    entities: dict[str, ExtractedEntity] = {}
    relations: list[ExtractedRelation] = []
    seen_relations: set[tuple[str, str, str]] = set()
    mentions: dict[str, list[str]] = {}

    def ensure_entity(name: str, type_: str) -> str:
        eid = entity_id(name, type_)
        if eid not in entities:
            entities[eid] = ExtractedEntity(id=eid, name=name, type=type_)
        return eid

    for graph_doc in graph_documents:
        chunk_id = (graph_doc.source.metadata or {}).get("chunkId") if graph_doc.source else None
        if chunk_id is None:
            continue
        chunk_entity_ids: list[str] = []
        for node in graph_doc.nodes or []:
            eid = ensure_entity(str(node.id), node.type)
            chunk_entity_ids.append(eid)
        mentions[chunk_id] = chunk_entity_ids
        for rel in graph_doc.relationships or []:
            kind = rel.type if rel.type in ontology.relation_kinds else "RELATED_TO"
            source_id = ensure_entity(str(rel.source.id), rel.source.type)
            target_id = ensure_entity(str(rel.target.id), rel.target.type)
            key = (source_id, target_id, kind)
            if key not in seen_relations:
                seen_relations.add(key)
                relations.append(
                    ExtractedRelation(source_id=source_id, target_id=target_id, kind=kind)
                )
    return list(entities.values()), relations, mentions
