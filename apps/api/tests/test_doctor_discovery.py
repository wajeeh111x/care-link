from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_session
from app.main import create_app
from app.models import DoctorProfile, User, UserRole, VerificationStatus

pytestmark = pytest.mark.integration


@pytest.fixture
def discovery_client(registration_engine):
    ids = []
    with Session(registration_engine) as session:
        records = [
            (
                "Alice Synthetic",
                "Cardiology",
                "Synthetic City",
                "female",
                100,
                12,
                ["online"],
                True,
                VerificationStatus.VERIFIED,
            ),
            (
                "Bob Synthetic",
                "Neurology",
                "Synthetic City",
                "male",
                200,
                5,
                ["in-person"],
                True,
                VerificationStatus.VERIFIED,
            ),
            (
                "Pending Synthetic",
                "Cardiology",
                "Synthetic City",
                "female",
                50,
                20,
                ["online"],
                True,
                VerificationStatus.PENDING,
            ),
            (
                "Rejected Synthetic",
                "Cardiology",
                "Other City",
                "female",
                50,
                20,
                ["online"],
                True,
                VerificationStatus.REJECTED,
            ),
            (
                "Inactive Synthetic",
                "Cardiology",
                "Synthetic City",
                "female",
                50,
                20,
                ["online"],
                False,
                VerificationStatus.VERIFIED,
            ),
        ]
        for name, specialty, city, gender, fee, experience, types, active, status in records:
            user_id = uuid4()
            ids.append(user_id)
            user = User(
                id=user_id,
                email=f"discovery-{user_id}@example.com",
                password_hash="synthetic",
                role=UserRole.DOCTOR,
                is_active=active,
            )
            user.doctor_profile = DoctorProfile(
                full_name=name,
                specialization=specialty,
                city=city,
                gender=gender,
                fee=Decimal(fee),
                experience_years=experience,
                consultation_types=types,
                license_no=f"SYNTH-{user_id}",
                status=status,
                qualifications="private qualification",
                clinic="private clinic",
            )
            session.add(user)
        session.commit()
    app = create_app(Settings(_env_file=None, app_env="test"))

    def test_session():
        with Session(registration_engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as client:
        yield client, ids, registration_engine
    with Session(registration_engine) as session:
        session.execute(delete(User).where(User.id.in_(ids)))
        session.commit()


def test_directory_visibility_and_private_fields(discovery_client):
    client, _, _ = discovery_client
    response = client.get("/api/v1/doctors")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    names = [item["full_name"] for item in body["items"]]
    assert names == ["Alice Synthetic", "Bob Synthetic"]
    assert "license_no" not in body["items"][0]
    assert "user_id" in body["items"][0]


def test_combined_filters_and_pagination(discovery_client):
    client, _, _ = discovery_client
    response = client.get(
        "/api/v1/doctors",
        params={
            "q": "alice",
            "specialization": "cardiology",
            "city": "synthetic city",
            "gender": "FEMALE",
            "min_fee": "50",
            "max_fee": "150",
            "min_experience": 10,
            "consultation_type": "online",
            "page": 1,
            "page_size": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert len(response.json()["items"]) == 1


def test_specialty_counts_match_verified_directory(discovery_client):
    client, _, _ = discovery_client
    categories = {
        item["slug"]: item["verified_doctor_count"]
        for item in client.get("/api/v1/specialties").json()
    }
    assert categories["cardiology"] == 1
    assert categories["neurology"] == 1
    assert client.get("/api/v1/doctors", params={"specialty": "cardiology"}).json()["total"] == 1
    assert client.get("/api/v1/doctors", params={"specialty": "dermatology"}).json()["total"] == 0


def test_other_specialty_includes_null_blank_and_unrecognized_values(discovery_client):
    client, _, engine = discovery_client
    ids = []
    values = [None, "", "   ", "Sleep medicine"]
    with Session(engine) as session:
        for index, specialization in enumerate(values):
            user_id = uuid4()
            ids.append(user_id)
            user = User(
                id=user_id,
                email=f"other-{user_id}@example.com",
                password_hash="synthetic",
                role=UserRole.DOCTOR,
                is_active=True,
            )
            user.doctor_profile = DoctorProfile(
                full_name=f"Other Synthetic {index}",
                specialization=specialization,
                license_no=f"OTHER-{user_id}",
                status=VerificationStatus.VERIFIED,
                consultation_types=["online"],
            )
            session.add(user)
        session.commit()
    try:
        categories = {
            item["slug"]: item["verified_doctor_count"]
            for item in client.get("/api/v1/specialties").json()
        }
        results = client.get("/api/v1/doctors", params={"specialty": "other"}).json()
        assert categories["other"] == 4
        assert results["total"] == 4
    finally:
        with Session(engine) as session:
            session.execute(delete(User).where(User.id.in_(ids)))
            session.commit()


def test_public_profile_and_unavailable_404(discovery_client):
    client, ids, _ = discovery_client
    response = client.get(f"/api/v1/doctors/{ids[0]}")
    assert response.status_code == 200
    assert response.json()["specialization"] == "Cardiology"
    assert "license_no" not in response.json()
    assert client.get(f"/api/v1/doctors/{ids[2]}").status_code == 404
    assert client.get(f"/api/v1/doctors/{uuid4()}").status_code == 404


@pytest.mark.parametrize(
    "query",
    [
        {"page": 0},
        {"page_size": 101},
        {"min_fee": -1},
        {"consultation_type": "invalid"},
        {"q": ""},
    ],
)
def test_directory_validation(discovery_client, query):
    assert discovery_client[0].get("/api/v1/doctors", params=query).status_code == 422


def test_profile_patch_cors_preflight(discovery_client):
    response = discovery_client[0].options(
        "/api/v1/doctors/me",
        headers={
            "Origin": "http://localhost:4321",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert response.status_code == 200
    assert "PATCH" in response.headers["access-control-allow-methods"]
