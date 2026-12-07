from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import create_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import DoctorProfile, DoctorVerificationDecision, User, UserRole, VerificationStatus

pytestmark = pytest.mark.integration


@pytest.fixture
def admin_clients(registration_engine):
    settings = Settings(
        _env_file=None,
        app_env="test",
        jwt_secret_key="synthetic-admin-secret-key-32-bytes!!",
        cors_origins=["http://localhost:4321"],
    )
    admin_id, doctor_id = uuid4(), uuid4()
    with Session(registration_engine) as session:
        admin = User(
            id=admin_id,
            email=f"admin-{admin_id}@example.com",
            password_hash="synthetic",
            role=UserRole.ADMIN,
        )
        doctor = User(
            id=doctor_id,
            email=f"doctor-{doctor_id}@example.com",
            password_hash="synthetic",
            role=UserRole.DOCTOR,
        )
        doctor.doctor_profile = DoctorProfile(
            full_name="Synthetic Doctor", license_no="SYNTH-ADMIN"
        )
        session.add_all([admin, doctor])
        session.commit()
    app = create_app(settings)

    def test_session():
        with Session(registration_engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(
        app, base_url="https://testserver", headers={"Origin": "http://localhost:4321"}
    ) as client:
        admin_client = TestClient(
            app, base_url="https://testserver", headers={"Origin": "http://localhost:4321"}
        )
        admin_client.headers["Authorization"] = "Bearer " + create_access_token(admin_id, settings)
        client.headers["Authorization"] = "Bearer " + create_access_token(doctor_id, settings)
        yield admin_client, client, doctor_id, registration_engine
        admin_client.close()
    with Session(registration_engine) as session:
        session.execute(
            delete(DoctorVerificationDecision).where(
                DoctorVerificationDecision.doctor_id == doctor_id
            )
        )
        session.query(User).filter(User.id.in_([admin_id, doctor_id])).delete(
            synchronize_session=False
        )
        session.commit()


def test_admin_list_filter_view_and_verify(admin_clients):
    admin, doctor, doctor_id, engine = admin_clients
    response = admin.get("/api/v1/admin/doctors?status=pending&page=1&page_size=10")
    assert response.status_code == 200 and response.json()["total"] >= 1
    assert admin.get(f"/api/v1/admin/doctors/{doctor_id}").status_code == 200
    response = admin.post(f"/api/v1/admin/doctors/{doctor_id}/verify", json={})
    assert response.status_code == 200 and response.json()["decision"] == "approved"
    with Session(engine) as session:
        profile = session.get(DoctorProfile, doctor_id)
        audit = session.scalar(
            select(DoctorVerificationDecision).where(
                DoctorVerificationDecision.doctor_id == doctor_id
            )
        )
        assert profile.status == VerificationStatus.VERIFIED
        assert audit.admin_id is not None and audit.decision.value == "approved"


def test_reject_requires_reason_and_transition_is_one_way(admin_clients):
    admin, _, doctor_id, _ = admin_clients
    response = admin.post(f"/api/v1/admin/doctors/{doctor_id}/reject", json={})
    assert response.status_code == 422
    response = admin.post(
        f"/api/v1/admin/doctors/{doctor_id}/reject", json={"reason": "Synthetic reason"}
    )
    assert response.status_code == 200
    assert admin.post(f"/api/v1/admin/doctors/{doctor_id}/verify", json={}).status_code == 409


def test_non_admin_cannot_verify(admin_clients):
    _, doctor, doctor_id, _ = admin_clients
    assert doctor.get("/api/v1/admin/doctors").status_code == 403
    assert doctor.post(f"/api/v1/admin/doctors/{doctor_id}/verify", json={}).status_code == 403


def test_unknown_and_protected_input_rejected(admin_clients):
    admin, _, doctor_id, _ = admin_clients
    response = admin.post(
        f"/api/v1/admin/doctors/{doctor_id}/verify",
        json={"status": "verified", "admin_id": str(uuid4())},
    )
    assert response.status_code == 422
