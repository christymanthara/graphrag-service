"""Unit tests for ingestion identity helpers."""

from graphrag_service.ingestion.loaders.base import make_document
from graphrag_service.ingestion.models import DocumentKind, entity_id


def test_make_document_id_is_content_derived() -> None:
    a = make_document("notes.md", "hello world", DocumentKind.TEXT)
    b = make_document("notes.md", "hello world", DocumentKind.TEXT)
    c = make_document("notes.md", "hello world!", DocumentKind.TEXT)
    assert a.id == b.id
    assert a.id != c.id
    assert a.content_hash != c.content_hash
    assert len(a.id) == 16


def test_entity_id_normalizes_case_and_whitespace() -> None:
    assert entity_id("OpenAI  Inc", "Organization") == entity_id("openai inc", "Organization")
    assert entity_id("OpenAI", "Organization") != entity_id("OpenAI", "Technology")
