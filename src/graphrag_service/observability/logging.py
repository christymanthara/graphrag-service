"""Structured logging via structlog.

JSON logs in non-local environments, pretty console output locally. Correlation
ids (request id) are bound via ``structlog.contextvars`` and merged into every
log line.
"""

import logging
import sys

import structlog

from graphrag_service.config import Settings


def configure_logging(settings: Settings) -> None:
    """Configure structlog + stdlib logging. Call once at process start."""
    is_local = settings.app.env == "local"
    level = getattr(logging, settings.app.log_level.upper(), logging.INFO)

    renderer: structlog.typing.Processor = (
        structlog.dev.ConsoleRenderer() if is_local else structlog.processors.JSONRenderer()
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(sys.stderr),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(level=level, format="%(message)s", stream=sys.stderr)
    # Quiet down noisy third-party loggers in production.
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(name: str) -> structlog.typing.FilteringBoundLogger:
    """Return a bound structlog logger."""
    return structlog.get_logger(name)
