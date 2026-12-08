from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import create_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import (
    Appointment,
    AvailabilityException,
    DoctorAvailability,
    DoctorProfile,
    PatientProfile,
    User,
    UserRole,
    VerificationStatus,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def booking_context(registration_engine):
    settings = Settings(
        _env_file=None,
        app_env="test",
        jwt_secret_key="synthetic-booking-secret-key-32-bytes!!",
        cors_origins=["http://localhost:4321"],
    )
    patient_id, doctor_id = uuid4(), uuid4()
    with Session(registration_engine) as db:
        patient = User(
            id=patient_id,
            email=f"p-{patient_id}@example.com",
            password_hash="x",
            role=UserRole.PATIENT,
        )
        patient.patient_profile = PatientProfile(full_name="Synthetic Patient")
        doctor = User(
            id=doctor_id,
            email=f"d-{doctor_id}@example.com",
            password_hash="x",
            role=UserRole.DOCTOR,
        )
        doctor.doctor_profile = DoctorProfile(
            full_name="Synthetic Doctor",
            license_no=f"L-{doctor_id}",
            status=VerificationStatus.VERIFIED,
            consultation_types=["online"],
        )
        db.add_all([patient, doctor])
        db.commit()
        db.add(
            DoctorAvailability(
                doctor_id=doctor_id,
                weekday=(datetime.now(UTC).weekday() + 2) % 7,
                start_time=time(0),
                end_time=time(23, 59),
                scheduling_timezone="UTC",
                slot_duration_minutes=30,
            )
        )
        db.commit()
    app = create_app(settings)

    def session():
        with Session(registration_engine) as db:
            yield db

    app.dependency_overrides[get_session] = session
    with TestClient(
        app, base_url="https://testserver", headers={"Origin": "http://localhost:4321"}
    ) as client:
        client.headers["Authorization"] = "Bearer " + create_access_token(patient_id, settings)
        yield client, patient_id, doctor_id, registration_engine, settings


def slot():
    return (datetime.now(UTC) + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)


def test_successful_booking_and_privacy(booking_context):
    client, patient_id, doctor_id, *_ = booking_context
    response = client.post(
        "/api/v1/appointments",
        json={
            "doctor_id": str(doctor_id),
            "start_at": slot().isoformat(),
            "consultation_type": "online",
            "duration_minutes": 30,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["patient_id"] == str(patient_id)
    assert "password_hash" not in body
    assert client.get("/api/v1/appointments").status_code == 200


def test_past_and_duplicate_booking_conflict(booking_context):
    client, _, doctor_id, *_ = booking_context
    payload = {
        "doctor_id": str(doctor_id),
        "start_at": slot().isoformat(),
        "consultation_type": "online",
        "duration_minutes": 30,
    }
    assert (
        client.post(
            "/api/v1/appointments", json={**payload, "start_at": "2020-01-01T00:00:00Z"}
        ).status_code
        == 409
    )
    assert client.post("/api/v1/appointments", json=payload).status_code == 201
    assert client.post("/api/v1/appointments", json=payload).status_code == 409


def test_concurrent_same_slot_one_wins(booking_context):
    client, _, doctor_id, *_ = booking_context
    payload = {
        "doctor_id": str(doctor_id),
        "start_at": slot().isoformat(),
        "consultation_type": "online",
        "duration_minutes": 30,
    }

    def attempt(_):
        with TestClient(
            client.app, base_url="https://testserver", headers=dict(client.headers)
        ) as c:
            return c.post("/api/v1/appointments", json=payload).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))
    assert sorted(results) == [201, 409]


def test_role_cannot_book(booking_context):
    client, _, doctor_id, _, settings = booking_context
    client.headers["Authorization"] = "Bearer " + create_access_token(uuid4(), settings)
    assert client.post(
        "/api/v1/appointments",
        json={
            "doctor_id": str(doctor_id),
            "start_at": slot().isoformat(),
            "consultation_type": "online",
            "duration_minutes": 30,
        },
    ).status_code in (401, 403)


def test_blocked_unavailable_and_unverified_inactive(booking_context):
    client, _, doctor_id, engine, _ = booking_context
    date_slot = slot()
    payload = {
        "doctor_id": str(doctor_id),
        "start_at": date_slot.isoformat(),
        "consultation_type": "online",
        "duration_minutes": 30,
    }
    with Session(engine) as db:
        db.add(
            AvailabilityException(
                doctor_id=doctor_id,
                start_at=date_slot,
                end_at=date_slot + timedelta(minutes=30),
                scheduling_timezone="UTC",
                is_available=False,
            )
        )
        db.commit()
    assert client.post("/api/v1/appointments", json=payload).status_code == 409
    assert (
        client.post("/api/v1/appointments", json={**payload, "duration_minutes": 60}).status_code
        == 409
    )
    with Session(engine) as db:
        db.execute(
            update(DoctorProfile).where(DoctorProfile.user_id == doctor_id).values(status="pending")
        )
        db.commit()
    assert client.post("/api/v1/appointments", json=payload).status_code == 404


def test_inactive_verified_doctor_rejected(booking_context):
    client, _, doctor_id, engine, _ = booking_context
    with Session(engine) as db:
        db.execute(update(User).where(User.id == doctor_id).values(is_active=False))
        db.commit()
    response = client.post(
        "/api/v1/appointments",
        json={
            "doctor_id": str(doctor_id),
            "start_at": slot().isoformat(),
            "consultation_type": "online",
            "duration_minutes": 30,
        },
    )
    assert response.status_code == 404


def test_ownership_filter_pagination_and_response(booking_context):
    client, patient_id, doctor_id, engine, settings = booking_context
    payload = {
        "doctor_id": str(doctor_id),
        "start_at": slot().isoformat(),
        "consultation_type": "online",
        "duration_minutes": 30,
    }
    created = client.post("/api/v1/appointments", json=payload).json()
    assert client.get(f"/api/v1/appointments/{created['id']}").status_code == 200
    other_id = uuid4()
    with Session(engine) as db:
        other_user = User(
            id=other_id,
            email=f"other-{other_id}@example.com",
            password_hash="x",
            role=UserRole.PATIENT,
        )
        other_user.patient_profile = PatientProfile(full_name="Synthetic Other")
        db.add(other_user)
        db.commit()
    other = TestClient(
        client.app,
        base_url="https://testserver",
        headers={
            "Origin": "http://localhost:4321",
            "Authorization": "Bearer " + create_access_token(other_id, settings),
        },
    )
    assert other.get(f"/api/v1/appointments/{created['id']}").status_code == 404
    response = client.get("/api/v1/appointments?page=1&page_size=1&status=requested")
    assert response.status_code == 200 and response.json()["total"] == 1
    assert "password_hash" not in str(response.json())


def test_concurrent_same_patient_different_doctors(booking_context):
    client, patient_id, _, engine, settings = booking_context
    doctor_id = uuid4()
    with Session(engine) as db:
        u = User(
            id=doctor_id,
            email=f"d-{doctor_id}@example.com",
            password_hash="x",
            role=UserRole.DOCTOR,
        )
        u.doctor_profile = DoctorProfile(
            full_name="Synthetic Other",
            license_no=f"L-{doctor_id}",
            status=VerificationStatus.VERIFIED,
            consultation_types=["online"],
        )
        db.add(u)
        db.flush()
        db.add(
            DoctorAvailability(
                doctor_id=doctor_id,
                weekday=(datetime.now(UTC).weekday() + 2) % 7,
                start_time=time(0),
                end_time=time(23, 59),
                scheduling_timezone="UTC",
                slot_duration_minutes=30,
            )
        )
        db.commit()
    barrier = Barrier(2, timeout=10)

    def post(doc):
        c = TestClient(
            client.app,
            base_url="https://testserver",
            headers={
                "Origin": "http://localhost:4321",
                "Authorization": "Bearer " + create_access_token(patient_id, settings),
            },
        )
        barrier.wait()
        return c.post(
            "/api/v1/appointments",
            json={
                "doctor_id": str(doc),
                "start_at": slot().isoformat(),
                "consultation_type": "online",
                "duration_minutes": 30,
            },
        ).status_code

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(post, [booking_context[2], doctor_id]))
    assert results.count(201) == 1 and results.count(409) == 1


def test_doctor_ownership(booking_context):
    client, _, doctor_id, _, settings = booking_context
    created = client.post(
        "/api/v1/appointments",
        json={
            "doctor_id": str(doctor_id),
            "start_at": slot().isoformat(),
            "consultation_type": "online",
            "duration_minutes": 30,
        },
    ).json()
    client.headers["Authorization"] = "Bearer " + create_access_token(doctor_id, settings)
    assert client.get(f"/api/v1/appointments/{created['id']}").status_code == 200


def test_concurrent_availability_change(booking_context):
    client, _, doctor_id, engine, _ = booking_context
    with Session(engine) as db:
        availability_id = db.scalar(
            select(DoctorAvailability.id).where(DoctorAvailability.doctor_id == doctor_id)
        )
    barrier = Barrier(2)

    def book():
        with TestClient(
            client.app, base_url="https://testserver", headers=dict(client.headers)
        ) as c:
            barrier.wait()
            return c.post(
                "/api/v1/appointments",
                json={
                    "doctor_id": str(doctor_id),
                    "start_at": slot().isoformat(),
                    "consultation_type": "online",
                    "duration_minutes": 30,
                },
            ).status_code

    def change():
        with Session(engine) as db:
            item = db.get(DoctorAvailability, availability_id)
            barrier.wait()
            item.is_active = False
            db.commit()

    with ThreadPoolExecutor(2) as pool:
        booking = pool.submit(book)
        modification = pool.submit(change)
        code = booking.result()
        modification.result()
    with Session(engine) as db:
        stored = db.scalar(select(Appointment).where(Appointment.doctor_id == doctor_id))
        current = db.get(DoctorAvailability, availability_id)
        assert (code == 201 and stored is not None) or (code == 409 and stored is None)
        assert current.is_active is False


def test_database_conflict_rolls_back_and_next_booking_succeeds(booking_context):
    client, _, doctor_id, engine, _ = booking_context
    start = slot()
    payload = {
        "doctor_id": str(doctor_id),
        "start_at": start.isoformat(),
        "consultation_type": "online",
        "duration_minutes": 30,
    }
    first = client.post("/api/v1/appointments", json=payload)
    assert first.status_code == 201
    conflicting = client.post(
        "/api/v1/appointments",
        json={**payload, "start_at": (start + timedelta(minutes=1)).isoformat()},
    )
    assert conflicting.status_code == 409
    with Session(engine) as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(Appointment)
                .where(Appointment.doctor_id == doctor_id)
            )
            == 1
        )
    later = client.post(
        "/api/v1/appointments",
        json={**payload, "start_at": (start + timedelta(hours=1)).isoformat()},
    )
    assert later.status_code == 201
