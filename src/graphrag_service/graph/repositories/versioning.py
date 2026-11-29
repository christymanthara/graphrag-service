"""Governance queries: document supersession, conflicts, merge proposals (ADR-0015).

Designs borrowed from deeplethe/utopia (issue #1): re-ingested documents form
supersession chains instead of unrelated duplicates; proposed entity merges wait
for human approval; conflicts between versions are recorded, not silently lost.
"""

from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver


def _db() -> str:
    return get_settings().neo4j.database


def _run(query: str, **params: Any) -> list[dict[str, Any]]:
    records, _, _ = get_sync_driver().execute_query(
        query, parameters_=dict(params), database_=_db()
    )
    return [dict(record) for record in records]


# --- document versioning -------------------------------------------------------

_FIND_CURRENT_VERSION = """
MATCH (d:Document {source: $source, kind: $kind})
WHERE NOT (d)-[:SUPERSEDED_BY]->()
RETURN d.id AS id, d.contentHash AS contentHash LIMIT 1
"""

_LINK_SUPERSEDED_BY = """
MATCH (old:Document {id: $oldId}), (new:Document {id: $newId})
MERGE (old)-[:SUPERSEDED_BY]->(new)
SET old.supersededAt = timestamp()
"""


def current_version(source: str, kind: str) -> dict[str, str] | None:
    """The current (not superseded) document version for a source/kind."""
    rows = _run(_FIND_CURRENT_VERSION, source=source, kind=kind)
    return {"id": str(rows[0]["id"]), "contentHash": str(rows[0]["contentHash"])} if rows else None


def link_superseded_by(old_id: str, new_id: str) -> None:
    _run(_LINK_SUPERSEDED_BY, oldId=old_id, newId=new_id)


# --- conflicts ------------------------------------------------------------------

_CREATE_CONFLICT = """
MERGE (c:Conflict {id: $id})
SET c.type = $type, c.detail = $detail, c.status = 'open',
    c.createdAt = coalesce(c.createdAt, timestamp())
WITH c
MATCH (d:Document {id: $docId})
MERGE (c)-[:CONFLICTS_WITH]->(d)
"""

_LIST_CONFLICTS = """
MATCH (c:Conflict) WHERE c.status = 'open'
RETURN c.id AS id, c.type AS type, c.detail AS detail, c.createdAt AS createdAt
ORDER BY c.createdAt DESC
"""

_RESOLVE_CONFLICT = """
MATCH (c:Conflict {id: $id})
SET c.status = 'resolved', c.resolvedAt = timestamp()
RETURN c.id AS id
"""


def create_conflict(conflict_id: str, type_: str, detail: str, doc_id: str) -> None:
    _run(_CREATE_CONFLICT, id=conflict_id, type=type_, detail=detail, docId=doc_id)


def list_open_conflicts() -> list[dict[str, Any]]:
    return _run(_LIST_CONFLICTS)


def resolve_conflict(conflict_id: str) -> bool:
    rows = _run(_RESOLVE_CONFLICT, id=conflict_id)
    return bool(rows)


def document_entity_versions(doc_id: str) -> list[dict[str, str]]:
    """Entities mentioned by a document's chunks: normalized name + declared type."""
    return _run(
        """
        MATCH (d:Document {id: $docId})<-[:CHUNK_OF]-(c:Chunk)<-[:MENTIONED_IN]-(e:Entity)
        RETURN DISTINCT e.name AS name, e.type AS type
        """,
        docId=doc_id,
    )


# --- merge proposals --------------------------------------------------------------

_CREATE_PROPOSAL = """
MERGE (p:MergeProposal {id: $id})
ON CREATE SET p.keepId = $keepId, p.dupIds = $dupIds, p.status = 'pending',
              p.createdAt = timestamp()
RETURN p.status AS status
"""

_LIST_PENDING = """
MATCH (p:MergeProposal {status: 'pending'})
RETURN p.id AS id, p.keepId AS keepId, p.dupIds AS dupIds, p.createdAt AS createdAt
ORDER BY p.createdAt DESC
"""

_GET_PROPOSAL = """
MATCH (p:MergeProposal {id: $id})
RETURN p.id AS id, p.keepId AS keepId, p.dupIds AS dupIds, p.status AS status
"""

_SET_PROPOSAL_STATUS = """
MATCH (p:MergeProposal {id: $id})
SET p.status = $status, p.decidedAt = timestamp()
RETURN p.id AS id
"""


def create_proposal(proposal_id: str, keep_id: str, dup_ids: list[str]) -> bool:
    """Idempotent: returns True when a pending proposal was created now."""
    rows = _run(_CREATE_PROPOSAL, id=proposal_id, keepId=keep_id, dupIds=dup_ids)
    return bool(rows) and rows[0]["status"] == "pending"


def list_pending_proposals() -> list[dict[str, Any]]:
    return _run(_LIST_PENDING)


def get_proposal(proposal_id: str) -> dict[str, Any] | None:
    rows = _run(_GET_PROPOSAL, id=proposal_id)
    return rows[0] if rows else None


def set_proposal_status(proposal_id: str, status: str) -> bool:
    rows = _run(_SET_PROPOSAL_STATUS, id=proposal_id, status=status)
    return bool(rows)
