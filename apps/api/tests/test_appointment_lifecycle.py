from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from test_appointment_booking import booking_context as booking_context
from test_appointment_booking import slot

from app.core.tokens import create_access_token
from app.models import Appointment, AppointmentStatusEvent, DoctorProfile, User, UserRole

pytestmark = pytest.mark.integration


@pytest.fixture
def lifecycle(booking_context):
    client, patient, doctor, engine, settings = booking_context

    def seed(status="requested", timing="future"):
        start = (
            slot()
            if timing == "future"
            else datetime.now(UTC) - timedelta(minutes=5 if timing == "current" else 60)
        )
        with Session(engine) as db:
            item = Appointment(
                patient_id=patient,
                doctor_id=doctor,
                start_at=start,
                end_at=start + timedelta(minutes=30),
                duration_minutes=30,
                scheduling_timezone="UTC",
                consultation_type="online",
                status=status,
            )
            db.add(item)
            db.commit()
            return item.id

    def request(identity, appointment, action):
        with TestClient(client.app) as other:
            return other.post(
                f"/api/v1/appointments/{appointment}/{action}",
                headers={"Authorization": "Bearer " + create_access_token(identity, settings)},
                json={"reason": "Synthetic schedule change"},
            )

    return seed, request, patient, doctor, engine, settings


@pytest.mark.parametrize(
    "state,action,timing,target",
    [
        ("requested", "confirm", "future", "confirmed"),
        ("confirmed", "start", "current", "in_progress"),
        ("in_progress", "complete", "current", "completed"),
        ("confirmed", "no-show", "past", "no_show"),
    ],
)
def test_permitted_transitions_and_audit(lifecycle, state, action, timing, target):
    seed, request, _, doctor, engine, settings = lifecycle
    aid = seed(state, timing)
    assert request(doctor, aid, action).status_code == 200
    with Session(engine) as db:
        item = db.get(Appointment, aid)
        events = db.scalars(
            select(AppointmentStatusEvent).where(AppointmentStatusEvent.appointment_id == aid)
        ).all()
        assert item.status == target and len(events) == 1
        assert (events[0].from_status, events[0].to_status, events[0].actor_id) == (
            state,
            target,
            doctor,
        )
        assert events[0].created_at.tzinfo is not None


@pytest.mark.parametrize(
    "state,action,timing",
    [
        ("requested", "complete", "current"),
        ("requested", "start", "current"),
        ("confirmed", "start", "future"),
        ("confirmed", "no-show", "future"),
        ("completed", "cancel", "past"),
        ("cancelled", "confirm", "past"),
        ("no_show", "start", "past"),
    ],
)
def test_forbidden_transitions_leave_no_audit(lifecycle, state, action, timing):
    seed, request, _, doctor, engine, settings = lifecycle
    aid = seed(state, timing)
    assert request(doctor, aid, action).status_code == 409
    with Session(engine) as db:
        assert db.get(Appointment, aid).status == state
        assert not db.scalars(
            select(AppointmentStatusEvent).where(AppointmentStatusEvent.appointment_id == aid)
        ).all()


@pytest.mark.parametrize("role", ["patient", "doctor"])
def test_cancellation_metadata_and_rebooking(lifecycle, booking_context, role):
    seed, request, patient, doctor, engine, _ = lifecycle
    aid = seed()
    actor = patient if role == "patient" else doctor
    assert request(actor, aid, "cancel").status_code == 200
    with Session(engine) as db:
        item = db.get(Appointment, aid)
        assert item.cancelled_by == actor and item.cancelled_at is not None
        assert item.cancellation_reason == "Synthetic schedule change"
    client = booking_context[0]
    assert (
        client.post(
            "/api/v1/appointments",
            json={
                "doctor_id": str(doctor),
                "start_at": slot().isoformat(),
                "duration_minutes": 30,
                "consultation_type": "online",
            },
        ).status_code
        == 201
    )


@pytest.mark.parametrize("case", ["patient", "unrelated", "admin", "inactive", "pending"])
def test_authorization(lifecycle, case):
    seed, request, patient, doctor, engine, _ = lifecycle
    aid = seed()
    actor = doctor
    with Session(engine) as db:
        if case == "patient":
            actor = patient
        elif case in ("unrelated", "admin"):
            actor = uuid4()
            db.add(
                User(
                    id=actor,
                    email=f"{actor}@example.test",
                    password_hash="synthetic",
                    role=UserRole.ADMIN if case == "admin" else UserRole.PATIENT,
                )
            )
        elif case == "inactive":
            db.get(User, doctor).is_active = False
        else:
            db.get(DoctorProfile, doctor).status = "pending"
        db.commit()
    assert request(actor, aid, "confirm").status_code == (401 if case == "inactive" else 403)


def test_concurrent_conflicting_updates(lifecycle):
    seed, request, _, doctor, engine, settings = lifecycle
    aid = seed()
    barrier = Barrier(2, timeout=10)

    def attempt(_):
        barrier.wait()
        return request(doctor, aid, "confirm").status_code

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(attempt, i) for i in range(2)]
        assert sorted(f.result(timeout=30) for f in futures) == [200, 409]
    with Session(engine) as db:
        assert db.get(Appointment, aid).status == "confirmed"
        assert (
            len(
                db.scalars(
                    select(AppointmentStatusEvent).where(
                        AppointmentStatusEvent.appointment_id == aid
                    )
                ).all()
            )
            == 1
        )


def test_database_failure_rolls_back_transition(lifecycle, monkeypatch):
    seed, request, _, doctor, engine, settings = lifecycle
    aid = seed()
    original_commit = Session.commit

    def fail_once(session):
        monkeypatch.setattr(Session, "commit", original_commit)
        raise OperationalError("synthetic database failure", {}, Exception("synthetic"))

    monkeypatch.setattr(Session, "commit", fail_once)
    app = __import__("app.main", fromlist=["create_app"]).create_app(settings)
    from app.db.session import get_session

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = session
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(
            f"/api/v1/appointments/{aid}/confirm",
            headers={"Authorization": "Bearer " + create_access_token(doctor, settings)},
        )
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    with Session(engine) as db:
        assert db.get(Appointment, aid).status == "requested"
        assert not db.scalars(
            select(AppointmentStatusEvent).where(AppointmentStatusEvent.appointment_id == aid)
        ).all()
    assert request(doctor, aid, "confirm").status_code == 200


def test_unrelated_verified_doctor_cannot_transition(lifecycle):
    seed, request, _, doctor, engine, _ = lifecycle
    aid = seed()
    other = uuid4()
    with Session(engine) as db:
        user = User(
            id=other,
            email=f"other-doctor-{other}@example.test",
            password_hash="synthetic",
            role=UserRole.DOCTOR,
        )
        user.doctor_profile = DoctorProfile(
            full_name="Other Synthetic Doctor", license_no=f"LIC-{other}", status="verified"
        )
        db.add(user)
        db.commit()
    assert request(other, aid, "confirm").status_code == 404
    with Session(engine) as db:
        assert db.get(Appointment, aid).status == "requested"
        assert not db.scalars(
            select(AppointmentStatusEvent).where(AppointmentStatusEvent.appointment_id == aid)
        ).all()
