"""Unit tests for version handling and conflict classification (ADR-0015)."""

from graphrag_service.ingestion.versioning import classify_entity_conflicts


def test_type_changed_is_flagged() -> None:
    old = {"graphrag": {"name": "GraphRAG", "type": "Concept"}}
    new = {"graphrag": {"name": "GraphRAG", "type": "Technology"}}
    conflicts = classify_entity_conflicts(old, new)
    assert [(t, k) for t, k, _d in conflicts] == [("entity_type_changed", "graphrag")]


def test_absent_entity_is_flagged() -> None:
    old = {
        "graphrag": {"name": "GraphRAG", "type": "Concept"},
        "lost": {"name": "Lost", "type": "Concept"},
    }
    new = {"graphrag": {"name": "GraphRAG", "type": "Concept"}}
    conflicts = classify_entity_conflicts(old, new)
    assert [(t, k) for t, k, _d in conflicts] == [("entity_absent", "lost")]


def test_matching_entities_produce_no_conflicts() -> None:
    old = {"graphrag": {"name": "GraphRAG", "type": "Concept"}}
    new = {"graphrag": {"name": "GraphRAG", "type": "Concept"}}
    assert classify_entity_conflicts(old, new) == []


def test_names_normalized_before_comparison() -> None:
    # keys arrive pre-normalized (detect_version_conflicts applies _norm)
    old = {"openai inc": {"name": "OpenAI  Inc", "type": "Organization"}}
    new = {"openai inc": {"name": "OpenAI Inc", "type": "Organization"}}
    assert classify_entity_conflicts(old, new) == []
