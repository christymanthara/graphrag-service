"""Neo4j-backed conversation memory (tier 1, ADR-0007).

Schema: ``(:ChatSession {id})-[:HAS_MESSAGE]->(:ChatMessage {seq, role, content})``.
The session id doubles as the Langfuse session id, so traces group by conversation.
Message seq is derived from the per-session message count — safe under single-writer
usage per thread, which holds for chat sessions.
"""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from graphrag_service.config import get_settings
from graphrag_service.graph.driver import get_sync_driver

_ROLE_TO_MESSAGE: dict[str, type[BaseMessage]] = {
    "human": HumanMessage,
    "ai": AIMessage,
}

_ENSURE_AND_APPEND = """
MERGE (s:ChatSession {id: $sid})
ON CREATE SET s.createdAt = timestamp()
WITH s
OPTIONAL MATCH (s)-[:HAS_MESSAGE]->(existing:ChatMessage)
WITH s, count(existing) AS seq
CREATE (s)-[:HAS_MESSAGE]->(:ChatMessage {
  seq: seq, role: $role, content: $content, createdAt: timestamp()
})
"""

_LOAD_RECENT = """
MATCH (:ChatSession {id: $sid})-[:HAS_MESSAGE]->(m:ChatMessage)
WHERE m.role IN ['human', 'ai']
WITH m ORDER BY m.seq DESC LIMIT $limit
RETURN m.role AS role, m.content AS content
ORDER BY m.seq ASC
"""


def append_message(session_id: str, role: str, content: str) -> None:
    """Append one message to a thread, creating the session on first use."""
    driver = get_sync_driver()
    driver.execute_query(
        _ENSURE_AND_APPEND,
        sid=session_id,
        role=role,
        content=content,
        database_=get_settings().neo4j.database,
    )


def load_recent_messages(session_id: str, limit: int) -> list[BaseMessage]:
    """Return the last ``limit`` messages of a thread, oldest first."""
    if limit <= 0 or not session_id:
        return []
    driver = get_sync_driver()
    records, _, _ = driver.execute_query(
        _LOAD_RECENT,
        sid=session_id,
        limit=limit,
        database_=get_settings().neo4j.database,
    )
    messages: list[BaseMessage] = []
    for record in records:
        message_cls = _ROLE_TO_MESSAGE.get(record["role"])
        if message_cls is not None:
            messages.append(message_cls(content=record["content"]))
    return messages
