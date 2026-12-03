"""Process liveness only; no external dependency checks."""

from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Check API liveness")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
