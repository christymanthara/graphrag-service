"""Minimal migration runner for graph schema changes.

Migrations are numbered ``*.cypher`` files in ``graph/migrations/``. Each file
may contain multiple statements separated by ``;`` + newline. Comment-only
blocks (``//`` or ``--`` line comments) are ignored. Applied files are recorded
as ``(:_Migration {id})`` nodes, so re-running is idempotent.

Note: Cypher itself only supports ``//`` and ``/* */`` comments — never use
``--`` inside a statement.
"""

import re
from pathlib import Path
from typing import Any

from graphrag_service.config import Settings, get_settings
from graphrag_service.graph.driver import get_sync_driver

MIGRATIONS_DIR = Path(__file__).parent / "migrations"

_STATEMENT_SEPARATOR = re.compile(r";\s*\n")


def split_statements(text: str) -> list[str]:
    """Split a migration file into individual Cypher statements."""

    def is_statement(chunk: str) -> bool:
        lines = [line for line in chunk.strip().splitlines() if line.strip()]
        return bool(lines) and not all(line.lstrip().startswith(("//", "--")) for line in lines)

    return [c.strip() for c in _STATEMENT_SEPARATOR.split(text) if is_statement(c)]


def applied_migrations(session: Any) -> set[str]:
    """Return the ids of migrations already recorded in the database."""
    result = session.run("MATCH (m: `_Migration`) RETURN m.id AS id")
    return {record["id"] for record in result}


def run_migrations(settings: Settings | None = None) -> list[str]:
    """Apply all pending migrations; returns the ids that were applied now."""
    s = settings or get_settings()
    driver = get_sync_driver(s)
    applied: list[str] = []
    with driver.session(database=s.neo4j.database) as session:
        done = applied_migrations(session)
        for path in sorted(MIGRATIONS_DIR.glob("*.cypher")):
            migration_id = path.name
            if migration_id in done:
                continue
            for statement in split_statements(path.read_text(encoding="utf-8")):
                session.run(statement)
            session.run(
                "MERGE (m: `_Migration` {id: $id}) SET m.appliedAt = timestamp()",
                id=migration_id,
            )
            applied.append(migration_id)
    return applied
