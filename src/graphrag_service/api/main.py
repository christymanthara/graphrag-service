"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from graphrag_service import __version__
from graphrag_service.api.middleware import RequestIdMiddleware
from graphrag_service.api.routes import documents, health, query, search
from graphrag_service.config import get_settings
from graphrag_service.graph.driver import close_async_driver, close_sync_driver, get_async_driver
from graphrag_service.observability.logging import configure_logging, get_logger
from graphrag_service.observability.tracing import flush_observability

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Boot: verify graph connectivity. Shutdown: close drivers, flush traces."""
    settings = get_settings()
    driver = get_async_driver(settings)
    await driver.verify_connectivity()
    logger.info("startup_complete", env=settings.app.env, neo4j=settings.neo4j.uri)
    yield
    await close_async_driver()
    close_sync_driver()
    flush_observability()
    logger.info("shutdown_complete")


def _mount_gradio_ui(app: FastAPI) -> None:
    """Mount the Gradio demo at /ui when the ``ui`` extra is installed."""
    try:
        from gradio import mount_gradio_app  # noqa: PLC0415

        from graphrag_service.ui.app import build_demo  # noqa: PLC0415
    except ImportError:
        logger.warning("gradio_not_installed_ui_disabled", hint="uv sync --extra ui")
        return
    mount_gradio_app(app, build_demo(), path="/ui")
    logger.info("gradio_ui_mounted", path="/ui")


def create_app() -> FastAPI:
    """Build the FastAPI app: middleware, routes, optional Gradio UI."""
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(title="graphrag-service", version=__version__, lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health.router)
    app.include_router(query.router, prefix="/v1")
    app.include_router(search.router, prefix="/v1")
    app.include_router(documents.router, prefix="/v1")
    _mount_gradio_ui(app)
    return app
