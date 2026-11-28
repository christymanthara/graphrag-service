"""Batch embedding of chunk texts via the llm layer's embedder."""

from graphrag_service.llm.factory import get_embeddings


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed chunk texts in one batched call (the integration batches internally)."""
    if not texts:
        return []
    return get_embeddings().embed_documents(texts)
