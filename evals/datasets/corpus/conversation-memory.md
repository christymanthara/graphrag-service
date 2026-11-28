# Conversation memory in graphrag-service

Conversation memory stores one thread per session in Neo4j as
`(:ChatSession)-[:HAS_MESSAGE]->(:ChatMessage)` nodes. The session id doubles as
the Langfuse session id, so traces group by conversation.

The answer chain loads the last few messages of the thread into the prompt, so
follow-up questions like "give me an example of that" resolve against earlier
turns. The number of messages included is configurable with
`GRAPHRAG_CHAT_HISTORY_WINDOW` and defaults to 10.
