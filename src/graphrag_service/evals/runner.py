"""Golden-set eval runner (ADR-0011).

Layer 1 (always): retrieval gate — does hybrid retrieval surface the expected
source for each golden question? Deterministic, needs no API keys.
Layer 2 (when credentials exist): run the answer chain and LLM-judge grounding.

The report exits non-zero (CLI) when the pass rate is below threshold, making
this a regression gate. Runs are traced to Langfuse by the answer chain itself;
CI wiring arrives in phase 5.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from graphrag_service.evals.evaluators import (
    keyword_coverage,
    llm_available,
    llm_judge,
    retrieval_hit,
)
from graphrag_service.ingestion.chunking import ChunkingConfig
from graphrag_service.ingestion.pipeline import ingest_path
from graphrag_service.observability.logging import get_logger
from graphrag_service.rag.answer import answer_question
from graphrag_service.retrieval.base import Retrieved
from graphrag_service.retrieval.hybrid import hybrid_search

logger = get_logger(__name__)

DEFAULT_DATASET = Path(__file__).parent / "datasets" / "golden.jsonl"


@dataclass
class EvalCase:
    question: str
    expected_source: str
    expected_keywords: list[str] = field(default_factory=list)


@dataclass
class CaseResult:
    question: str
    expected_source: str
    retrieved_sources: list[str]
    hit: bool
    answer: str | None = None
    grounded: bool | None = None
    judge_reason: str | None = None
    keyword_coverage: float | None = None


@dataclass
class EvalReport:
    results: list[CaseResult]
    retrieval_pass_rate: float
    grounding_pass_rate: float | None = None  # None when the judge didn't run

    def passed(self, threshold: float) -> bool:
        gate = self.retrieval_pass_rate >= threshold and (
            self.grounding_pass_rate is None or self.grounding_pass_rate >= threshold
        )
        return gate


def load_cases(dataset_path: Path) -> list[EvalCase]:
    cases: list[EvalCase] = []
    with Path(dataset_path).open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            cases.append(
                EvalCase(
                    question=row["question"],
                    expected_source=row["expected_source"],
                    expected_keywords=list(row.get("expected_keywords", [])),
                )
            )
    return cases


def run_evals(
    dataset_path: Path = DEFAULT_DATASET, k: int = 6, with_answer: bool | None = None
) -> EvalReport:
    """Run all golden cases. ``with_answer`` forces the LLM layer on/off; default auto."""
    cases = load_cases(dataset_path)
    judge_runs = llm_available() if with_answer is None else with_answer
    results: list[CaseResult] = []
    for case in cases:
        retrieved: list[Retrieved] = hybrid_search(case.question)
        sources = [r.source for r in retrieved]
        result = CaseResult(
            question=case.question,
            expected_source=case.expected_source,
            retrieved_sources=sources,
            hit=retrieval_hit(sources, case.expected_source),
        )
        if judge_runs:
            answer = answer_question(case.question, retrieve=True, k=k)
            result.answer = answer.answer
            result.keyword_coverage = keyword_coverage(answer.answer, case.expected_keywords)
            context = "\n\n".join(r.text for r in retrieved)
            verdict = llm_judge(case.question, answer.answer, context)
            result.grounded = bool(verdict["grounded"])
            result.judge_reason = str(verdict["reason"])
        results.append(result)

    retrieval_rate = (sum(1 for r in results if r.hit) / len(results)) if results else 0.0
    grounded_results = [r for r in results if r.grounded is not None]
    grounding_rate = (
        (sum(1 for r in grounded_results if r.grounded) / len(grounded_results))
        if grounded_results
        else None
    )
    return EvalReport(
        results=results,
        retrieval_pass_rate=retrieval_rate,
        grounding_pass_rate=grounding_rate,
    )


def ensure_corpus_ingested(corpus_dir: Path | None = None) -> None:
    """Ingest the golden corpus if its documents are not yet in the graph.

    Ingestion is idempotent (content-derived ids), so this is cheap to call
    before every eval run.
    """
    directory = corpus_dir or (DEFAULT_DATASET.parent / "corpus")
    for path in sorted(Path(directory).glob("*.md")):
        ingest_path(path, config=ChunkingConfig())
