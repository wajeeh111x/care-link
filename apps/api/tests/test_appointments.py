from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def _seed_users(engine):
    patient_id, doctor_id = uuid4(), uuid4()
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO users (id,email,password_hash,role) VALUES (:id,:email,'x',:role)"),
            [
                {"id": patient_id, "email": f"{patient_id}@example.test", "role": "patient"},
                {"id": doctor_id, "email": f"{doctor_id}@example.test", "role": "doctor"},
            ],
        )
        conn.execute(
            text(
                "INSERT INTO patient_profiles (user_id,full_name) VALUES (:id,'Synthetic Patient')"
            ),
            {"id": patient_id},
        )
        conn.execute(
            text(
                "INSERT INTO doctor_profiles "
                "(user_id,full_name,license_no,status) "
                "VALUES (:id,'Synthetic Doctor','LIC-' || :id,'verified')"
            ),
            {"id": doctor_id},
        )
    return patient_id, doctor_id


def _insert(engine, patient_id, doctor_id, start):
    with engine.begin() as conn:
        conn.execute(
            text("""INSERT INTO appointments
                (patient_id,doctor_id,start_at,end_at,duration_minutes,scheduling_timezone,consultation_type)
                VALUES (:patient,:doctor,:start,:end,30,'UTC','online')"""),
            {
                "patient": patient_id,
                "doctor": doctor_id,
                "start": start,
                "end": start + timedelta(minutes=30),
            },
        )


@pytest.mark.integration
def test_appointment_schema_and_overlap_protection(registration_engine):
    patient_id, doctor_id = _seed_users(registration_engine)
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=2)
    _insert(registration_engine, patient_id, doctor_id, start)
    with pytest.raises(IntegrityError):
        _insert(registration_engine, patient_id, doctor_id, start + timedelta(minutes=10))
    with registration_engine.connect() as conn:
        names = conn.execute(
            text(
                "SELECT conname FROM pg_constraint "
                "WHERE conname = 'ex_appointments_doctor_active_overlap' LIMIT 1"
            )
        )
        assert names.scalar_one() == "ex_appointments_doctor_active_overlap"


@pytest.mark.integration
def test_concurrent_active_bookings_allow_only_one(registration_engine):
    patient_id, doctor_id = _seed_users(registration_engine)
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=3)

    def attempt():
        try:
            _insert(registration_engine, patient_id, doctor_id, start)
            return True
        except IntegrityError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sum(results) == 1
