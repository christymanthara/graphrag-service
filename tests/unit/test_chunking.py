"""Unit tests for chunking (structure mode; semantic mode needs an embedder)."""

from graphrag_service.ingestion.chunking import ChunkingConfig, _sections, chunk_document
from graphrag_service.ingestion.loaders.base import make_document
from graphrag_service.ingestion.models import DocumentKind

MARKDOWN = (
    """# Intro

Alpha paragraph. """
    + ("Sentences follow. " * 60)
    + """

## Details

Beta paragraph. """
    + ("More detail here. " * 60)
)


def test_sections_split_on_markdown_headings() -> None:
    sections = _sections(MARKDOWN, DocumentKind.TEXT)
    assert len(sections) >= 2
    assert any("# Intro" in s for s in sections)
    assert any("## Details" in s for s in sections)


def test_sections_split_on_paragraphs_without_headings() -> None:
    text = "First paragraph.\n\nSecond paragraph."
    assert _sections(text, DocumentKind.PDF) == ["First paragraph.", "Second paragraph."]


def test_chunk_document_stable_ids_and_order() -> None:
    doc = make_document("doc.md", MARKDOWN, DocumentKind.TEXT)
    config = ChunkingConfig(target_chars=400, overlap_chars=50)
    first = chunk_document(doc, config)
    second = chunk_document(doc, config)
    assert [c.id for c in first] == [c.id for c in second]
    assert [c.idx for c in first] == list(range(len(first)))
    assert all(c.id.startswith(doc.id) for c in first)
    assert all(c.text for c in first)


def test_chunk_document_respects_target_size() -> None:
    doc = make_document("doc.md", "Word. " * 500, DocumentKind.TEXT)
    chunks = chunk_document(doc, ChunkingConfig(target_chars=200, overlap_chars=20))
    assert len(chunks) > 1
    assert all(len(c.text) <= 400 for c in chunks)  # size ceiling with separator slack
