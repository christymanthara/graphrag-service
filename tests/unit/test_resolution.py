"""Unit tests for entity-resolution grouping and worker task wiring."""

import pytest

from graphrag_service.ingestion.resolution import find_duplicate_groups


def test_find_duplicate_groups_clusters_per_type() -> None:
    entities = [
        ("ent:1", "OpenAI Global", "Organization"),
        ("ent:2", "OpenAI Globals", "Organization"),
        ("ent:3", "Banana", "Concept"),
        ("ent:4", "Bananas", "Concept"),
        ("ent:5", "Acme", "Organization"),
    ]
    groups = find_duplicate_groups(entities, threshold=0.92)
    merged_ids = {eid for _t, ids in groups for eid in ids}
    # both Organization variants and both Banana variants cluster; Acme is alone
    assert {"ent:1", "ent:2"} <= merged_ids
    assert {"ent:3", "ent:4"} <= merged_ids
    assert "ent:5" not in merged_ids


def test_find_duplicate_groups_never_merges_across_types() -> None:
    entities = [
        ("ent:1", "Apollo", "Person"),
        ("ent:2", "Apollo", "Product"),
    ]
    assert find_duplicate_groups(entities, threshold=0.99) == []


async def test_worker_ingest_task_runs_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    """The ARQ task calls the standard pipeline and returns its summary."""
    from graphrag_service.worker.app import ingest_document

    class FakeResult:
        doc_id = "d1"
        source = "unit.md"
        kind = "text"
        chunks = 3
        entities = 1
        relations = 0
        segments = 0

    def fake_ingest_text(source: str, text: str, config: object = None) -> FakeResult:
        return FakeResult()

    monkeypatch.setattr("graphrag_service.ingestion.pipeline.ingest_text", fake_ingest_text)
    result = await ingest_document({}, "unit.md", "hello")
    assert result["doc_id"] == "d1"
    assert result["chunks"] == 3


async def test_worker_resolve_task_proposes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The worker proposes merges for human review (governance default)."""
    from graphrag_service.worker.app import resolve_entities

    def fake_propose(threshold: float = 0.92) -> dict[str, int]:
        return {"proposals": 2, "existing": 1, "groups": 3}

    monkeypatch.setattr("graphrag_service.ingestion.resolution.propose_merges", fake_propose)
    result = await resolve_entities({})
    assert result == {"proposals": 2, "existing": 1, "groups": 3}
