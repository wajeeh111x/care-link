from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.passwords import verify_password
from app.db.session import get_session
from app.main import create_app
from app.models import DoctorProfile, PatientProfile, User, VerificationStatus

PASSWORD = "Synthetic passphrase 123!"


def payload(role="patient"):
    profile = {"full_name": "Synthetic Person"}
    if role == "doctor":
        profile["license_no"] = "SYNTH-REG-001"
    return {
        "email": f"synthetic-{uuid4().hex}@example.com",
        "password": PASSWORD,
        "role": role,
        "profile": profile,
    }


@pytest.fixture
def validation_client(client):
    # No persistence dependency needed to prove request rejection.
    client.app.dependency_overrides[get_session] = lambda: None
    yield client
    client.app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "change",
    [
        {"role": "admin"},
        {"role": "owner"},
        {"role": PASSWORD},
        {"is_active": True},
        {"id": str(uuid4())},
        {"password_hash": "injected-hash"},
        {"email": "invalid"},
        {"password": "short"},
        {"password": "x" * 129},
        {"password": " " * 15},
        {"password": "synthetic-null-\x00-password"},
        {"password": None},
        {"profile": {}},
        {"profile": {"full_name": "   "}},
        {"profile": {"full_name": "x" * 201}},
        {"profile": {"full_name": "Synthetic", "user_role": "admin"}},
        {"profile": {"full_name": "Synthetic", "blood_group": "X"}},
        {"profile": {"full_name": "Synthetic", "dob": "2999-01-01"}},
        {"role": "doctor", "profile": {"full_name": "Synthetic"}},
        {"role": "doctor", "profile": {"full_name": "Synthetic", "license_no": " "}},
        {
            "role": "doctor",
            "profile": {"full_name": "Synthetic", "license_no": "SYNTH", "status": "verified"},
        },
        {
            "role": "doctor",
            "profile": {"full_name": "Synthetic", "license_no": "SYNTH", "rating_avg": 5},
        },
        {
            "role": "doctor",
            "profile": {"full_name": "Synthetic", "license_no": "SYNTH", "fee": -1},
        },
    ],
)
def test_invalid_registration_is_private(validation_client, change, caplog):
    data = payload()
    data.update(change)
    response = validation_client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid registration data"}
    assert PASSWORD not in response.text + caplog.text
    assert "injected-hash" not in response.text + caplog.text


def test_malformed_json_is_private(validation_client):
    response = validation_client.post(
        "/api/v1/auth/register",
        content='{"password": "' + PASSWORD,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert PASSWORD not in response.text


def test_post_cors_is_restricted(client):
    headers = {
        "Origin": "http://localhost:4321",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "Content-Type",
    }

    # Trusted origin: allow credentialed requests.
    response = client.options(
        "/api/v1/auth/register",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:4321"
    assert response.headers["access-control-allow-credentials"] == "true"

    # Untrusted origin: reject cross-origin access.
    headers["Origin"] = "https://untrusted.example"

    response = client.options(
        "/api/v1/auth/register",
        headers=headers,
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_missing_database_is_private(client):
    response = client.post("/api/v1/auth/register", json=payload())
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


@pytest.fixture
def registration_client(registration_engine):
    app = create_app(Settings(_env_file=None, app_env="test"))

    def test_session():
        with Session(registration_engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as client:
        yield client


@pytest.mark.integration
@pytest.mark.parametrize("role", ["patient", "doctor"])
def test_registration_success(registration_client, registration_engine, role, caplog):
    data = payload(role)
    data["email"] = "  " + data["email"].upper() + "  "
    response = registration_client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 201
    result = response.json()
    assert set(result) == {"id", "email", "role", "is_active", "created_at", "verification_status"}
    assert result["email"] == data["email"].strip().lower()
    assert result["role"] == role and result["is_active"]
    assert result["verification_status"] == ("pending" if role == "doctor" else None)
    with Session(registration_engine) as session:
        user_id = UUID(result["id"])
        encoded = session.scalar(select(User.password_hash).where(User.id == user_id))
        assert verify_password(PASSWORD, encoded)
        profile_class = PatientProfile if role == "patient" else DoctorProfile
        profile = session.get(profile_class, user_id)
        assert profile.full_name == "Synthetic Person"
        if role == "doctor":
            assert profile.status == VerificationStatus.PENDING
        assert encoded not in response.text + caplog.text
    assert PASSWORD not in response.text + caplog.text


@pytest.mark.integration
def test_normalized_duplicate(registration_client):
    data = payload()
    assert registration_client.post("/api/v1/auth/register", json=data).status_code == 201
    data["email"] = " " + data["email"].upper() + " "
    response = registration_client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}


@pytest.mark.integration
def test_concurrent_duplicate(registration_client, registration_engine):
    data = payload()
    barrier = Barrier(2, timeout=15)

    def synchronize(mapper, connection, target):
        barrier.wait()

    event.listen(User, "before_insert", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(
                    lambda _: registration_client.post("/api/v1/auth/register", json=data), range(2)
                )
            )
    finally:
        event.remove(User, "before_insert", synchronize)
    assert sorted(response.status_code for response in responses) == [201, 409]
    with Session(registration_engine) as session:
        assert (
            session.scalar(
                select(func.count()).select_from(User).where(User.email == data["email"])
            )
            == 1
        )
        assert (
            session.scalar(
                select(func.count())
                .select_from(PatientProfile)
                .join(User)
                .where(User.email == data["email"])
            )
            == 1
        )


@pytest.mark.integration
def test_profile_failure_rolls_back_user(registration_client, registration_engine, caplog):
    data = payload()

    def fail_profile(mapper, connection, target):
        target.full_name = ""  # Actual PostgreSQL CHECK violation after the user insert.

    event.listen(PatientProfile, "before_insert", fail_profile)
    try:
        response = registration_client.post("/api/v1/auth/register", json=data)
    finally:
        event.remove(PatientProfile, "before_insert", fail_profile)
    assert response.status_code == 503
    assert response.json() == {"detail": "Registration unavailable"}
    assert PASSWORD not in response.text + caplog.text
    assert "$argon2" not in response.text + caplog.text
    with Session(registration_engine) as session:
        assert session.scalar(select(User.id).where(User.email == data["email"])) is None
    # Same email can be retried: failed transaction left no account behind.
    assert registration_client.post("/api/v1/auth/register", json=data).status_code == 201
