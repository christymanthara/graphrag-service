"""Chunking: hierarchical structure-aware splits, optional semantic refinement.

Default mode splits on markdown headings / paragraph boundaries, then enforces
size limits with ``RecursiveCharacterTextSplitter``. ``semantic=True`` additionally
embeds sentences and cuts sections where the embedding distance between adjacent
sentences spikes (percentile-based breakpoints, ADR-0009).
"""

import re
from dataclasses import dataclass

import numpy as np
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from graphrag_service.ingestion.models import Chunk, DocumentKind, RawDocument
from graphrag_service.llm.factory import get_embeddings

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'A-Z0-9])|\n\n")
_HEADING_RE = re.compile(r"^#{1,6} ", re.MULTILINE)


@dataclass(frozen=True)
class ChunkingConfig:
    target_chars: int = 1200
    overlap_chars: int = 150
    min_chars: int = 100
    semantic: bool = False
    semantic_percentile: float = 90.0


def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """Split one text block into chunk-sized strings."""
    if not text.strip():
        return []
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.target_chars,
        chunk_overlap=config.overlap_chars,
        keep_separator=True,
    )
    if config.semantic:
        return [
            part for group in _semantic_groups(text, config) for part in splitter.split_text(group)
        ]
    return splitter.split_text(text)


def chunk_document(doc: RawDocument, config: ChunkingConfig) -> list[Chunk]:
    """Chunk a text/pdf document into stable-id Chunks (video is handled in the pipeline)."""
    parts = chunk_document_parts(doc, config)
    return [Chunk(id=f"{doc.id}:{i}", doc_id=doc.id, idx=i, text=t) for i, t in enumerate(parts)]


def chunk_document_parts(doc: RawDocument, config: ChunkingConfig) -> list[str]:
    """Document-level split: sections first (structure), then size enforcement."""
    sections = _sections(doc.text, doc.kind)
    parts: list[str] = []
    for section in sections:
        parts.extend(chunk_text(section, config))
    return [p for p in parts if len(p) >= config.min_chars] or [p for p in parts if p.strip()]


def _sections(text: str, kind: DocumentKind) -> list[str]:  # noqa: ARG001 — kind reserved for future format-specific splits
    """Split on markdown headings when present, else on blank-line paragraphs."""
    if _HEADING_RE.search(text):
        splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
            strip_headers=False,
        )
        return [d.page_content for d in splitter.split_text(text) if d.page_content.strip()]
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]


def _semantic_groups(text: str, config: ChunkingConfig) -> list[str]:
    """Merge sentences into groups, cutting where embedding distance spikes."""
    sentences = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    if len(sentences) < 2:
        return [text]
    vectors = np.asarray(get_embeddings().embed_documents(sentences), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    unit = vectors / norms
    distances = (1.0 - np.sum(unit[:-1] * unit[1:], axis=1)).tolist()
    threshold = float(np.percentile(distances, config.semantic_percentile))
    groups: list[str] = []
    current: list[str] = [sentences[0]]
    for sentence, distance in zip(sentences[1:], distances, strict=True):
        if distance >= threshold and len(" ".join(current)) >= config.min_chars:
            groups.append(" ".join(current))
            current = [sentence]
        else:
            current.append(sentence)
    groups.append(" ".join(current))
    return groups
