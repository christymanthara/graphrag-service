"""PDF loader (pypdf; ships as a neo4j-graphrag dependency)."""

from pathlib import Path

from pypdf import PdfReader

from graphrag_service.ingestion.loaders.base import make_document
from graphrag_service.ingestion.models import DocumentKind, RawDocument


def load_pdf(path: Path) -> RawDocument:
    """Load a PDF, joining per-page text with blank lines between pages."""
    reader = PdfReader(str(path))
    pages = (page.extract_text() or "" for page in reader.pages)
    text = "\n\n".join(p for p in pages if p.strip())
    return make_document(source=path.name, text=text, kind=DocumentKind.PDF)
