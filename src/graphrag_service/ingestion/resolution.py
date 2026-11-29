"""Entity resolution: fuzzy merge of duplicate entity nodes (ADR-0014).

Grouping is deterministic (difflib on type-partitioned normalized names); the
canonical entity of a group is the one with the most chunk mentions (degree),
tie-broken by the shorter name. MENTIONED_IN and RELATED edges are re-pointed,
duplicates removed. LLM confirmation is deliberately deferred — run
``graphrag resolve`` (or the worker task) after ingesting.
"""

from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver
from graphrag_service.ingestion.models import sha16

_MERGE = """
MATCH (keep:Entity {id: $keepId})
UNWIND $dupIds AS dupId
MATCH (dup:Entity {id: dupId})
OPTIONAL MATCH (dup)-[:MENTIONED_IN]->(c:Chunk)
MERGE (keep)-[:MENTIONED_IN]->(c)
WITH DISTINCT keep, dup
OPTIONAL MATCH (dup)-[rOut:RELATED]->(o:Entity)
WHERE o.id <> dup.id
FOREACH (_ IN CASE WHEN o IS NOT NULL THEN [1] ELSE [] END |
  MERGE (keep)-[:RELATED {kind: rOut.kind}]->(o)
)
WITH DISTINCT keep, dup
OPTIONAL MATCH (i:Entity)-[rIn:RELATED]->(dup)
WHERE i.id <> dup.id
FOREACH (_ IN CASE WHEN i IS NOT NULL THEN [1] ELSE [] END |
  MERGE (i)-[:RELATED {kind: rIn.kind}]->(keep)
)
WITH DISTINCT dup
DETACH DELETE dup
"""

_DEGREES = """
UNWIND $ids AS id
OPTIONAL MATCH (e:Entity {id: id})-[m:MENTIONED_IN]->(c:Chunk)
RETURN e.id AS id, count(m) AS degree
"""


@dataclass
class ResolutionReport:
    groups: int = 0
    merged: int = 0  # number of duplicate nodes removed
    canonical_ids: list[str] = field(default_factory=list)


def find_duplicate_groups(
    entities: list[tuple[str, str, str]], threshold: float
) -> list[tuple[str, list[str]]]:
    """Group (id, name, type) triples whose normalized names are near-duplicates.

    Pure function: clusters are formed greedily per type; the returned canonical
    choice happens later (degree-based, in ``resolve_entities``).
    """
    by_type: dict[str, list[tuple[str, str]]] = {}
    for entity_id, name, type_ in entities:
        by_type.setdefault(type_, []).append((entity_id, " ".join(name.lower().split())))

    groups: list[tuple[str, list[str]]] = []
    for type_, members in by_type.items():
        members.sort(key=lambda pair: pair[1])
        cluster: list[tuple[str, str]] = []
        for member in members:
            if cluster and SequenceMatcher(None, cluster[-1][1], member[1]).ratio() < threshold:
                if len(cluster) > 1:
                    groups.append((type_, [eid for eid, _ in cluster]))
                cluster = [member]
            else:
                cluster.append(member)
        if len(cluster) > 1:
            groups.append((type_, [eid for eid, _ in cluster]))
    return groups


def all_entities() -> list[tuple[str, str, str]]:
    records, _, _ = get_sync_driver().execute_query(
        "MATCH (e:Entity) RETURN e.id AS id, e.name AS name, e.type AS type",
        database_=get_settings().neo4j.database,
    )
    return [(str(r["id"]), str(r["name"]), str(r["type"])) for r in records]


def entity_degrees(ids: list[str]) -> dict[str, int]:
    records, _, _ = get_sync_driver().execute_query(
        _DEGREES, parameters_={"ids": ids}, database_=get_settings().neo4j.database
    )
    return {str(r["id"]): int(r["degree"]) for r in records}


def merge_entities(keep_id: str, dup_ids: list[str]) -> None:
    get_sync_driver().execute_query(
        _MERGE,
        parameters_={"keepId": keep_id, "dupIds": dup_ids},
        database_=get_settings().neo4j.database,
    )


def resolve_entities(threshold: float = 0.92) -> ResolutionReport:
    """Find near-duplicate entity names and merge each group into one node."""
    entities = all_entities()
    report = ResolutionReport()
    for _group_type, member_ids in find_duplicate_groups(entities, threshold):
        degrees = entity_degrees(member_ids)
        names = {eid: name for eid, name, _t in entities}
        keep = sorted(
            member_ids,
            key=lambda eid: (-degrees.get(eid, 0), len(names.get(eid, "")), eid),
        )[0]
        dups = [eid for eid in member_ids if eid != keep]
        merge_entities(keep, dups)
        report.groups += 1
        report.merged += len(dups)
        report.canonical_ids.append(keep)
    return report


# --- governance workflow (ADR-0015): propose → human review → approve/reject ----


def proposal_id(keep_id: str, dup_ids: list[str]) -> str:
    """Deterministic id so repeated scans don't pile up duplicate proposals."""
    return f"merge:{sha16(keep_id + '|' + '|'.join(sorted(dup_ids)))}"


def propose_merges(threshold: float = 0.92) -> dict[str, int]:
    """Scan for near-duplicates and create pending MergeProposal nodes.

    Nothing is merged here — proposals wait for ``approve_proposal``.
    """
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    entities = all_entities()
    created = existing = 0
    groups = find_duplicate_groups(entities, threshold)
    for _group_type, member_ids in groups:
        degrees = entity_degrees(member_ids)
        names = {eid: name for eid, name, _t in entities}
        keep = sorted(
            member_ids,
            key=lambda eid: (-degrees.get(eid, 0), len(names.get(eid, "")), eid),
        )[0]
        dups = [eid for eid in member_ids if eid != keep]
        if vrepo.create_proposal(proposal_id(keep, dups), keep, dups):
            created += 1
        else:
            existing += 1
    return {"proposals": created, "existing": existing, "groups": len(groups)}


def approve_proposal(proposal_id_str: str) -> dict[str, int] | None:
    """Merge the proposed group; returns counts, or None if not pending."""
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    proposal = vrepo.get_proposal(proposal_id_str)
    if proposal is None or proposal["status"] != "pending":
        return None
    keep_id = str(proposal["keepId"])
    dup_ids = [str(d) for d in proposal["dupIds"]]
    merge_entities(keep_id, dup_ids)
    vrepo.set_proposal_status(proposal_id_str, "approved")
    return {"merged": len(dup_ids)}


def reject_proposal(proposal_id_str: str) -> bool:
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    proposal = vrepo.get_proposal(proposal_id_str)
    if proposal is None or proposal["status"] != "pending":
        return False
    return vrepo.set_proposal_status(proposal_id_str, "rejected")


def apply_all_pending() -> int:
    """Auto-approve every pending proposal (the no-governance path)."""
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    merged = 0
    for proposal in vrepo.list_pending_proposals():
        if approve_proposal(str(proposal["id"])) is not None:
            merged += 1
    return merged


def list_pending_proposals() -> list[dict[str, Any]]:
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    return vrepo.list_pending_proposals()
