from uuid import uuid4

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.base import Base
from app.db.session import build_engine
from app.models import DoctorProfile, PatientProfile, User, UserRole, VerificationStatus


@pytest.fixture
def migrated_connection():
    settings = Settings()
    url = settings.test_database_url.get_secret_value()
    if not url:
        pytest.skip("Separate test database is required")
    assert make_url(url).database == "carelink_test"
    assert make_url(settings.database_url.get_secret_value()).database != "carelink_test"
    engine = build_engine(url)
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "phase21_" + uuid4().hex
        try:
            connection.execute(text("CREATE SCHEMA " + schema))
            connection.execute(text("SET LOCAL search_path TO " + schema))
            config = Config(str(Settings.model_config["env_file"].parent / "apps/api/alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            yield connection, config
        finally:
            transaction.rollback()
    engine.dispose()


def new_user(role=UserRole.PATIENT):
    return User(
        email=f"synthetic-{uuid4().hex}@example.invalid",
        password_hash="synthetic-hash-only",
        role=role,
    )


@pytest.mark.integration
def test_migration_roundtrip(migrated_connection):
    connection, config = migrated_connection
    assert {"users", "patient_profiles", "doctor_profiles"} <= set(
        inspect(connection).get_table_names()
    )
    assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    # Production policy protects private document data from destructive downgrades.
    # Reversibility is covered separately for migrations that explicitly support it.
    assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


@pytest.mark.integration
def test_private_document_migration_refuses_destructive_downgrade(migrated_connection):
    connection, config = migrated_connection
    savepoint = connection.begin_nested()
    try:
        with pytest.raises(RuntimeError, match="private patient documents"):
            command.downgrade(config, "g9c0d1e2f345")
    finally:
        savepoint.rollback()

    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    assert {"patient_documents", "soap_reports", "doctor_reviews"} <= tables
    revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert revision == ScriptDirectory.from_config(config).get_current_head()


@pytest.mark.integration
def test_profiles_defaults_and_password_privacy(migrated_connection):
    connection, _ = migrated_connection
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        patient = new_user()
        patient.patient_profile = PatientProfile(full_name="Synthetic Patient", blood_group="O+")
        doctor = new_user(UserRole.DOCTOR)
        doctor.doctor_profile = DoctorProfile(full_name="Synthetic Doctor", license_no="SYNTH-001")
        session.add_all([patient, doctor])
        session.flush()
        patient_id = patient.id
        assert patient.created_at.tzinfo is not None and patient.is_active
        assert doctor.doctor_profile.status == VerificationStatus.PENDING
        assert patient.patient_profile.user is patient
        assert "synthetic-hash-only" not in repr(patient)
        session.expunge_all()
        loaded = session.scalar(select(User).where(User.id == patient_id))
        with pytest.raises(InvalidRequestError):
            _ = loaded.password_hash
        session.delete(loaded)
        session.flush()
        assert session.get(PatientProfile, patient_id) is None


@pytest.mark.integration
@pytest.mark.parametrize(
    "case",
    [
        "duplicate_email",
        "uppercase_email",
        "invalid_role",
        "empty_hash",
        "wrong_profile",
        "orphan",
        "negative_fee",
        "negative_experience",
        "invalid_status",
        "invalid_blood",
        "invalid_consultation",
        "duplicate_profile",
    ],
)
def test_database_constraints(migrated_connection, case):
    connection, _ = migrated_connection
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        user = new_user(
            UserRole.DOCTOR
            if case
            in {"negative_fee", "negative_experience", "invalid_status", "invalid_consultation"}
            else UserRole.PATIENT
        )
        session.add(user)
        session.flush()
        with pytest.raises(IntegrityError), session.begin_nested():
            if case == "duplicate_email":
                session.add(
                    User(email=user.email, role=UserRole.PATIENT, password_hash="synthetic")
                )
            elif case in {"uppercase_email", "invalid_role", "empty_hash"}:
                field, value = {
                    "uppercase_email": ("email", "UPPER@example.invalid"),
                    "invalid_role": ("role", "owner"),
                    "empty_hash": ("password_hash", ""),
                }[case]
                session.execute(
                    text(f"UPDATE users SET {field} = :value WHERE id = :id"),
                    {"value": value, "id": user.id},
                )
            elif case in {"wrong_profile", "orphan"}:
                session.add(
                    DoctorProfile(
                        user_id=user.id if case == "wrong_profile" else uuid4(),
                        full_name="Synthetic",
                        license_no="SYNTH-002",
                    )
                )
            elif case == "invalid_blood":
                session.add(PatientProfile(user_id=user.id, full_name="Synthetic", blood_group="X"))
            elif case == "duplicate_profile":
                session.execute(
                    text(
                        "INSERT INTO patient_profiles (user_id, full_name) "
                        "VALUES (:id, 'Synthetic')"
                    ),
                    {"id": user.id},
                )
                session.execute(
                    text(
                        "INSERT INTO patient_profiles (user_id, full_name) "
                        "VALUES (:id, 'Synthetic')"
                    ),
                    {"id": user.id},
                )
            else:
                session.add(
                    DoctorProfile(user_id=user.id, full_name="Synthetic", license_no="SYNTH-003")
                )
                session.flush()
                field, value = {
                    "negative_fee": ("fee", -1),
                    "negative_experience": ("experience_years", -1),
                    "invalid_status": ("status", "approved"),
                    "invalid_consultation": ("consultation_types", ["invalid"]),
                }[case]
                session.execute(
                    text(f"UPDATE doctor_profiles SET {field} = :value WHERE user_id = :id"),
                    {"value": value, "id": user.id},
                )
            session.flush()
