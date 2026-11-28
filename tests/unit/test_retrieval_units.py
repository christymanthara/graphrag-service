"""Unit tests for hybrid fusion (RRF), context building and evaluators."""

from graphrag_service.evals.evaluators import keyword_coverage, retrieval_hit
from graphrag_service.rag.answer import build_context
from graphrag_service.retrieval.base import Retrieved, format_timestamp
from graphrag_service.retrieval.hybrid import fuse


def _r(chunk_id: str, score: float, origin: str, start_s: float | None = None) -> Retrieved:
    return Retrieved(
        chunk_id=chunk_id,
        doc_id=f"doc-{chunk_id}",
        source=f"{chunk_id}.md",
        text=f"text of {chunk_id}",
        score=score,
        origin=origin,
        start_s=start_s,
        end_s=None if start_s is None else start_s + 10,
    )


def test_fuse_ranks_across_lists_with_rrf() -> None:
    top = fuse([[_r("a", 0.9, "vector"), _r("b", 0.8, "vector")], [_r("b", 12.0, "fulltext")]], k=3)
    # b appears in both lists → highest fused score; a is second
    assert [item.chunk_id for item in top] == ["b", "a"]
    assert top[0].score > top[1].score
    assert top[0].origin == "fulltext+vector"  # joint provenance, sorted


def test_fuse_records_joint_origins_and_dedupes() -> None:
    top = fuse([[_r("a", 0.9, "vector")], [_r("a", 5.0, "entity")]], k=5)
    assert len(top) == 1
    assert top[0].origin == "entity+vector"


def test_fuse_respects_k_and_rrf_k() -> None:
    big = [_r(f"c{i}", 1.0 / (i + 1), "vector") for i in range(10)]
    assert len(fuse([big], k=4)) == 4
    # with a large rrf_k the rank-1 item wins clearly over rank-2
    assert fuse([big], k=2, rrf_k=1000)[0].chunk_id == "c0"


def test_build_context_numbers_blocks_and_builds_citations() -> None:
    retrieved = [_r("c1", 0.5, "vector"), _r("c2", 0.4, "entity", start_s=75.0)]
    context, citations = build_context(retrieved)
    assert "[1] source=c1.md" in context
    assert "[2] source=c2.md (1:15–1:25)" in context
    assert [c.index for c in citations] == [1, 2]
    assert citations[1].start_s == 75.0
    assert citations[0].snippet.startswith("text of c1")


def test_format_timestamp_variants() -> None:
    assert format_timestamp(None) == ""
    assert format_timestamp(0) == "0:00"
    assert format_timestamp(75) == "1:15"
    assert format_timestamp(3675) == "1:01:15"


def test_retrieval_hit_and_keyword_coverage() -> None:
    assert retrieval_hit(["a.md", "b.md"], "b.md")
    assert not retrieval_hit(["a.md"], "b.md")
    assert keyword_coverage("Neo4j stores the graph", ["neo4j", "graph"]) == 1.0
    assert keyword_coverage("unrelated text", ["neo4j"]) == 0.0
