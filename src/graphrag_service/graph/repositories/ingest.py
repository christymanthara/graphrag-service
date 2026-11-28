"""Idempotent Cypher writes for the ingestion pipeline (ADR-0009).

Every statement MERGEs on stable ids, so re-ingesting a document is a no-op.
Entity relationship *types* are stored as the ``kind`` property on a generic
``:RELATED`` edge (see ontology.py for the rationale).
"""

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver
from graphrag_service.ingestion.models import (
    Chunk,
    ExtractedEntity,
    ExtractedRelation,
    RawDocument,
    TranscriptSegment,
)

_WRITE_DOCUMENT = """
MERGE (d:Document {id: $id})
SET d.source = $source,
    d.kind = $kind,
    d.contentHash = $contentHash,
    d.ingestedAt = coalesce(d.ingestedAt, timestamp()),
    d.mediaPath = $mediaPath,
    d.durationS = $durationS,
    d.text = $text
"""

_WRITE_SEGMENTS = """
UNWIND $rows AS row
MATCH (d:Document {id: row.docId})
MERGE (g:VideoSegment {id: row.id})
SET g.idx = row.idx, g.startS = row.startS, g.endS = row.endS, g.text = row.text
MERGE (g)-[:SEGMENT_OF]->(d)
"""

_WRITE_CHUNKS = """
UNWIND $rows AS row
MATCH (d:Document {id: row.docId})
MERGE (c:Chunk {id: row.id})
SET c.idx = row.idx, c.text = row.text, c.docId = row.docId,
    c.embedding = row.embedding,
    c.startS = row.startS, c.endS = row.endS
MERGE (c)-[:CHUNK_OF]->(d)
FOREACH (_ IN CASE WHEN row.segmentId IS NOT NULL THEN [1] ELSE [] END |
  MERGE (g:VideoSegment {id: row.segmentId}) MERGE (c)-[:SEGMENT]->(g)
)
"""

_LINK_NEXT = """
UNWIND $pairs AS pair
MATCH (a:Chunk {id: pair.from}), (b:Chunk {id: pair.to})
MERGE (a)-[:NEXT]->(b)
"""

_WRITE_ENTITIES = """
UNWIND $rows AS row
MERGE (e:Entity {id: row.id})
SET e.name = row.name, e.type = row.type
"""

_WRITE_RELATIONS = """
UNWIND $rows AS row
MATCH (a:Entity {id: row.sourceId})
MATCH (b:Entity {id: row.targetId})
MERGE (a)-[r:RELATED {kind: row.kind}]->(b)
"""

_WRITE_MENTIONS = """
UNWIND $rows AS row
MATCH (c:Chunk {id: row.chunkId})
MATCH (e:Entity {id: row.entityId})
MERGE (e)-[:MENTIONED_IN]->(c)
"""

_CHUNK_TEXTS = """
MATCH (c:Chunk) WHERE c.text IS NOT NULL
RETURN c.id AS chunkId, c.text AS text ORDER BY c.id
"""

_SET_CHUNK_EMBEDDING = """
UNWIND $rows AS row
MATCH (c:Chunk {id: row.chunkId})
SET c.embedding = row.embedding
"""


def _db() -> str:
    return get_settings().neo4j.database


def _run(query: str, **params: object) -> None:
    get_sync_driver().execute_query(query, parameters_=dict(params), database_=_db())


def write_document(doc: RawDocument) -> None:
    _run(
        _WRITE_DOCUMENT,
        id=doc.id,
        source=doc.source,
        kind=doc.kind.value,
        contentHash=doc.content_hash,
        mediaPath=doc.media_path,
        durationS=doc.duration_s,
        text=doc.text,
    )


def write_segments(doc_id: str, segments: list[TranscriptSegment]) -> None:
    rows = [
        {
            "id": f"{doc_id}:{s.idx}",
            "docId": doc_id,
            "idx": s.idx,
            "startS": s.start_s,
            "endS": s.end_s,
            "text": s.text,
        }
        for s in segments
    ]
    if rows:
        _run(_WRITE_SEGMENTS, rows=rows)


def write_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> None:
    rows = [
        {
            "id": c.id,
            "docId": c.doc_id,
            "idx": c.idx,
            "text": c.text,
            "embedding": embedding,
            "segmentId": f"{c.doc_id}:{c.segment_idx}" if c.segment_idx is not None else None,
            "startS": c.start_s,
            "endS": c.end_s,
        }
        for c, embedding in zip(chunks, embeddings, strict=True)
    ]
    if not rows:
        return
    _run(_WRITE_CHUNKS, rows=rows)
    ordered = sorted(chunks, key=lambda c: c.idx)
    pairs = [{"from": a.id, "to": b.id} for a, b in zip(ordered, ordered[1:], strict=False)]
    if pairs:
        _run(_LINK_NEXT, pairs=pairs)


def write_entities(entities: list[ExtractedEntity]) -> None:
    if entities:
        _run(
            _WRITE_ENTITIES,
            rows=[{"id": e.id, "name": e.name, "type": e.type} for e in entities],
        )


def write_relations(relations: list[ExtractedRelation]) -> None:
    if relations:
        _run(
            _WRITE_RELATIONS,
            rows=[
                {"sourceId": r.source_id, "targetId": r.target_id, "kind": r.kind}
                for r in relations
            ],
        )


def write_mentions(mentions: dict[str, list[str]]) -> None:
    rows = [
        {"chunkId": chunk_id, "entityId": entity_id}
        for chunk_id, entity_ids in mentions.items()
        for entity_id in entity_ids
    ]
    if rows:
        _run(_WRITE_MENTIONS, rows=rows)


def chunk_texts() -> list[tuple[str, str]]:
    """All chunk ids with their text, ordered (for re-embedding after a model switch)."""
    records, _, _ = get_sync_driver().execute_query(_CHUNK_TEXTS, database_=_db())
    return [(str(r["chunkId"]), str(r["text"])) for r in records]


def set_chunk_embeddings(pairs: list[tuple[str, list[float]]]) -> None:
    rows = [{"chunkId": chunk_id, "embedding": embedding} for chunk_id, embedding in pairs]
    if rows:
        _run(_SET_CHUNK_EMBEDDING, rows=rows)
