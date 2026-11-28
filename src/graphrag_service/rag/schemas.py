"""RAG output contracts (ADR-0010): answers always carry their citations."""

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """One context block the answer drew from; `index` matches [n] markers."""

    index: int = Field(ge=1)
    chunk_id: str
    doc_id: str
    source: str
    score: float
    origin: str = ""
    start_s: float | None = None
    end_s: float | None = None
    snippet: str = ""


class Answer(BaseModel):
    """The final artifact of `/v1/query`: answer text plus provenance."""

    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)


class RetrievedItem(BaseModel):
    """Serialized retrieval result for `/v1/search` (no LLM involved)."""

    chunk_id: str
    doc_id: str
    source: str
    score: float
    origin: str
    text: str
    start_s: float | None = None
    end_s: float | None = None
