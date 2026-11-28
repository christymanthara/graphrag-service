"""Hybrid retrieval: fuse the vector, keyword and entity legs.

Fusion is Reciprocal Rank Fusion (RRF) — rank-based, so incompatible score
scales (cosine similarity vs BM25-ish fulltext scores vs entity match scores)
never need calibrating: each list contributes 1/(k + rank). Provenance of every
result is preserved (``origins``), and duplicates across lists are merged.
"""

from dataclasses import dataclass

from graphrag_service.retrieval.base import Retrieved
from graphrag_service.retrieval.fulltext import fulltext_search
from graphrag_service.retrieval.global_search import global_search
from graphrag_service.retrieval.local import entity_search
from graphrag_service.retrieval.vector import vector_search

RRF_K = 60


def fuse(result_lists: list[list[Retrieved]], k: int, rrf_k: int = RRF_K) -> list[Retrieved]:
    """Reciprocal-rank-fuse per-retriever result lists into one ranked list."""
    scores: dict[str, float] = {}
    best: dict[str, Retrieved] = {}
    origins: dict[str, set[str]] = {}

    for results in result_lists:
        for rank, item in enumerate(results, start=1):
            scores[item.chunk_id] = scores.get(item.chunk_id, 0.0) + 1.0 / (rrf_k + rank)
            origins.setdefault(item.chunk_id, set()).add(item.origin)
            current = best.get(item.chunk_id)
            # keep the richest representative (timestamps/media) and the best raw score
            if current is None or item.score > current.score:
                merged = item
                if current is not None:
                    merged = _merge_provenance(current, item)
                best[item.chunk_id] = merged
            elif current is not None:
                best[item.chunk_id] = _merge_provenance(current, item)

    fused: list[Retrieved] = []
    for chunk_id, score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]:
        item = best[chunk_id]
        fused.append(
            Retrieved(
                chunk_id=item.chunk_id,
                doc_id=item.doc_id,
                source=item.source,
                text=item.text,
                score=round(score, 6),
                origin="+".join(sorted(origins[chunk_id])),
                start_s=item.start_s,
                end_s=item.end_s,
                media_path=item.media_path,
            )
        )
    return fused


def _merge_provenance(a: Retrieved, b: Retrieved) -> Retrieved:
    """Fill missing timestamp/media info from the duplicate."""
    return Retrieved(
        chunk_id=a.chunk_id,
        doc_id=a.doc_id,
        source=a.source,
        text=a.text if len(a.text) >= len(b.text) else b.text,
        score=max(a.score, b.score),
        origin=a.origin,
        start_s=a.start_s if a.start_s is not None else b.start_s,
        end_s=a.end_s if a.end_s is not None else b.end_s,
        media_path=a.media_path or b.media_path,
    )


@dataclass
class HybridOptions:
    """Which legs to run and how deep."""

    k: int = 6
    semantic: bool = True
    keywords: bool = True
    entities: bool = True
    global_: bool = True  # community-summary leg (empty until communities are built)
    per_leg_k: int = 6
    max_entities: int = 5


def hybrid_search(question: str, options: HybridOptions | None = None) -> list[Retrieved]:
    """Run the enabled retrieval legs and fuse them into one ranked list."""
    options = options or HybridOptions()
    lists: list[list[Retrieved]] = []
    if options.semantic:
        lists.append(vector_search(question, options.per_leg_k))
    if options.keywords:
        lists.append(fulltext_search(question, options.per_leg_k))
    if options.entities:
        lists.append(entity_search(question, options.per_leg_k, options.max_entities))
    if options.global_:
        lists.append(global_search(question, k=3))
    return fuse(lists, options.k)
