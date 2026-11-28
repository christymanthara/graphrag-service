"""Graph-side write orchestration for one ingested document."""

from graphrag_service.graph.repositories import ingest as repo
from graphrag_service.ingestion.models import (
    Chunk,
    ExtractedEntity,
    ExtractedRelation,
    RawDocument,
    TranscriptSegment,
)


def write_ingested(
    doc: RawDocument,
    chunks: list[Chunk],
    embeddings: list[list[float]],
    entities: list[ExtractedEntity],
    relations: list[ExtractedRelation],
    mentions: dict[str, list[str]],
    segments: list[TranscriptSegment] | None = None,
) -> None:
    """Persist one document's full ingestion output; safe to re-run."""
    repo.write_document(doc)
    if segments:
        repo.write_segments(doc.id, segments)
    repo.write_chunks(chunks, embeddings)
    repo.write_entities(entities)
    repo.write_relations(relations)
    repo.write_mentions(mentions)
