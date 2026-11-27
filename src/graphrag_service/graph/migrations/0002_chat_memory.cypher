// Conversation memory (ADR-0007): one thread per session id. Message nodes are
// relationship-scoped and appended with a monotonic per-session seq.
CREATE CONSTRAINT chat_session_id IF NOT EXISTS
FOR (s:ChatSession) REQUIRE s.id IS UNIQUE;
