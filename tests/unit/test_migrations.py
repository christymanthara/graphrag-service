"""Unit tests for the migration runner's statement splitting."""

from graphrag_service.graph.migrate import split_statements


def test_splits_on_semicolon_newline() -> None:
    text = "CREATE CONSTRAINT a IF NOT EXISTS FOR (n:A) REQUIRE n.id IS UNIQUE;\nCREATE INDEX b;\n"
    assert split_statements(text) == [
        "CREATE CONSTRAINT a IF NOT EXISTS FOR (n:A) REQUIRE n.id IS UNIQUE",
        "CREATE INDEX b",
    ]


def test_comment_only_chunks_are_dropped() -> None:
    text = "-- header comment\n;\nCREATE CONSTRAINT c;\n"
    assert split_statements(text) == ["CREATE CONSTRAINT c"]


def test_preserves_inline_comments_within_statement() -> None:
    text = "RETURN 1 -- trailing note\n;\n"
    assert split_statements(text) == ["RETURN 1 -- trailing note"]
