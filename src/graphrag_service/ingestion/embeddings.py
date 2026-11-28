"""Batch embedding of chunk texts via the llm layer's embedder."""

from graphrag_service.graph.repositories import ingest as ingest_repo
from graphrag_service.llm.factory import get_embeddings


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed chunk texts in one batched call (the integration batches internally)."""
    if not texts:
        return []
    return get_embeddings().embed_documents(texts)


def reembed_all(batch_size: int = 64) -> int:
    """Re-embed every chunk with the current embedding backend (ADR-0012).

    Run after switching embedding models/dimensions — the vector index and the
    stored embeddings must agree. Returns the number of chunks processed.
    """
    items = ingest_repo.chunk_texts()
    total = 0
    for start in range(0, len(items), batch_size):
        batch = items[start : start + batch_size]
        vectors = embed_texts([text for _chunk_id, text in batch])
        ingest_repo.set_chunk_embeddings([(batch[i][0], vectors[i]) for i in range(len(batch))])
        total += len(batch)
    return total
