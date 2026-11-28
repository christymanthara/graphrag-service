"""Model factories.

Every model call in the service is created here so LangChain is the single
instrumentation surface (Langfuse sees everything) and provider swaps stay
local. Roles let us route cheap models to extraction and strong models to
answering later, without touching call sites.
"""

from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pydantic import SecretStr

from graphrag_service.config import get_settings

_ROLE_TEMPERATURE: dict[str, float] = {
    "answer": 0.2,
    "extraction": 0.0,
    "judge": 0.0,
}

# The factories always pass an explicit base_url so the OpenAI SDK's own
# environment sniffing (OPENAI_BASE_URL) can never surprise us mid-process.
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


def get_chat_model(role: str = "answer") -> BaseChatModel:
    """Return the chat model for a role (answer, extraction, judge).

    Honors ``OPENAI_BASE_URL`` for OpenAI-compatible endpoints (OpenRouter,
    LiteLLM, vLLM, Ollama/LM Studio…); empty means the official OpenAI API.
    The api_key is always passed explicitly — pydantic-settings reads it from
    ``.env`` without exporting it, so SDK env-sniffing would miss it.
    """
    s = get_settings().openai
    temperature = _ROLE_TEMPERATURE.get(role, 0.2)
    api_key = SecretStr(s.api_key) if s.api_key else None
    if s.base_url:
        return ChatOpenAI(
            model=s.model, temperature=temperature, base_url=s.base_url, api_key=api_key
        )
    return ChatOpenAI(model=s.model, temperature=temperature, api_key=api_key)


def chat_credentials_available() -> bool:
    """Whether the chat model can be constructed (answers, extraction, judge)."""
    return bool(get_settings().openai.api_key)


def get_embeddings() -> Embeddings:
    """Return the embedding model used for chunks and retrieval.

    Backend is chosen by ``GRAPHRAG_EMBEDDING_BACKEND``:
    - ``"openai"`` (default): API embeddings via OPENAI_* settings;
      ``OPENAI_EMBEDDING_BASE_URL`` overrides the endpoint when the provider
      serves embeddings separately from chat (e.g. Z.AI/GLM).
    - ``"local"``: sentence-transformers on this machine (default model
      google/embeddinggemma-2, ADR-0012) — no API calls, 768-dim vectors.
    """
    s = get_settings()
    if s.app.embedding_backend == "local":
        from graphrag_service.llm.local_embeddings import LocalEmbeddings  # noqa: PLC0415

        return LocalEmbeddings(s.app.local_embedding_model)
    openai_settings = s.openai
    embeddings_base_url = openai_settings.embedding_base_url or openai_settings.base_url
    api_key = SecretStr(openai_settings.api_key) if openai_settings.api_key else None
    if embeddings_base_url:
        return OpenAIEmbeddings(
            model=openai_settings.embedding_model, base_url=embeddings_base_url, api_key=api_key
        )
    return OpenAIEmbeddings(model=openai_settings.embedding_model, api_key=api_key)


def get_audio_client() -> Any:
    """Return the raw OpenAI client for audio transcription.

    Sanctioned exception to ADR-0002: chat/embeddings go through LangChain, but
    langchain-openai 1.x has no transcription surface. Built here so provider
    config stays in one place (and Langfuse has nothing to trace — this is not
    a chat call; the resulting segments are ingested like any text).

    Note: OpenAI-compatible proxies must implement ``audio/transcriptions`` for
    this to work (many only cover chat/completions and embeddings).
    """
    from openai import OpenAI  # noqa: PLC0415

    s = get_settings().openai
    return OpenAI(api_key=s.api_key or None, base_url=s.base_url or DEFAULT_OPENAI_BASE_URL)
