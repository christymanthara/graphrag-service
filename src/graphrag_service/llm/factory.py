"""Model factories.

Every model call in the service is created here so LangChain is the single
instrumentation surface (Langfuse sees everything) and provider swaps stay
local. Roles let us route cheap models to extraction and strong models to
answering later, without touching call sites.
"""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from graphrag_service.config import get_settings

_ROLE_TEMPERATURE: dict[str, float] = {
    "answer": 0.2,
    "extraction": 0.0,
    "judge": 0.0,
}


def get_chat_model(role: str = "answer") -> BaseChatModel:
    """Return the chat model for a role (answer, extraction, judge)."""
    s = get_settings().openai
    return ChatOpenAI(model=s.model, temperature=_ROLE_TEMPERATURE.get(role, 0.2))


def get_embeddings() -> OpenAIEmbeddings:
    """Return the embedding model used for chunks, entities and summaries."""
    s = get_settings().openai
    return OpenAIEmbeddings(model=s.embedding_model)
