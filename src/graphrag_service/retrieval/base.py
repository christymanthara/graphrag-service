"""Retrieval: question → context with provenance.

Every retriever returns the same shape — ``Retrieved`` — so the RAG layer can
mix, cite and render them uniformly (ADR-0010).
"""

from dataclasses import dataclass


@dataclass
class Retrieved:
    """One retrieved chunk with provenance and retrieval metadata."""

    chunk_id: str
    doc_id: str
    source: str
    text: str
    score: float
    origin: str  # "vector" | "fulltext" | "entity"
    start_s: float | None = None  # video chunks: citation timestamp window
    end_s: float | None = None
    media_path: str | None = None

    def snippet(self, max_chars: int = 160) -> str:
        """Short text preview for tables and citations."""
        compact = " ".join(self.text.split())
        if len(compact) <= max_chars:
            return compact
        return compact[: max_chars - 1] + "…"


def format_timestamp(seconds: float | None) -> str:
    """Render seconds as H:MM:SS / M:SS; None renders as an empty string."""
    if seconds is None:
        return ""
    total = int(max(seconds, 0))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
