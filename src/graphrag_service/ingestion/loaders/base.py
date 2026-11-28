"""Loader base: shared identity helpers and extension dispatch."""

import hashlib
from pathlib import Path

from graphrag_service.ingestion.models import DocumentKind, RawDocument


def make_document(source: str, text: str, kind: DocumentKind) -> RawDocument:
    """Build a RawDocument with content-derived hash and id (text sources)."""
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    doc_id = hashlib.sha256(f"{kind.value}:{source}:{content_hash}".encode()).hexdigest()[:16]
    return RawDocument(source=source, text=text, kind=kind, id=doc_id, content_hash=content_hash)


def make_media_document(
    source: str, media_path: Path, kind: DocumentKind
) -> tuple[RawDocument, bytes]:
    """Build a RawDocument for binary media: identity comes from the file bytes.

    Returns the document (with a persisted copy path) and the original bytes,
    so the caller can copy the file into the media directory.
    """
    data = media_path.read_bytes()
    content_hash = hashlib.sha256(data).hexdigest()
    doc_id = hashlib.sha256(f"{kind.value}:{media_path.name}:{content_hash}".encode()).hexdigest()[
        :16
    ]
    doc = RawDocument(
        source=source,
        text="",
        kind=kind,
        id=doc_id,
        content_hash=content_hash,
        media_path=str(media_path),
    )
    return doc, data


def load_path(path: Path) -> RawDocument:
    """Dispatch a file path to the right loader by extension."""
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".markdown"}:
        from graphrag_service.ingestion.loaders.text import load_text

        return load_text(path)
    if suffix == ".pdf":
        from graphrag_service.ingestion.loaders.pdf import load_pdf

        return load_pdf(path)
    if suffix in {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".mp4", ".mov", ".mkv", ".webm", ".avi"}:
        from graphrag_service.ingestion.loaders.video import load_media

        return load_media(path)
    msg = f"unsupported file type: {suffix} ({path.name})"
    raise ValueError(msg)
