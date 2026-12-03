"""Vector database readiness endpoint."""

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(tags=["Infrastructure"])


@router.get("/vector/ready")
def vector_readiness(request: Request):
    client = request.app.state.qdrant_client

    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Vector database unavailable",
        )

    try:
        client.get_collections()
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Vector database unavailable",
        ) from None

    return {
        "status": "ready",
        "vector_database": "connected",
    }
