from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import create_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import User, UserRole
from app.routers import communication_settings
from app.routers.communication_settings import compress_avatar


def test_avatar_is_resized_and_reencoded_without_metadata():
    image = Image.new("RGB", (700, 400), "blue")
    raw = BytesIO()
    image.save(raw, "PNG")
    with Image.open(BytesIO(compress_avatar(raw.getvalue()))) as result:
        assert result.format == "JPEG"
        assert result.size == (320, 320)
        assert result.getexif() == {}


@pytest.mark.parametrize("payload", [b"", b"<svg></svg>", b"%PDF-1.7", b"\xff\xd8\xffjunk"])
def test_avatar_rejects_untrusted_formats(payload):
    with pytest.raises(HTTPException, match="valid JPEG") as error:
        compress_avatar(payload)
    assert error.value.status_code == 422


def test_communication_routes_require_authentication(client):
    # Supply a dependency without a live DB. None of these requests may reach it.
    client.app.dependency_overrides[get_session] = lambda: None
    for method, route in [
        ("GET", "/preferences"),
        ("PUT", "/preferences"),
        ("GET", "/reminders"),
        ("PUT", "/avatar"),
        ("DELETE", "/avatar"),
        ("GET", f"/avatars/{uuid4()}"),
    ]:
        assert client.request(method, "/api/v1/communication" + route, json={}).status_code == 401


def test_private_patient_avatar_requires_assignment(monkeypatch):
    patient = SimpleNamespace(id=uuid4(), role="patient", is_active=True, avatar_key="image.jpg")
    doctor = SimpleNamespace(id=uuid4(), role="doctor")
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=None)))
    storage = SimpleNamespace(read=lambda _: b"synthetic jpeg")
    monkeypatch.setattr(communication_settings, "private_storage", lambda _: storage)

    class SessionStub:
        def __init__(self, linked):
            self.linked = linked

        def get(self, *_):
            return patient

        def scalar(self, statement):
            if "doctor_profiles" in str(statement) and "appointments" not in str(statement):
                return SimpleNamespace(status="verified")
            return patient.id if self.linked else None

    with pytest.raises(HTTPException) as error:
        communication_settings.read_avatar(patient.id, request, doctor, SessionStub(False))
    assert error.value.status_code == 404
    response = communication_settings.read_avatar(patient.id, request, doctor, SessionStub(True))
    assert response.body == b"synthetic jpeg"
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.integration
def test_communication_migration(registration_engine):
    with registration_engine.connect() as connection:
        inspector = inspect(connection)
        columns = {item["name"] for item in inspector.get_columns("communication_settings")}
        assert {"avatar_key", "notification_preferences"} <= columns
        indexes = {item["name"] for item in inspector.get_indexes("call_history")}
        assert "ix_call_history_receiver_status_started" in indexes


@pytest.mark.integration
def test_profile_pictures_and_preferences_for_both_roles(registration_engine, tmp_path):
    settings = Settings(
        _env_file=None, app_env="test", data_mode="synthetic",
        jwt_secret_key="synthetic-communication-test-signing-key",
        private_storage_path=tmp_path,
    )
    app = create_app(settings)

    def database():
        with Session(registration_engine) as session:
            yield session

    app.dependency_overrides[get_session] = database
    users = [(uuid4(), UserRole.PATIENT), (uuid4(), UserRole.DOCTOR)]
    with Session(registration_engine) as session:
        session.add_all(
            User(id=user_id, role=role, email=f"{user_id}@example.test", password_hash="synthetic")
            for user_id, role in users
        )
        session.commit()
    raw = BytesIO()
    Image.new("RGB", (50, 50), "blue").save(raw, "PNG")
    with TestClient(app) as client:
        root = "/api/v1/communication"
        for user_id, _ in users:
            client.headers["Authorization"] = "Bearer " + create_access_token(user_id, settings)
            assert client.put(root + "/avatar", content=raw.getvalue()).status_code == 204
            assert client.get(root + f"/avatars/{user_id}").headers["content-type"] == "image/jpeg"
            response = client.put(root + "/preferences", json={"do_not_disturb": True})
            assert response.status_code == 200
            assert client.get(root + "/preferences").json()["do_not_disturb"] is True
            assert client.delete(root + "/avatar").status_code == 204
            assert client.get(root + f"/avatars/{user_id}").status_code == 404
