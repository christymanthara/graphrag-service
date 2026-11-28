// Full-text index over chunk text (phase 3, ADR-0010) — the keyword leg of
// hybrid retrieval. Vector leg comes from 0003.
CREATE FULLTEXT INDEX chunk_text_fulltext IF NOT EXISTS
FOR (c:Chunk) ON EACH [c.text];
