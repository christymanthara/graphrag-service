# ADR-0007: Tiered conversation memory for the GraphRAG agent

**Status:** Accepted · **Date:** 2026-11-27

## Context

The phase-1 agent was stateless — each Gradio/API turn was independent, so follow-ups
like "give me an example of *that*" could not resolve. A production assistant needs
conversation memory in three tiers:

| Tier | Purpose | Mechanism |
|---|---|---|
| 1 | Thread memory within a conversation, surviving restarts | Message store keyed by session id |
| 2 | Resolving follow-up references before retrieval | History-aware query condensation (`rag/query.py`, phase 3) |
| 3 | Durable facts/preferences across conversations | Extracted into `(:User)-[:ABOUT]->(:Fact)` nodes, queryable as knowledge (phase 4) |
| — | Agent-loop state (tools, plans) | LangGraph `Neo4jSaver` checkpointer, with the phase-3 agent |

`langchain-neo4j` already ships both `Neo4jChatMessageHistory` and the LangGraph
checkpoint saver — but the former opens a driver per instance and importing
`langchain_neo4j` outside `graph/` would violate the import contract (ADR-0005).

## Decision

- **Tier 1 implemented now** as `graph/repositories/chat_history.py`: a thin store on
  the shared driver — `(:ChatSession {id})-[:HAS_MESSAGE]->(:ChatMessage {seq, role})`,
  messages appended with a per-session `seq`, last-N loading (`GRAPHRAG_CHAT_HISTORY_WINDOW`,
  default 10).
- The chain prompt gains a `history` `MessagesPlaceholder`; `answer_question`,
  `stream_answer`, `astream_answer` take an optional `session_id` (omitted = stateless).
- **Session id convention:** the API generates/echoes one per thread
  (`POST /v1/query` returns it; clients pass it back to continue). The Gradio UI keys
  threads by the Gradio `session_hash` (per page load) — a reload starts a fresh
  thread until phase 3 wires durable ids.
- The session id doubles as the **Langfuse session id** via
  `observability.tracing.langfuse_session`, so memory and traces share one key.
- Tiers 2–4 land with their phases; the phase-3 agent replaces ad-hoc history with a
  LangGraph `Neo4jSaver` checkpointer — do not build the checkpointer twice.

## Consequences

- Conversations persist in the same Neo4j instance as the knowledge graph (separate
  labels; no collision with the knowledge subgraph). Replays of a thread are a
  natural input for evals.
- `seq` from a count-query is safe for single-writer chat threads; a stricter
  monotonic id would be needed if multiple writers per thread ever appear.
- Storing raw user text in Neo4j means the phase-5 redaction pass must cover
  `ChatMessage.content` too, not just logs and traces.
