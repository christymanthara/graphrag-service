"""The single ingestion path: load → (transcribe) → chunk → embed → extract → write.

CLI, API and (phase 4) the worker all call these functions — there is no second
path into the graph. Re-ingesting the same source is a no-op thanks to stable ids.
"""

from pathlib import Path

from graphrag_service.config import get_settings
from graphrag_service.ingestion.chunking import ChunkingConfig, chunk_document, chunk_text
from graphrag_service.ingestion.embeddings import embed_texts
from graphrag_service.ingestion.extraction.transformer import extract_from_chunks
from graphrag_service.ingestion.loaders.base import load_path, make_document
from graphrag_service.ingestion.models import (
    Chunk,
    DocumentKind,
    IngestResult,
    RawDocument,
    TranscriptSegment,
)
from graphrag_service.ingestion.transcription import group_segments, transcribe
from graphrag_service.ingestion.writer import write_ingested
from graphrag_service.observability.logging import get_logger

logger = get_logger(__name__)


def ingest_text(source: str, text: str, config: ChunkingConfig | None = None) -> IngestResult:
    """Ingest raw text (API path)."""
    doc = make_document(source=source, text=text, kind=DocumentKind.TEXT)
    return _ingest(doc, config or ChunkingConfig(), segments=[])


def ingest_path(path: Path, config: ChunkingConfig | None = None) -> IngestResult:
    """Ingest a file (CLI path): txt/md/pdf/audio/video, dispatched by extension."""
    doc = load_path(Path(path))
    cfg = config or ChunkingConfig()
    if doc.kind is DocumentKind.VIDEO:
        return _ingest_media(doc, cfg)
    return _ingest(doc, cfg, segments=[])


def _ingest(
    doc: RawDocument, cfg: ChunkingConfig, segments: list[TranscriptSegment]
) -> IngestResult:
    """Shared tail: chunk → embed → extract → write (+ version handling, ADR-0015)."""
    from graphrag_service.ingestion.versioning import (  # noqa: PLC0415
        detect_version_conflicts,
        link_version,
        superseded_doc_id,
    )
    from graphrag_service.llm.factory import chat_credentials_available  # noqa: PLC0415

    supersedes = superseded_doc_id(doc)
    chunks = _chunk_video(doc, cfg, segments) if segments else chunk_document(doc, cfg)
    embeddings = embed_texts([c.text for c in chunks])
    entities: list = []
    relations: list = []
    mentions: dict[str, list[str]] = {}
    if get_settings().app.extract_entities and chat_credentials_available():
        entities, relations, mentions = extract_from_chunks(chunks)
    elif not chat_credentials_available():
        logger.warning("extraction_skipped_no_chat_credentials", doc_id=doc.id)
    write_ingested(doc, chunks, embeddings, entities, relations, mentions, segments=segments)
    if supersedes:
        link_version(supersedes, doc.id)
        conflict_ids = detect_version_conflicts(supersedes, doc.id)
        if conflict_ids:
            logger.warning("version_superseded_with_conflicts", old=supersedes, new=doc.id)
    logger.info(
        "ingest_complete",
        doc_id=doc.id,
        source=doc.source,
        kind=doc.kind.value,
        chunks=len(chunks),
        entities=len(entities),
        relations=len(relations),
        segments=len(segments),
        supersedes=supersedes,
    )
    return IngestResult(
        doc_id=doc.id,
        source=doc.source,
        kind=doc.kind.value,
        chunks=len(chunks),
        entities=len(entities),
        relations=len(relations),
        segments=len(segments),
    )


def _ingest_media(doc: RawDocument, cfg: ChunkingConfig) -> IngestResult:
    """Transcribe audio/video into grouped segments, then run the shared tail."""
    if not doc.audio_path:
        msg = f"media document has no audio to transcribe: {doc.source}"
        raise ValueError(msg)
    raw_segments = transcribe(Path(doc.audio_path))
    segments = group_segments(raw_segments)
    doc.text = "\n\n".join(s.text for s in segments)
    return _ingest(doc, cfg, segments=segments)


def _chunk_video(
    doc: RawDocument, cfg: ChunkingConfig, segments: list[TranscriptSegment]
) -> list[Chunk]:
    """Chunk each transcript segment, keeping timestamps and segment references."""
    chunks: list[Chunk] = []
    for segment in segments:
        for part in chunk_text(segment.text, cfg):
            chunks.append(
                Chunk(
                    id=f"{doc.id}:{len(chunks)}",
                    doc_id=doc.id,
                    idx=len(chunks),
                    text=part,
                    segment_idx=segment.idx,
                    start_s=segment.start_s,
                    end_s=segment.end_s,
                )
            )
    return chunks
