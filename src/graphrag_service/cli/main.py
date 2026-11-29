"""Operator CLI.

``uv run graphrag db migrate`` | ``db check`` | ``ingest`` | ``hello`` | ``ui``.
The communities/eval commands arrive with phases 3-4.
"""

from pathlib import Path
from typing import Annotated

import typer

from graphrag_service import __version__
from graphrag_service.config import get_settings

app = typer.Typer(
    name="graphrag",
    help="Operate the graphrag-service.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)
db_app = typer.Typer(help="Graph database operations.")
app.add_typer(db_app, name="db")
resolve_app = typer.Typer(
    help="Entity-merge governance: propose → review → approve/reject (ADR-0015)."
)
app.add_typer(resolve_app, name="resolve")


@db_app.command("migrate")
def db_migrate() -> None:
    """Apply pending graph schema migrations."""
    from graphrag_service.graph.migrate import run_migrations  # noqa: PLC0415

    applied = run_migrations(get_settings())
    if applied:
        for migration_id in applied:
            typer.echo(f"applied {migration_id}")
    else:
        typer.echo("up to date")


@db_app.command("check")
def db_check() -> None:
    """Verify Neo4j connectivity."""
    from graphrag_service.graph.driver import get_sync_driver  # noqa: PLC0415

    get_sync_driver(get_settings()).verify_connectivity()
    typer.echo("neo4j connection ok")


@app.command()
def hello(
    question: Annotated[str | None, typer.Option(help="Question to test the chain.")] = None,
) -> None:
    """Run the traced answer chain end to end (model + Langfuse smoke test)."""
    from graphrag_service.observability.tracing import flush_observability, tracing_active  # noqa: PLC0415
    from graphrag_service.rag.answer import answer_question  # noqa: PLC0415

    q = question or "What is GraphRAG in one sentence?"
    result = answer_question(q, retrieve=False)
    typer.echo(result.answer)
    if tracing_active():
        flush_observability()
        typer.echo("(trace sent to Langfuse)")
    else:
        typer.echo("(Langfuse disabled or keys missing — trace skipped)")


@app.command()
def ask(
    question: Annotated[str, typer.Argument()],
    k: Annotated[int, typer.Option(help="Context blocks to retrieve.")] = 6,
) -> None:
    """Ask a retrieval-augmented question and print the answer with citations."""
    from graphrag_service.observability.tracing import flush_observability  # noqa: PLC0415
    from graphrag_service.rag.answer import answer_question  # noqa: PLC0415

    result = answer_question(question, retrieve=True, k=k)
    typer.echo(result.answer)
    if result.citations:
        typer.echo("\nSources:")
        for citation in result.citations:
            stamp = ""
            if citation.start_s is not None:
                from graphrag_service.retrieval.base import format_timestamp  # noqa: PLC0415

                stamp = (
                    f" ({format_timestamp(citation.start_s)}–{format_timestamp(citation.end_s)})"
                )
            typer.echo(f"  [{citation.index}] {citation.source}{stamp} — {citation.snippet}")
    flush_observability()


@app.command()
def ui(
    port: Annotated[int, typer.Option(help="Port for the standalone UI.")] = 7860,
) -> None:
    """Launch the Gradio UI standalone (dev mode)."""
    try:
        from graphrag_service.ui.app import create_ui_asgi_app  # noqa: PLC0415
    except ImportError:
        typer.secho("gradio is not installed. Run: uv sync --extra ui", fg=typer.colors.RED)
        raise typer.Exit(code=1) from None
    import uvicorn  # noqa: PLC0415

    uvicorn.run(create_ui_asgi_app(), host="127.0.0.1", port=port)


@app.command()
def ingest(
    path: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True)],
    semantic: Annotated[
        bool, typer.Option(help="Cut chunks at embedding-distance breakpoints (slower).")
    ] = False,
) -> None:
    """Ingest a document (txt/md/pdf/audio/video) into the graph."""
    from graphrag_service.ingestion.chunking import ChunkingConfig  # noqa: PLC0415
    from graphrag_service.ingestion.pipeline import ingest_path  # noqa: PLC0415
    from graphrag_service.observability.tracing import flush_observability  # noqa: PLC0415

    result = ingest_path(path, config=ChunkingConfig(semantic=semantic))
    summary = (
        f"ingested {result.source} ({result.kind}) → doc {result.doc_id}: "
        f"{result.chunks} chunks, {result.entities} entities, {result.relations} relations"
    )
    if result.segments:
        summary += f", {result.segments} transcript segments"
    typer.echo(summary)
    flush_observability()


@app.command()
def eval(
    dataset: Annotated[
        Path | None, typer.Option(help="Golden dataset (jsonl: question/expected_source).")
    ] = None,
    k: Annotated[int, typer.Option(help="Context blocks per case.")] = 6,
    threshold: Annotated[float, typer.Option(help="Minimum pass rate.")] = 0.8,
    ingest_corpus: Annotated[bool, typer.Option(help="Ingest the bundled corpus first.")] = True,
    with_answer: Annotated[
        bool | None, typer.Option(help="Also run answers + LLM judge (needs model credentials).")
    ] = None,
) -> None:
    """Run the golden-set evals; exits 1 below threshold (regression gate)."""
    from graphrag_service.evals.runner import (  # noqa: PLC0415
        DEFAULT_DATASET,
        ensure_corpus_ingested,
        run_evals,
    )

    if ingest_corpus:
        ensure_corpus_ingested()
    report = run_evals(dataset or DEFAULT_DATASET, k=k, with_answer=with_answer)
    for result in report.results:
        mark = "✓" if result.hit else "✗"
        typer.echo(f"{mark} {result.question}")
        typer.echo(f"    expected {result.expected_source} — got {result.retrieved_sources[:3]}")
        if result.answer is not None:
            grounded = "—" if result.grounded is None else ("✓" if result.grounded else "✗")
            typer.echo(f"    judge {grounded}: {result.judge_reason}")
    typer.secho(f"retrieval pass rate: {report.retrieval_pass_rate:.0%}", fg=typer.colors.CYAN)
    if report.grounding_pass_rate is not None:
        typer.secho(f"grounding pass rate: {report.grounding_pass_rate:.0%}", fg=typer.colors.CYAN)
    if not report.passed(threshold):
        typer.secho(f"FAIL: below threshold {threshold:.0%}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    typer.secho("PASS", fg=typer.colors.GREEN)


@app.command()
def reembed(
    batch_size: Annotated[int, typer.Option(help="Chunks per embedding batch.")] = 64,
) -> None:
    """Re-embed all chunks with the current embedding backend (after a model switch)."""
    from graphrag_service.ingestion.embeddings import reembed_all  # noqa: PLC0415
    from graphrag_service.observability.tracing import flush_observability  # noqa: PLC0415

    count = reembed_all(batch_size)
    typer.echo(f"re-embedded {count} chunks")
    flush_observability()


@resolve_app.command("propose")
def resolve_propose(
    threshold: Annotated[float, typer.Option(help="Name-similarity threshold (0-1).")] = 0.92,
) -> None:
    """Scan for near-duplicate entities and create pending merge proposals."""
    from graphrag_service.ingestion.resolution import propose_merges  # noqa: PLC0415

    result = propose_merges(threshold=threshold)
    typer.echo(
        f"{result['proposals']} new proposals ({result['existing']} already pending) "
        f"from {result['groups']} duplicate groups"
    )
    typer.echo("review with: graphrag resolve list → approve/reject")


@resolve_app.command("list")
def resolve_list() -> None:
    """List pending merge proposals."""
    from graphrag_service.ingestion.resolution import list_pending_proposals  # noqa: PLC0415

    proposals = list_pending_proposals()
    if not proposals:
        typer.echo("no pending proposals")
        return
    for proposal in proposals:
        typer.echo(f"{proposal['id']}  keep={proposal['keepId']}  merge={list(proposal['dupIds'])}")


@resolve_app.command("approve")
def resolve_approve(
    proposal_id: Annotated[str, typer.Argument()],
) -> None:
    """Merge the proposed group (human approval, ADR-0015)."""
    from graphrag_service.ingestion.resolution import approve_proposal  # noqa: PLC0415

    result = approve_proposal(proposal_id)
    if result is None:
        typer.secho("proposal not found or not pending", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    typer.echo(f"approved: merged {result['merged']} entities")


@resolve_app.command("reject")
def resolve_reject(
    proposal_id: Annotated[str, typer.Argument()],
) -> None:
    """Reject a pending merge proposal."""
    from graphrag_service.ingestion.resolution import reject_proposal  # noqa: PLC0415

    if not reject_proposal(proposal_id):
        typer.secho("proposal not found or not pending", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    typer.echo("rejected")


@resolve_app.command("apply-all")
def resolve_apply_all() -> None:
    """Auto-approve every pending proposal (no human review)."""
    from graphrag_service.ingestion.resolution import apply_all_pending  # noqa: PLC0415

    typer.echo(f"approved and merged {apply_all_pending()} proposals")


@app.command()
def conflicts(
    resolve_id: Annotated[
        str | None, typer.Option("--resolve", help="Mark this conflict resolved.")
    ] = None,
) -> None:
    """List open version conflicts (or resolve one with --resolve)."""
    from graphrag_service.graph.repositories import versioning as vrepo  # noqa: PLC0415

    if resolve_id:
        if vrepo.resolve_conflict(resolve_id):
            typer.echo(f"resolved {resolve_id}")
        else:
            typer.secho("conflict not found", fg=typer.colors.RED, err=True)
            raise typer.Exit(code=1)
        return
    rows = vrepo.list_open_conflicts()
    if not rows:
        typer.echo("no open conflicts")
        return
    for row in rows:
        typer.echo(f"{row['id']}  [{row['type']}]  {row['detail']}")


@app.command()
def communities(
    min_size: Annotated[int, typer.Option(help="Skip communities smaller than this.")] = 2,
) -> None:
    """Detect communities (GDS Leiden) and write LLM summaries (ADR-0014)."""
    from graphrag_service.ingestion.communities import build_communities  # noqa: PLC0415
    from graphrag_service.observability.tracing import flush_observability  # noqa: PLC0415

    result = build_communities(min_size=min_size)
    typer.echo(
        f"communities detected: {result['communities']}, summaries written: {result['summaries']}"
    )
    flush_observability()


@app.command()
def version() -> None:
    """Print the service version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
