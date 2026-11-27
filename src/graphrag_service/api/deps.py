"""FastAPI dependencies."""

from fastapi import Depends

from graphrag_service.config import Settings, get_settings


def get_app_settings(settings: Settings = Depends(get_settings)) -> Settings:  # noqa: B008
    """Expose the aggregate settings object to route handlers."""
    return settings
