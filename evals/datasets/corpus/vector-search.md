# Vector search in graphrag-service

Chunk embeddings are stored on `(:Chunk)` nodes and indexed by the
`chunk_embedding` vector index created by migration 0003. The index uses cosine
similarity with 1536 dimensions, matching the `text-embedding-3-small` embedding
model configured by `OPENAI_EMBEDDING_MODEL`.

At query time the question is embedded and the index is queried with
`db.index.vector.queryNodes`, returning the nearest chunks with their similarity
scores. If the embedding model changes, the index dimension must change with it:
treat the dimension as part of the schema contract and add a new migration.
