from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import create_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import DoctorProfile, User, UserRole, VerificationStatus

pytestmark = pytest.mark.integration


@pytest.fixture
def doctor_client(registration_engine):
    settings = Settings(
        _env_file=None,
        app_env="test",
        jwt_secret_key="synthetic-test-secret-key-with-32-bytes!!",
        cors_origins=["http://localhost:4321"],
    )
    user_id = uuid4()
    email = f"doctor-profile-{user_id}@example.com"
    with Session(registration_engine) as session:
        user = User(
            id=user_id,
            email=email,
            password_hash="synthetic-test-hash",
            role=UserRole.DOCTOR,
        )
        user.doctor_profile = DoctorProfile(full_name="Synthetic Doctor", license_no="SYNTH-001")
        session.add(user)
        session.commit()
    app = create_app(settings)

    def test_session():
        with Session(registration_engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Origin": "http://localhost:4321"},
    ) as client:
        client.headers["Authorization"] = "Bearer " + create_access_token(user_id, settings)
        yield client, user_id, registration_engine, settings
    with Session(registration_engine) as session:
        session.execute(update(User).where(User.id == user_id).values(is_active=False))
        session.commit()


def test_pending_doctor_can_read_and_update_own_profile(doctor_client):
    client, user_id, engine, _ = doctor_client
    response = client.get("/api/v1/doctors/me")
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    response = client.patch(
        "/api/v1/doctors/me",
        json={
            "full_name": "Updated Synthetic Doctor",
            "specialization": "Cardiology",
            "qualifications": "Synthetic MBBS",
            "experience_years": 8,
            "city": "Synthetic City",
            "gender": "unspecified",
            "fee": "25.00",
            "consultation_types": ["online", "in-person"],
            "clinic": "Synthetic Clinic",
            "bio": "Synthetic biography",
        },
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Synthetic Doctor"
    assert response.json()["specialization"] == "Cardiology"
    assert response.json()["status"] == "pending"
    with Session(engine) as session:
        profile = session.get(DoctorProfile, user_id)
        assert profile.specialization == "Cardiology"


def test_static_me_routes_precede_public_uuid_route(doctor_client):
    client = doctor_client[0]
    assert client.get("/api/v1/doctors/me").status_code == 200
    assert client.patch("/api/v1/doctors/me", json={"bio": None}).status_code == 200
    assert client.get(f"/api/v1/doctors/{doctor_client[1]}").status_code == 404


def test_specialty_change_reopens_verified_profile_for_admin_review(doctor_client):
    client, user_id, engine, _ = doctor_client
    with Session(engine) as session:
        session.get(DoctorProfile, user_id).status = VerificationStatus.VERIFIED
        session.commit()
    response = client.patch("/api/v1/doctors/me", json={"specialization": "Dermatology"})
    assert response.status_code == 200
    assert response.json()["specialization"] == "Dermatology"
    assert response.json()["status"] == "pending"


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "verified"},
        {"user_id": str(uuid4())},
        {"role": "admin"},
        {"rating_avg": 5},
        {"rating_count": 1},
        {"license_no": "CHANGED"},
        {"experience_years": -1},
        {"fee": -1},
        {"consultation_types": ["online", "online"]},
        {"consultation_types": ["invalid"]},
    ],
)
def test_protected_and_invalid_fields_rejected(doctor_client, payload):
    response = doctor_client[0].patch("/api/v1/doctors/me", json=payload)
    assert response.status_code == 422


def test_non_doctor_and_missing_auth_rejected(doctor_client):
    client, user_id, engine, settings = doctor_client
    client.headers.pop("Authorization")
    assert client.get("/api/v1/doctors/me").status_code == 401
    patient_id = uuid4()
    with Session(engine) as session:
        session.add(
            User(
                id=patient_id,
                email=f"patient-{patient_id}@example.com",
                password_hash="synthetic",
                role=UserRole.PATIENT,
            )
        )
        session.commit()
    client.headers["Authorization"] = "Bearer " + create_access_token(patient_id, settings)
    assert client.get("/api/v1/doctors/me").status_code == 403
