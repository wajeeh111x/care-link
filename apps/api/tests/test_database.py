import logging
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.diagnostics import redact_database_diagnostic
from app.db.session import build_engine, get_session
from app.main import create_app


def test_readiness_without_config():
    with TestClient(create_app(Settings(_env_file=None, database_url=""))) as client:
        assert client.get("/api/v1/ready").status_code == 503
        assert client.get("/api/v1/health").status_code == 200


@pytest.mark.parametrize("fails", [False, True])
def test_readiness_response(fails):
    app = create_app(Settings(_env_file=None, database_url=""))
    session = MagicMock()
    if fails:
        session.execute.side_effect = OperationalError("secret", {}, Exception("password"))
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
    assert response.status_code == (503 if fails else 200)
    assert response.json() == ({"detail": "Database unavailable"} if fails else {"status": "ready"})


def test_reject_other_database():
    with pytest.raises(ValueError):
        build_engine("sqlite://")


def test_session_rolls_back_and_closes():
    request = MagicMock()
    session = request.app.state.session_factory.return_value.__enter__.return_value
    dependency = get_session(request)
    assert next(dependency) is session
    with pytest.raises(RuntimeError):
        dependency.throw(RuntimeError("failure"))
    session.rollback.assert_called_once()
    request.app.state.session_factory.return_value.__exit__.assert_called_once()


def test_database_diagnostic_redaction_masks_connection_urls_and_secret_fields():
    diagnostic = (
        "connect failed postgresql+psycopg://synthetic_user:synthetic_password@"
        "db.example.test/carelink?sslmode=require password='another-synthetic-secret'"
    )

    safe = redact_database_diagnostic(diagnostic)

    assert "synthetic_password" not in safe
    assert "another-synthetic-secret" not in safe
    assert "postgresql+psycopg://" not in safe
    assert "[REDACTED DATABASE URL]" in safe
    assert "password='[REDACTED]'" in safe


def test_database_diagnostic_redaction_masks_psycopg_parameter_mapping():
    diagnostic = (
        "OperationalError: params={'host': 'db.example.test', "
        "'user': 'synthetic_user', 'password': 'synthetic_psycopg_password', "
        "'sslmode': 'require'}"
    )

    safe = redact_database_diagnostic(diagnostic)

    assert "synthetic_psycopg_password" not in safe
    assert "'password': '[REDACTED]'" in safe


def test_database_exception_response_and_logs_do_not_include_connection_credentials(caplog):
    app = create_app(Settings(_env_file=None, database_url=""))
    database_url = "postgresql+psycopg://synthetic_user:synthetic_password@db.example.test/carelink"

    def fail_with_driver_error():
        raise OperationalError(
            f"connection failed: {database_url}",
            {},
            Exception("password=synthetic_driver_secret"),
        )

    app.add_api_route("/test/database-error", fail_with_driver_error)
    with caplog.at_level(logging.ERROR, logger="carelink.database"):
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get("/test/database-error")

    diagnostic = response.text + caplog.text
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "synthetic_password" not in diagnostic
    assert "synthetic_driver_secret" not in diagnostic
    assert "postgresql+psycopg://" not in diagnostic
    assert "Database request failed (OperationalError)" in caplog.text
