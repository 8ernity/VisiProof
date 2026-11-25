"""Health and Liveness endpoints."""

import os
from fastapi import APIRouter
from pydantic import BaseModel
from services.api.config import settings
from packages.benchmark.evaluator import DEFAULT_MODEL_IDS

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str
    version: str
    app_env: str
    supported_families: list[str]
    providers: list[dict]


@router.get("/health", response_model=HealthResponse)
@router.get("/api/v1/health", response_model=HealthResponse)
async def get_health():
    """Liveness check without exposing credentials or internal secrets."""
    return HealthResponse(
        status="ok",
        version="2.0.0",
        app_env=settings.app_env,
        supported_families=["manufacturing_defects", "charts", "gauges", "synthetic_charts", "combined"],
        providers=[{"provider_id": provider_id,
                    "configured": provider_id == "mock" or bool(os.environ.get(f"{provider_id.upper()}_API_KEY", "").strip()),
                    "configuration_source": "built_in" if provider_id == "mock" else "environment"
                        if os.environ.get(f"{provider_id.upper()}_API_KEY", "").strip() else "not_configured",
                    "default_model_id": model_id} for provider_id, model_id in DEFAULT_MODEL_IDS.items()],
    )
