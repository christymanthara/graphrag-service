"""Health endpoints: liveness and readiness."""

from fastapi import APIRouter, Response

from graphrag_service.graph.driver import get_async_driver

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness: process is up, no dependencies checked."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(response: Response) -> dict[str, str]:
    """Readiness: the Neo4j connection is usable."""
    try:
        await get_async_driver().verify_connectivity()
    except Exception:  # noqa: BLE001 — any failure means "not ready"
        response.status_code = 503
        return {"status": "unavailable", "reason": "neo4j"}
    return {"status": "ready"}
