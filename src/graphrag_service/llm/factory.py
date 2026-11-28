"""Model factories.

Every model call in the service is created here so LangChain is the single
instrumentation surface (Langfuse sees everything) and provider swaps stay
local. Roles let us route cheap models to extraction and strong models to
answering later, without touching call sites.
"""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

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
    """
    s = get_settings().openai
    temperature = _ROLE_TEMPERATURE.get(role, 0.2)
    if s.base_url:
        return ChatOpenAI(model=s.model, temperature=temperature, base_url=s.base_url)
    return ChatOpenAI(model=s.model, temperature=temperature)


def get_embeddings() -> OpenAIEmbeddings:
    """Return the embedding model used for chunks, entities and summaries.

    Uses ``OPENAI_EMBEDDING_BASE_URL`` when set (some providers — e.g. Z.AI/GLM —
    serve chat and embeddings on different endpoints), else ``OPENAI_BASE_URL``.
    """
    s = get_settings().openai
    embeddings_base_url = s.embedding_base_url or s.base_url
    if embeddings_base_url:
        return OpenAIEmbeddings(model=s.embedding_model, base_url=embeddings_base_url)
    return OpenAIEmbeddings(model=s.embedding_model)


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
