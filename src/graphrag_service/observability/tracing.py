"""Langfuse tracing wired in one place.

The LangChain callback handler is attached to every chain invocation; worker
jobs can be linked to the API trace that enqueued them via ``trace_context``.
All Langfuse imports are confined to this module (and ``evals/``).
"""

from typing import Any

from graphrag_service.config import get_settings
from graphrag_service.observability.logging import get_logger

logger = get_logger(__name__)


def tracing_active() -> bool:
    """Whether Langfuse should be attached (enabled and configured)."""
    s = get_settings().langfuse
    return bool(s.enabled and s.public_key and s.secret_key)


def get_langfuse_handler() -> Any | None:
    """Return a fresh LangChain callback handler, or None when disabled.

    Import happens lazily so environments without Langfuse credentials do not
    pay for (or fail on) the SDK import.
    """
    if not tracing_active():
        return None
    from langfuse.langchain import CallbackHandler  # noqa: PLC0415

    return CallbackHandler()


def flush_observability() -> None:
    """Flush buffered spans; call on process shutdown and after short-lived jobs."""
    if not tracing_active():
        return
    try:
        from langfuse import get_client  # noqa: PLC0415

        get_client().flush()
    except Exception:  # noqa: BLE001 — observability must never break shutdown
        logger.warning("langfuse_flush_failed")
