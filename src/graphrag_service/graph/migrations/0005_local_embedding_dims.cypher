// Switch the chunk vector index to the local embedding model (ADR-0012):
// google/embeddinggemma-2 outputs 768 dims (native, MRL-truncatable to
// 256/512/768). The previous index (0003, 1536 dims for text-embedding-3-small)
// must be dropped — embeddings are not compatible across models, so re-ingest
// or run `graphrag reembed` after applying this migration.
DROP INDEX chunk_embedding IF EXISTS;
CREATE VECTOR INDEX chunk_embedding IF NOT EXISTS
FOR (c:Chunk) ON c.embedding
OPTIONS {indexConfig: {`vector.dimensions`: 768, `vector.similarity_function`: 'cosine'}};
