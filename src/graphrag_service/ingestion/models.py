"""Ingestion domain models.

Stable, content-derived ids make every stage idempotent: re-ingesting the same
file produces the same document id, chunk ids and entity ids, so pipeline
retries and re-runs MERGE instead of duplicating.
"""

import hashlib
from dataclasses import dataclass
from enum import StrEnum


def sha16(text: str) -> str:
    """First 16 hex chars of the sha256 of a string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def entity_id(name: str, type_: str) -> str:
    """Dedup key for an extracted entity: type + case/whitespace-normalized name."""
    normalized = " ".join(name.lower().split())
    return f"ent:{sha16(f'{type_}:{normalized}')}"


class DocumentKind(StrEnum):
    TEXT = "text"
    PDF = "pdf"
    VIDEO = "video"  # also audio files: transcribed through the same path


@dataclass
class RawDocument:
    """A loaded source with its derived identity."""

    source: str
    text: str
    kind: DocumentKind
    id: str = ""
    content_hash: str = ""
    media_path: str | None = None  # persisted binary (data/media), never in Neo4j
    audio_path: str | None = None  # extracted audio for transcription (may be temp)
    duration_s: float | None = None


@dataclass
class TranscriptSegment:
    """One timestamped slice of an audio/video transcript."""

    idx: int
    start_s: float
    end_s: float
    text: str


@dataclass
class Chunk:
    """A retrievable text unit; video chunks keep their segment reference."""

    id: str
    doc_id: str
    idx: int
    text: str
    segment_idx: int | None = None
    start_s: float | None = None
    end_s: float | None = None


@dataclass
class ExtractedEntity:
    id: str
    name: str
    type: str


@dataclass
class ExtractedRelation:
    source_id: str
    target_id: str
    kind: str


@dataclass
class IngestResult:
    """Summary of one pipeline run."""

    doc_id: str
    source: str
    kind: str
    chunks: int
    entities: int
    relations: int
    segments: int = 0
