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
    answer = answer_question(q)
    typer.echo(answer)
    if tracing_active():
        flush_observability()
        typer.echo("(trace sent to Langfuse)")
    else:
        typer.echo("(Langfuse disabled or keys missing — trace skipped)")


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
def version() -> None:
    """Print the service version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
