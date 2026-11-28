"""Central, env-driven settings.

Each concern has its own ``BaseSettings`` block with its own env prefix, so
environment variables match what the underlying SDKs already expect
(``LANGFUSE_*``, ``OPENAI_*``) or follow the service convention (``GRAPHRAG_*``,
``NEO4J_*``).
"""

from functools import lru_cache

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = ".env"


class AppSettings(BaseSettings):
    """Service-level settings."""

    model_config = SettingsConfigDict(env_prefix="GRAPHRAG_", env_file=_ENV_FILE, extra="ignore")

    env: str = "local"
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = 8000
    chat_history_window: int = 10
    media_dir: str = "data/media"
    # LLM graph extraction during ingestion (embed-only ingestion works without it)
    extract_entities: bool = True
    # ARQ/Redis for async ingestion jobs (phase 4)
    redis_url: str = "redis://localhost:6379"
    # Embedding backend: "openai" (API via OPENAI_* settings) or "local"
    # (sentence-transformers, runs on this machine — see ADR-0012).
    embedding_backend: str = "openai"
    local_embedding_model: str = "google/embeddinggemma-2"


class Neo4jSettings(BaseSettings):
    """Connection to the graph store."""

    model_config = SettingsConfigDict(env_prefix="NEO4J_", env_file=_ENV_FILE, extra="ignore")

    uri: str = "bolt://localhost:7687"
    username: str = "neo4j"
    password: str = "graphrag-dev"
    database: str = "neo4j"


class LangfuseSettings(BaseSettings):
    """Tracing backend. Keys are required only when tracing is enabled."""

    model_config = SettingsConfigDict(env_prefix="LANGFUSE_", env_file=_ENV_FILE, extra="ignore")

    enabled: bool = True
    public_key: str = ""
    secret_key: str = ""
    base_url: str = "https://cloud.langfuse.com"


class OpenAISettings(BaseSettings):
    """Default model provider (config-driven; other providers are extras)."""

    model_config = SettingsConfigDict(env_prefix="OPENAI_", env_file=_ENV_FILE, extra="ignore")

    api_key: str = ""
    # Any OpenAI-compatible endpoint (OpenRouter, LiteLLM, vLLM, Z.AI/GLM…).
    # Empty = official OpenAI. Must include the version path, e.g. …/v1 or …/v4.
    base_url: str = ""
    # Optional override for embeddings only (falls back to base_url). Needed when a
    # provider serves chat and embeddings on different endpoints, e.g. Z.AI's coding
    # endpoint (/api/coding/paas/v4) vs its general PaaS endpoint (/api/paas/v4).
    embedding_base_url: str = ""
    model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    transcribe_model: str = "whisper-1"


class Settings(BaseModel):
    """Aggregate settings object handed around the app."""

    app: AppSettings = Field(default_factory=AppSettings)
    neo4j: Neo4jSettings = Field(default_factory=Neo4jSettings)
    langfuse: LangfuseSettings = Field(default_factory=LangfuseSettings)
    openai: OpenAISettings = Field(default_factory=OpenAISettings)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()
