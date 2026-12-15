from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import build_engine
from app.models import (
    Appointment,
    AppointmentStatus,
    ConsultationHistory,
    ConsultationType,
    DoctorProfile,
    MedicalHistoryAuditEvent,
    MedicalHistoryItem,
    PatientProfile,
    User,
    UserRole,
)
from app.models.medical_history import MedicalHistoryKind, MedicalHistoryProvenance

pytestmark = pytest.mark.integration


def _seed_people(session: Session, count: int = 1) -> tuple[list[User], list[User]]:
    patients = [
        User(email=f"{uuid4()}@example.test", password_hash="synthetic", role=UserRole.PATIENT)
        for _ in range(count)
    ]
    doctors = [
        User(email=f"{uuid4()}@example.test", password_hash="synthetic", role=UserRole.DOCTOR)
        for _ in range(count)
    ]
    session.add_all(patients + doctors)
    session.flush()
    session.add_all(
        [PatientProfile(user_id=user.id, full_name="Synthetic Patient") for user in patients]
        + [
            DoctorProfile(user_id=user.id, full_name="Synthetic Doctor", license_no=f"L-{user.id}")
            for user in doctors
        ]
    )
    session.flush()
    return patients, doctors


def _history_item(patient_id, actor_id, **overrides) -> MedicalHistoryItem:
    values = {
        "patient_id": patient_id,
        "recorded_by": actor_id,
        "kind": MedicalHistoryKind.CONDITION,
        "name": "Synthetic condition",
        "details": {"status": "active", "note": "Synthetic test record"},
        "provenance": MedicalHistoryProvenance.CLINICIAN_DOCUMENTED,
    }
    values.update(overrides)
    return MedicalHistoryItem(**values)


def test_history_relationships_metadata_and_patient_isolation(registration_engine):
    with Session(registration_engine) as session, session.begin():
        patients, doctors = _seed_people(session, count=2)
        first = _history_item(patients[0].id, doctors[0].id)
        second = _history_item(patients[1].id, patients[1].id, name="Synthetic allergy")
        session.add_all([first, second])
        session.flush()

        assert first.patient.user_id == patients[0].id
        assert first.author.id == doctors[0].id
        assert first.provenance == "clinician_documented"
        assert first.created_at.tzinfo is not None
        assert first.updated_at.tzinfo is not None
        first_patient_items = session.scalars(
            select(MedicalHistoryItem).where(MedicalHistoryItem.patient_id == patients[0].id)
        ).all()
        assert [item.id for item in first_patient_items] == [first.id]
        assert second.patient.user_id == patients[1].id


def test_allergy_and_current_previous_medication_records(registration_engine):
    with Session(registration_engine) as session, session.begin():
        patients, doctors = _seed_people(session)
        allergy = _history_item(
            patients[0].id,
            patients[0].id,
            kind=MedicalHistoryKind.ALLERGY,
            name="Synthetic penicillin allergy",
            severity="severe",
            reaction="Synthetic rash",
            provenance=MedicalHistoryProvenance.PATIENT_REPORTED,
        )
        current = _history_item(
            patients[0].id,
            doctors[0].id,
            kind=MedicalHistoryKind.MEDICATION,
            name="Synthetic current medication",
            medication_status="current",
            dosage="10 mg",
            frequency="once daily",
            start_date=date.today(),
        )
        previous = _history_item(
            patients[0].id,
            doctors[0].id,
            kind=MedicalHistoryKind.MEDICATION,
            name="Synthetic previous medication",
            medication_status="previous",
            dosage="5 mg",
            frequency="twice daily",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 10),
        )
        surgery = _history_item(
            patients[0].id,
            doctors[0].id,
            kind=MedicalHistoryKind.SURGERY,
            name="Synthetic prior procedure",
            details={"year": 2021, "facility": "Synthetic facility"},
        )
        session.add_all([allergy, current, previous, surgery])
        session.flush()
        assert allergy.severity == "severe" and allergy.reaction == "Synthetic rash"
        assert {current.medication_status, previous.medication_status} == {"current", "previous"}
        assert surgery.details["year"] == 2021


@pytest.mark.parametrize(
    "overrides",
    [
        {"name": "  "},
        {"kind": "unknown"},
        {"provenance": "unknown"},
        {"start_date": date(2025, 2, 1), "end_date": date(2025, 1, 1)},
        {"kind": MedicalHistoryKind.ALLERGY, "severity": "severe", "reaction": None},
        {
            "kind": MedicalHistoryKind.ALLERGY,
            "severity": "impossible",
            "reaction": "Synthetic reaction",
        },
        {
            "kind": MedicalHistoryKind.MEDICATION,
            "medication_status": "current",
            "dosage": "10 mg",
            "frequency": None,
        },
        {
            "kind": MedicalHistoryKind.MEDICATION,
            "medication_status": "discontinued",
            "dosage": "10 mg",
            "frequency": "daily",
        },
    ],
)
def test_history_database_constraints_reject_invalid_values(registration_engine, overrides):
    with Session(registration_engine) as session:
        patients, doctors = _seed_people(session)
        session.commit()
        session.add(_history_item(patients[0].id, doctors[0].id, **overrides))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_audit_snapshots_and_restrict_delete_preserve_history(registration_engine):
    with Session(registration_engine) as session:
        patients, doctors = _seed_people(session)
        item = _history_item(patients[0].id, patients[0].id)
        session.add(item)
        session.flush()
        audit = MedicalHistoryAuditEvent(
            history_item_id=item.id,
            actor_id=doctors[0].id,
            event_type="created",
            after_state={"kind": "condition", "name": item.name},
        )
        session.add(audit)
        session.commit()
        assert audit.history_item.id == item.id
        assert audit.actor.id == doctors[0].id

        session.delete(item)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
        assert session.get(MedicalHistoryItem, item.id) is not None


def test_consultation_history_is_linked_to_matching_appointment(registration_engine):
    with Session(registration_engine) as session, session.begin():
        patients, doctors = _seed_people(session)
        start = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)
        appointment = Appointment(
            patient_id=patients[0].id,
            doctor_id=doctors[0].id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
            duration_minutes=30,
            scheduling_timezone="UTC",
            status=AppointmentStatus.COMPLETED,
            consultation_type=ConsultationType.ONLINE,
        )
        session.add(appointment)
        session.flush()
        visit = ConsultationHistory(
            appointment_id=appointment.id,
            patient_id=patients[0].id,
            doctor_id=doctors[0].id,
            consulted_at=start + timedelta(minutes=30),
            reason_for_visit="Synthetic reason",
            summary="Synthetic visit summary",
            recorded_by=doctors[0].id,
            provenance="clinician_documented",
        )
        session.add(visit)
        session.flush()
        assert appointment.consultation_history.id == visit.id
        assert visit.appointment.id == appointment.id
        assert visit.patient.user_id == patients[0].id
        assert visit.doctor.user_id == doctors[0].id
        assert visit.consulted_at.tzinfo is not None


def test_consultation_history_rejects_mismatched_patient_doctor(registration_engine):
    with Session(registration_engine) as session:
        patients, doctors = _seed_people(session, count=2)
        start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
        appointment = Appointment(
            patient_id=patients[0].id,
            doctor_id=doctors[0].id,
            start_at=start,
            end_at=start + timedelta(minutes=30),
            duration_minutes=30,
            scheduling_timezone="UTC",
            consultation_type=ConsultationType.ONLINE,
        )
        session.add(appointment)
        session.commit()
        session.add(
            ConsultationHistory(
                appointment_id=appointment.id,
                patient_id=patients[1].id,
                doctor_id=doctors[0].id,
                consulted_at=start,
                reason_for_visit="Synthetic reason",
                recorded_by=doctors[0].id,
                provenance="appointment",
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


@pytest.mark.integration
def test_medical_history_migration_upgrades_from_appointment_head():
    settings = Settings()
    test_url = settings.test_database_url.get_secret_value()
    assert test_url and make_url(test_url).database == "carelink_test"
    assert make_url(settings.database_url.get_secret_value()).database != "carelink_test"
    engine = build_engine(test_url)
    schema = "phase51_" + uuid4().hex
    config_path = Settings.model_config["env_file"].parent / "apps/api/alembic.ini"
    try:
        with engine.begin() as connection:
            assert connection.connection.driver_connection.pgconn.ssl_in_use
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
            config = Config(str(config_path))
            config.attributes["connection"] = connection
            command.upgrade(config, "e7a8b9c0d123")
            before = connection.execute(
                text("SELECT to_regclass(:name)"), {"name": f"{schema}.medical_history_items"}
            ).scalar_one()
            assert before is None

            command.upgrade(config, "head")
            after = connection.execute(
                text("SELECT to_regclass(:name)"), {"name": f"{schema}.medical_history_items"}
            ).scalar_one()
            assert after is not None
            audit = connection.execute(
                text("SELECT to_regclass(:name)"),
                {"name": f"{schema}.medical_history_audit_events"},
            ).scalar_one()
            consultations = connection.execute(
                text("SELECT to_regclass(:name)"),
                {"name": f"{schema}.consultation_history"},
            ).scalar_one()
            assert audit is not None and consultations is not None
            documents = connection.execute(
                text("SELECT to_regclass(:name)"),
                {"name": f"{schema}.patient_documents"},
            ).scalar_one()
            assert documents is not None
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert revision == ScriptDirectory.from_config(config).get_current_head()
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        engine.dispose()
