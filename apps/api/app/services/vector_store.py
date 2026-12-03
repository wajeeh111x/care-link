"""Qdrant Cloud client management."""

from qdrant_client import QdrantClient

from app.core.config import Settings


def build_qdrant_client(
    settings: Settings,
) -> QdrantClient | None:
    api_key = settings.qdrant_api_key.get_secret_value()

    if not settings.qdrant_url or not api_key:
        return None

    return QdrantClient(
        url=settings.qdrant_url,
        api_key=api_key,
        timeout=settings.qdrant_timeout,
        prefer_grpc=False,
        check_compatibility=False,
    )
