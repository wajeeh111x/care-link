from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings


def test_environment_overrides_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        'APP_ENV=development\nCORS_ORIGINS=["http://localhost:5000"]\nOTHER_APP=value\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    settings = Settings(_env_file=env_file, data_mode="synthetic")
    assert settings.app_env == "test"
    assert settings.cors_origins == ["http://localhost:5000"]
    monkeypatch.setenv("CORS_ORIGINS", '["http://localhost:6000"]')
    assert Settings(_env_file=env_file).cors_origins == ["http://localhost:6000"]


@pytest.mark.parametrize("origin", ["*", "https://example.com/path", "ftp://example.com"])
def test_invalid_cors_origins(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=[origin])


def test_real_data_mode_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_mode="real")


@pytest.mark.parametrize(
    ("origin", "status"), [("http://localhost:4321", 200), ("https://untrusted.example", 400)]
)
def test_cors_preflight(client: TestClient, origin: str, status: int) -> None:
    response = client.options(
        "/api/v1/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == status
    if status == 200:
        assert response.headers["access-control-allow-origin"] == origin
    else:
        assert "access-control-allow-origin" not in response.headers


def test_cors_health_response(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:4321"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:4321"
    assert response.headers["access-control-allow-credentials"] == "true"
