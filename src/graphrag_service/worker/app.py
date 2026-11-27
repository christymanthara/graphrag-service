"""ARQ worker settings (phase 4 stub).

The worker runs the same ingestion pipeline as the CLI/API (single path into
the graph) and links Langfuse traces back to the API request that enqueued
each job via the callback handler's ``trace_context``.
"""

functions: list[object] = []


class WorkerSettings:
    """ARQ configuration. Task functions are registered in phase 4."""

    functions = functions
    # redis_settings: configured via GRAPHRAG_REDIS_URL when phase 4 lands.
