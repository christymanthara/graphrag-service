"""Plain-text and markdown loader."""

from pathlib import Path

from graphrag_service.ingestion.loaders.base import make_document
from graphrag_service.ingestion.models import DocumentKind, RawDocument


def load_text(path: Path) -> RawDocument:
    """Load a .txt/.md file; structure (headings) is preserved for chunking."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return make_document(source=path.name, text=text, kind=DocumentKind.TEXT)
