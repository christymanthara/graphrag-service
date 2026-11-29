"""Search queries backing the retrieval layer (phase 3, ADR-0010).

Three legs: vector (0003 index), keyword (0004 fulltext index), and entity
expansion (0001 fulltext index on entity names + MENTIONED_IN edges). All are
read-only; user text is escaped before hitting the fulltext engine.
"""

import re
from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver

_LUCENE_SPECIALS = re.compile(r'[+\-!(){}\[\]^"~*?:\\/&|]')

_VECTOR_SEARCH = """
CALL db.index.vector.queryNodes('chunk_embedding', $k, $embedding)
YIELD node, score
MATCH (d:Document {id: node.docId})
WHERE NOT (d)-[:SUPERSEDED_BY]->()
OPTIONAL MATCH (node)-[:SEGMENT]->(g:VideoSegment)
RETURN node.id AS chunkId, node.text AS text, node.docId AS docId,
       d.source AS source, d.mediaPath AS mediaPath, score,
       g.startS AS startS, g.endS AS endS
"""

_FULLTEXT_SEARCH = """
CALL db.index.fulltext.queryNodes('chunk_text_fulltext', $query)
YIELD node, score
WITH node, score LIMIT $k * 2
MATCH (d:Document {id: node.docId})
WHERE NOT (d)-[:SUPERSEDED_BY]->()
OPTIONAL MATCH (node)-[:SEGMENT]->(g:VideoSegment)
RETURN node.id AS chunkId, node.text AS text, node.docId AS docId,
       d.source AS source, d.mediaPath AS mediaPath, score,
       g.startS AS startS, g.endS AS endS
LIMIT $k
"""

_ENTITY_EXPAND = """
CALL db.index.fulltext.queryNodes('entity_name_fulltext', $query)
YIELD node, score
WITH node AS e, score LIMIT $maxEntities
MATCH (e)-[:MENTIONED_IN]->(c:Chunk)
MATCH (d:Document {id: c.docId})
WHERE NOT (d)-[:SUPERSEDED_BY]->()
OPTIONAL MATCH (c)-[:SEGMENT]->(g:VideoSegment)
RETURN c.id AS chunkId, c.text AS text, c.docId AS docId,
       d.source AS source, d.mediaPath AS mediaPath, score,
       g.startS AS startS, g.endS AS endS
LIMIT $k
"""


def lucene_escape(text: str) -> str:
    """Strip Lucene syntax characters so user text is a safe term query."""
    return _LUCENE_SPECIALS.sub(" ", text).strip()


def _db() -> str:
    return get_settings().neo4j.database


def _rows(query_: str, **params: Any) -> list[dict[str, Any]]:
    records, _, _ = get_sync_driver().execute_query(
        query_, parameters_=dict(params), database_=_db()
    )
    return [dict(record) for record in records]


def vector_search_rows(embedding: list[float], k: int) -> list[dict[str, Any]]:
    return _rows(_VECTOR_SEARCH, embedding=embedding, k=k)


def fulltext_search_rows(query: str, k: int) -> list[dict[str, Any]]:
    return _rows(_FULLTEXT_SEARCH, query=lucene_escape(query), k=k)


def entity_expand_rows(query: str, k: int, max_entities: int = 5) -> list[dict[str, Any]]:
    """Chunks mentioning entities whose names match the query."""
    return _rows(_ENTITY_EXPAND, query=lucene_escape(query), k=k, maxEntities=max_entities)
