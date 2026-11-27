"""Neo4j driver management.

One driver per process, per sync/async flavor. Drivers are lazily created and
must be closed on shutdown (see the API lifespan and CLI exit paths).
"""

from typing import cast

from neo4j import AsyncDriver, AsyncGraphDatabase, Driver, GraphDatabase

from graphrag_service.config import Settings, get_settings

_sync_driver: Driver | None = None
_async_driver: AsyncDriver | None = None


def get_sync_driver(settings: Settings | None = None) -> Driver:
    """Return the process-wide sync driver, creating it on first use."""
    global _sync_driver
    if _sync_driver is None:
        s = settings or get_settings()
        _sync_driver = GraphDatabase.driver(s.neo4j.uri, auth=(s.neo4j.username, s.neo4j.password))
    return _sync_driver


def get_async_driver(settings: Settings | None = None) -> AsyncDriver:
    """Return the process-wide async driver, creating it on first use."""
    global _async_driver
    if _async_driver is None:
        s = settings or get_settings()
        _async_driver = AsyncGraphDatabase.driver(
            s.neo4j.uri, auth=(s.neo4j.username, s.neo4j.password)
        )
    return _async_driver


def close_sync_driver() -> None:
    """Close the sync driver if it exists."""
    global _sync_driver
    if _sync_driver is not None:
        _sync_driver.close()
        _sync_driver = None


async def close_async_driver() -> None:
    """Close the async driver if it exists."""
    global _async_driver
    if _async_driver is not None:
        await _async_driver.close()
        _async_driver = None


def default_database(settings: Settings | None = None) -> str:
    """Convenience accessor for the configured database name."""
    return cast(str, (settings or get_settings()).neo4j.database)
