"""Tests for Qdrant readiness and configuration."""

from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_qdrant_invalid_url():
    with pytest.raises(ValidationError):
        Settings(qdrant_url="http://example.com")


def test_qdrant_invalid_timeout():
    with pytest.raises(ValidationError):
        Settings(qdrant_timeout=0)


def test_qdrant_not_configured():
    settings = Settings(
        database_url="",
        qdrant_url="",
        qdrant_api_key="",
    )

    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/vector/ready")

    assert response.status_code == 503


def test_qdrant_ready():
    settings = Settings(database_url="")
    mock_client = Mock()

    with patch(
        "app.main.build_qdrant_client",
        return_value=mock_client,
    ):
        with TestClient(create_app(settings)) as client:
            response = client.get("/api/v1/vector/ready")

    assert response.status_code == 200
    assert response.json()["vector_database"] == "connected"
    mock_client.get_collections.assert_called_once()
    mock_client.close.assert_called_once()


def test_qdrant_unavailable():
    settings = Settings(database_url="")
    mock_client = Mock()
    mock_client.get_collections.side_effect = RuntimeError("Connection failed")

    with patch(
        "app.main.build_qdrant_client",
        return_value=mock_client,
    ):
        with TestClient(create_app(settings)) as client:
            response = client.get("/api/v1/vector/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Vector database unavailable"}
