"""Entity-anchored (local) search: query → matching entities → their chunks.

The GraphRAG differentiator: entities extracted at ingest time act as a lookup
structure. This stays cheap because entity names are indexed by fulltext (0001)
and chunk links already exist via MENTIONED_IN.
"""

from typing import Any

from graphrag_service.graph.repositories import search as search_repo
from graphrag_service.retrieval.base import Retrieved


def entity_search(question: str, k: int = 6, max_entities: int = 5) -> list[Retrieved]:
    """Find entities matching the question and return the chunks mentioning them."""
    rows = search_repo.entity_expand_rows(question, k, max_entities)
    return [
        Retrieved(
            chunk_id=str(row["chunkId"]),
            doc_id=str(row["docId"]),
            source=str(row["source"]),
            text=str(row["text"]),
            score=float(row["score"]),
            origin="entity",
            start_s=_optional(row.get("startS")),
            end_s=_optional(row.get("endS")),
            media_path=row.get("mediaPath"),
        )
        for row in rows
    ]


def _optional(value: Any) -> float | None:
    return float(value) if value is not None else None
