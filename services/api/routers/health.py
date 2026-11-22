"""Health and Liveness endpoints."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    version: str
    app_env: str
    supported_families: list[str]


@router.get("/health", response_model=HealthResponse)
@router.get("/api/v1/health", response_model=HealthResponse)
async def get_health():
    """Liveness check without exposing credentials or internal secrets."""
    return HealthResponse(
        status="ok",
        version="2.0.0",
        app_env="production-ready",
        supported_families=["manufacturing_defects", "charts", "gauges", "synthetic_charts", "combined"],
    )
