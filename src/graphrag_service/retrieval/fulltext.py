"""Keyword search over the chunk fulltext index (migration 0004)."""

from typing import Any

from graphrag_service.graph.repositories import search as search_repo
from graphrag_service.retrieval.base import Retrieved


def fulltext_search(question: str, k: int = 6) -> list[Retrieved]:
    """Lexical (BM-style scored) search over chunk text."""
    rows = search_repo.fulltext_search_rows(question, k)
    return [
        Retrieved(
            chunk_id=str(row["chunkId"]),
            doc_id=str(row["docId"]),
            source=str(row["source"]),
            text=str(row["text"]),
            score=float(row["score"]),
            origin="fulltext",
            start_s=_optional(row.get("startS")),
            end_s=_optional(row.get("endS")),
            media_path=row.get("mediaPath"),
        )
        for row in rows
    ]


def _optional(value: Any) -> float | None:
    return float(value) if value is not None else None
