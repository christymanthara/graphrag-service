"""Vector search over chunk embeddings (migration 0003)."""

from typing import Any

from graphrag_service.graph.repositories import search as search_repo
from graphrag_service.llm.factory import get_embeddings
from graphrag_service.retrieval.base import Retrieved


def vector_search(question: str, k: int = 6) -> list[Retrieved]:
    """Embed the question and query the chunk vector index."""
    embedding = get_embeddings().embed_query(question)
    rows = search_repo.vector_search_rows(embedding, k)
    return [
        Retrieved(
            chunk_id=str(row["chunkId"]),
            doc_id=str(row["docId"]),
            source=str(row["source"]),
            text=str(row["text"]),
            score=float(row["score"]),
            origin="vector",
            start_s=_optional(row.get("startS")),
            end_s=_optional(row.get("endS")),
            media_path=row.get("mediaPath"),
        )
        for row in rows
    ]


def _optional(value: Any) -> float | None:
    return float(value) if value is not None else None
