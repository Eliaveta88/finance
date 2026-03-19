"""Common v1 endpoints."""

from fastapi import APIRouter

from src.routers.v1.common.schemas import HealthResponse, ReadyResponse

common_router = APIRouter(tags=["common"])


@common_router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Liveness probe for service health monitoring.",
)
async def health() -> HealthResponse:
    """Check service health status."""
    return HealthResponse(status="ok", service="finance")


@common_router.get(
    "/ready",
    response_model=ReadyResponse,
    summary="Readiness check",
    description="Readiness probe for deployment orchestration.",
)
async def ready() -> ReadyResponse:
    """Check service readiness."""
    return ReadyResponse(status="ready", service="finance")
