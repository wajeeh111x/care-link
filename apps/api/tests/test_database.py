from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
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
