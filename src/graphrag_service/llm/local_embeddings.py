"""Local (on-machine) embeddings via sentence-transformers.

Wraps a HuggingFace model — default google/embeddinggemma-2 — with the
EmbeddingGemma task-prompt conventions (ADR-0012): queries carry
``task: search result | query: …``, documents are encoded via the model's
``Document`` prompt (``title: none | text: …``). Vectors are L2-normalized
(the index uses cosine similarity and truncation requires re-normalization).

The model loads lazily on first use; the download happens once (~740M weights).
"""

from typing import Any

from langchain_core.embeddings import Embeddings

QUERY_PROMPT = "task: search result | query: {text}"


class LocalEmbeddings(Embeddings):
    """Embeddings interface backed by a local sentence-transformers model."""

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model: Any = None

    def _ensure_model(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            self._model = SentenceTransformer(self._model_name)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        model = self._ensure_model()
        vectors = model.encode(list(texts), prompt_name="Document", normalize_embeddings=True)
        return [vector.tolist() for vector in vectors]

    def embed_query(self, text: str) -> list[float]:
        model = self._ensure_model()
        vector = model.encode(QUERY_PROMPT.format(text=text), normalize_embeddings=True)
        return vector.tolist()
