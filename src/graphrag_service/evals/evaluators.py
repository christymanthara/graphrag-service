"""Evaluators for the golden-set harness (ADR-0011).

Two layers: a deterministic retrieval gate (runs everywhere, no API keys) and an
optional LLM-as-judge grounding check (runs when model credentials exist).
"""

import json
import re

from graphrag_service.config import get_settings
from graphrag_service.llm.factory import get_chat_model


def retrieval_hit(retrieved_sources: list[str], expected_source: str) -> bool:
    """Deterministic gate: did retrieval surface the expected document?"""
    return expected_source in retrieved_sources


def keyword_coverage(text: str, keywords: list[str]) -> float:
    """Fraction of expected keywords present in the text (case-insensitive)."""
    if not keywords:
        return 1.0
    lowered = text.lower()
    hits = sum(1 for keyword in keywords if keyword.lower() in lowered)
    return hits / len(keywords)


def llm_available() -> bool:
    """Whether the judge can run (credentials configured)."""
    return bool(get_settings().openai.api_key)


_JUDGE_PROMPT = """You are grading a RAG answer. Decide whether every factual claim
in the ANSWER is supported by the CONTEXT. Minor rewording is fine; invented facts
are not.

QUESTION: {question}

CONTEXT:
{context}

ANSWER: {answer}

Reply with exactly one JSON object and nothing else:
{{"grounded": true|false, "reason": "<one sentence>"}}"""


def llm_judge(question: str, answer: str, context: str) -> dict[str, object]:
    """LLM-as-judge grounding check. Returns {'grounded': bool, 'reason': str}."""
    model = get_chat_model("judge")
    result = model.invoke(_JUDGE_PROMPT.format(question=question, context=context, answer=answer))
    text = str(result.content)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return {
                "grounded": bool(parsed.get("grounded", False)),
                "reason": str(parsed.get("reason", "")),
            }
        except json.JSONDecodeError:
            pass
    return {"grounded": False, "reason": f"unparseable judge output: {text[:120]}"}
