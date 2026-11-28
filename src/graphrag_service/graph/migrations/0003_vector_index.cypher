// Vector index over chunk embeddings (phase 2, ADR-0009).
// text-embedding-3-small → 1536 dimensions; switching embedding models requires
// a new index + backfill, so treat the dimension as part of the schema contract.
// NOTE: Neo4j 2026.x renamed the config keys to snake_case (vector.similarity_function).
CREATE VECTOR INDEX chunk_embedding IF NOT EXISTS
FOR (c:Chunk) ON c.embedding
OPTIONS {indexConfig: {`vector.dimensions`: 1536, `vector.similarity_function`: 'cosine'}};
