"""Community detection (GDS Leiden) and LLM community summaries (ADR-0014).

Communities over the ``(:Entity)-[:RELATED]`` graph are the substrate for global
search: broad questions are answered from community summaries instead of chunks.
Summaries use the chat model (answer-role settings); detection itself is pure GDS.
"""

from contextlib import suppress
from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver
from graphrag_service.observability.logging import get_logger

logger = get_logger(__name__)

_PROJECT = """
CALL gds.graph.project('entity_communities', 'Entity',
  {RELATED: {orientation: 'UNDIRECTED'}})
"""
_LEIDEN = """
CALL gds.leiden.write('entity_communities', {writeProperty: 'communityId'})
"""
_DROP = "CALL gds.graph.drop('entity_communities')"

_COMMUNITY_ROWS = """
MATCH (e:Entity)
WHERE e.communityId IS NOT NULL
WITH e.communityId AS communityId, collect(e.name) AS members
OPTIONAL MATCH (e2:Entity {communityId: communityId})-[:MENTIONED_IN]->(c:Chunk)
WITH communityId, members, collect(c.text)[..5] AS excerpts
RETURN communityId, members, excerpts
"""

# Community id strings are derived from the numeric GDS community id.
_COMMUNITY_ID = "community:{n}"


def detect_communities() -> int:
    """Project the entity graph, run Leiden, write ``communityId`` per entity."""
    driver = get_sync_driver()
    database = get_settings().neo4j.database

    def _run(query: str) -> Any:
        return driver.execute_query(query, database_=database)

    with suppress(Exception):  # projection may not exist on first run; harmless
        _run(_DROP)
    try:
        _run(_PROJECT)
        result = _run(_LEIDEN)
    except Exception:  # noqa: BLE001 — empty graph / GDS unavailable
        logger.warning("community_detection_skipped")
        return 0
    finally:
        with suppress(Exception):
            _run(_DROP)

    communities = result.records[0]["communityCount"] if result.records else 0
    logger.info("communities_detected", count=communities)
    return int(communities)


def _write_summary(
    community_id: str, members: list[str], excerpts: list[str], summary: str
) -> None:
    driver = get_sync_driver()
    database = get_settings().neo4j.database
    driver.execute_query(
        """
        MERGE (c:Community {id: $id})
        SET c.summary = $summary, c.level = 0, c.members = $members
        WITH c
        UNWIND $members AS memberName
        MATCH (e:Entity {communityId: $n, name: memberName})
        MERGE (e)-[:IN_COMMUNITY]->(c)
        """,
        parameters_={
            "id": community_id,
            "summary": summary,
            "members": members,
            "n": _numeric_id(community_id),
        },
        database_=database,
    )
    _ = excerpts  # excerpts shape the prompt only


def _numeric_id(community_id: str) -> int:
    return int(community_id.rsplit(":", 1)[-1])


def build_summaries(min_size: int = 2) -> int:
    """Write an LLM summary per community (skips communities below ``min_size``).

    Idempotent rebuild: existing Community nodes are cleared first, since a new
    detection run may have dissolved previous groupings.
    """
    from graphrag_service.llm.factory import get_chat_model  # noqa: PLC0415

    driver = get_sync_driver()
    driver.execute_query(
        "MATCH (c:Community) DETACH DELETE c", database_=get_settings().neo4j.database
    )
    records, _, _ = driver.execute_query(_COMMUNITY_ROWS, database_=get_settings().neo4j.database)
    model = get_chat_model("answer")
    written = 0
    for record in records:
        members = [str(m) for m in record["members"]]
        if len(members) < min_size:
            continue
        excerpts = [str(e)[:400] for e in record["excerpts"] if e]
        prompt = (
            "Summarize the shared themes of this community of entities from a "
            "knowledge graph in 3-5 sentences, mentioning the key entities.\n"
            f"ENTITIES: {', '.join(members)}\n"
            f"REPRESENTATIVE TEXT: {json_safe(excerpts)}"
        )
        summary = str(model.invoke(prompt).content).strip()
        community_id = _COMMUNITY_ID.format(n=int(record["communityId"]))
        _write_summary(community_id, members, excerpts, summary)
        written += 1
    logger.info("community_summaries_written", count=written)
    return written


def build_communities(min_size: int = 2) -> dict[str, int]:
    """Detect + summarize; the one entry point for CLI and worker."""
    detected = detect_communities()
    summarized = build_summaries(min_size=min_size)
    return {"communities": detected, "summaries": summarized}


def json_safe(excerpts: list[str]) -> str:
    return " | ".join(excerpt.replace("\n", " ") for excerpt in excerpts) or "(none)"


def community_summaries() -> list[tuple[str, str]]:
    """All stored (community_id, summary) pairs for the global-search leg."""
    records, _, _ = get_sync_driver().execute_query(
        "MATCH (c:Community) WHERE c.summary IS NOT NULL RETURN c.id AS id, c.summary AS summary",
        database_=get_settings().neo4j.database,
    )
    return [(str(r["id"]), str(r["summary"])) for r in records]
