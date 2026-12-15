from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.tokens import create_access_token
from app.db.session import get_session
from app.main import create_app
from app.models import (
    Appointment,
    AppointmentStatus,
    DoctorProfile,
    MedicalHistoryAuditEvent,
    MedicalHistoryItem,
    PatientDocument,
    PatientProfile,
    User,
    UserRole,
    VerificationStatus,
)

pytestmark = pytest.mark.integration


def _minimal_pdf() -> bytes:
    stream = b"BT /F1 12 Tf 20 150 Td (Synthetic health record) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    return bytes(output)


@pytest.fixture
def records_context(registration_engine, tmp_path):
    settings = Settings(
        _env_file=None,
        app_env="test",
        jwt_secret_key="synthetic-records-secret-key-at-least-32-bytes",
        cors_origins=["http://localhost:4321"],
        private_storage_path=tmp_path / "private-files",
        max_upload_size_bytes=1_048_576,
    )
    patient_id, other_patient_id = uuid4(), uuid4()
    doctor_id, other_doctor_id, pending_doctor_id, admin_id = (uuid4() for _ in range(4))
    with Session(registration_engine) as db:
        patient = User(
            id=patient_id,
            email=f"p-{patient_id}@example.test",
            password_hash="synthetic",
            role=UserRole.PATIENT,
        )
        patient.patient_profile = PatientProfile(full_name="Synthetic Patient One")
        other_patient = User(
            id=other_patient_id,
            email=f"p-{other_patient_id}@example.test",
            password_hash="synthetic",
            role=UserRole.PATIENT,
        )
        other_patient.patient_profile = PatientProfile(full_name="Synthetic Patient Two")
        doctor = User(
            id=doctor_id,
            email=f"d-{doctor_id}@example.test",
            password_hash="synthetic",
            role=UserRole.DOCTOR,
        )
        doctor.doctor_profile = DoctorProfile(
            full_name="Synthetic Doctor One",
            license_no=f"LIC-{doctor_id}",
            status=VerificationStatus.VERIFIED,
            consultation_types=["online"],
        )
        other_doctor = User(
            id=other_doctor_id,
            email=f"d-{other_doctor_id}@example.test",
            password_hash="synthetic",
            role=UserRole.DOCTOR,
        )
        other_doctor.doctor_profile = DoctorProfile(
            full_name="Synthetic Doctor Two",
            license_no=f"LIC-{other_doctor_id}",
            status=VerificationStatus.VERIFIED,
            consultation_types=["online"],
        )
        pending_doctor = User(
            id=pending_doctor_id,
            email=f"d-{pending_doctor_id}@example.test",
            password_hash="synthetic",
            role=UserRole.DOCTOR,
        )
        pending_doctor.doctor_profile = DoctorProfile(
            full_name="Synthetic Pending Doctor",
            license_no=f"LIC-{pending_doctor_id}",
            status=VerificationStatus.PENDING,
            consultation_types=["online"],
        )
        admin = User(
            id=admin_id,
            email=f"a-{admin_id}@example.test",
            password_hash="synthetic",
            role=UserRole.ADMIN,
        )
        db.add_all([patient, other_patient, doctor, other_doctor, pending_doctor, admin])
        db.flush()
        start = datetime.now(UTC).replace(microsecond=0) - timedelta(days=1)
        db.add(
            Appointment(
                patient_id=patient_id,
                doctor_id=doctor_id,
                start_at=start,
                end_at=start + timedelta(minutes=30),
                duration_minutes=30,
                scheduling_timezone="UTC",
                status=AppointmentStatus.COMPLETED,
                consultation_type="online",
            )
        )
        db.commit()

    app = create_app(settings)

    def test_session():
        with Session(registration_engine) as db:
            yield db

    app.dependency_overrides[get_session] = test_session
    with TestClient(
        app, base_url="https://testserver", headers={"Origin": "http://localhost:4321"}
    ) as client:
        yield {
            "client": client,
            "ids": {
                "patient": patient_id,
                "other_patient": other_patient_id,
                "doctor": doctor_id,
                "other_doctor": other_doctor_id,
                "pending_doctor": pending_doctor_id,
                "admin": admin_id,
            },
            "engine": registration_engine,
            "settings": settings,
            "storage": settings.private_storage_path,
        }


def as_user(context, user_id):
    context["client"].headers["Authorization"] = "Bearer " + create_access_token(
        user_id, context["settings"]
    )
    return context["client"]


def test_patient_history_crud_audit_and_archive_preserve_rows(records_context):
    client = as_user(records_context, records_context["ids"]["patient"])
    created = client.post(
        "/api/v1/patients/me/history",
        json={
            "kind": "allergy",
            "name": "Synthetic penicillin allergy",
            "severity": "severe",
            "reaction": "Synthetic rash",
        },
    )
    assert created.status_code == 201
    item = created.json()
    assert item["recorded_by"] == str(records_context["ids"]["patient"])
    assert item["provenance"] == "patient_reported"
    assert "password_hash" not in item

    edited = client.patch(
        f"/api/v1/patients/me/history/{item['id']}",
        json={"name": "Synthetic allergy updated", "severity": "moderate"},
    )
    assert edited.status_code == 200
    assert edited.json()["name"] == "Synthetic allergy updated"
    assert edited.json()["severity"] == "moderate"

    forbidden_fields = client.patch(
        f"/api/v1/patients/me/history/{item['id']}", json={"recorded_by": str(uuid4())}
    )
    assert forbidden_fields.status_code == 422
    assert client.delete(f"/api/v1/patients/me/history/{item['id']}").status_code == 204
    assert client.get("/api/v1/patients/me/history").json()["total"] == 0
    archived = client.get("/api/v1/patients/me/history?include_archived=true").json()
    assert archived["total"] == 1 and archived["items"][0]["archived_at"] is not None
    with Session(records_context["engine"]) as db:
        stored = db.get(MedicalHistoryItem, UUID(item["id"]))
        audit_count = db.scalar(
            select(func.count())
            .select_from(MedicalHistoryAuditEvent)
            .where(MedicalHistoryAuditEvent.history_item_id == UUID(item["id"]))
        )
        assert stored is not None and stored.archived_at is not None
        assert audit_count == 3


def test_history_validation_role_and_patient_isolation(records_context):
    ids = records_context["ids"]
    patient_client = as_user(records_context, ids["patient"])
    invalid = patient_client.post(
        "/api/v1/patients/me/history",
        json={"kind": "allergy", "name": "Synthetic allergy"},
    )
    assert invalid.status_code == 422
    invalid_medication = patient_client.post(
        "/api/v1/patients/me/history",
        json={"kind": "medication", "name": "Synthetic medication", "dosage": "5 mg"},
    )
    assert invalid_medication.status_code == 422
    item = patient_client.post(
        "/api/v1/patients/me/history",
        json={"kind": "condition", "name": "Synthetic condition"},
    ).json()
    assert item["id"]
    assert patient_client.get("/api/v1/patients/me/history").json()["total"] == 1

    patient_cannot_read_other_path = patient_client.get(
        f"/api/v1/patients/{ids['other_patient']}/history"
    )
    assert patient_cannot_read_other_path.status_code == 403
    admin_client = as_user(records_context, ids["admin"])
    assert admin_client.get("/api/v1/patients/me/history").status_code == 403
    assert admin_client.get("/api/v1/patients/me/timeline").status_code == 403


def test_doctor_history_requires_verified_linked_appointment(records_context):
    ids = records_context["ids"]
    patient_client = as_user(records_context, ids["patient"])
    patient_client.post(
        "/api/v1/patients/me/history",
        json={"kind": "condition", "name": "Synthetic condition"},
    )
    linked_doctor = as_user(records_context, ids["doctor"])
    result = linked_doctor.get(f"/api/v1/patients/{ids['patient']}/history")
    assert result.status_code == 200
    assert result.json()["total"] == 1

    unlinked_doctor = as_user(records_context, ids["other_doctor"])
    assert unlinked_doctor.get(f"/api/v1/patients/{ids['patient']}/history").status_code == 404
    pending_doctor = as_user(records_context, ids["pending_doctor"])
    assert pending_doctor.get(f"/api/v1/patients/{ids['patient']}/history").status_code == 403
    assert (
        linked_doctor.post(
            "/api/v1/patients/me/history",
            json={"kind": "condition", "name": "Synthetic unauthorized edit"},
        ).status_code
        == 403
    )


def test_consultation_history_creation_and_doctor_patient_access(records_context):
    ids = records_context["ids"]
    with Session(records_context["engine"]) as db:
        appointment = db.scalar(select(Appointment).where(Appointment.patient_id == ids["patient"]))
        assert appointment is not None
        appointment_id = appointment.id
    doctor = as_user(records_context, ids["doctor"])
    created = doctor.post(
        f"/api/v1/appointments/{appointment_id}/consultation",
        json={"reason_for_visit": "Synthetic follow-up", "summary": "Stable."},
    )
    assert created.status_code == 201
    patient = as_user(records_context, ids["patient"])
    assert patient.get("/api/v1/patients/me/consultations").json()["total"] == 1
    doctor = as_user(records_context, ids["doctor"])
    authorized = doctor.get(f"/api/v1/patients/{ids['patient']}/consultations")
    assert authorized.status_code == 200 and authorized.json()["total"] == 1
    unrelated = as_user(records_context, ids["other_doctor"])
    assert unrelated.get(f"/api/v1/patients/{ids['patient']}/consultations").status_code == 404
    doctor = as_user(records_context, ids["doctor"])
    duplicate = doctor.post(
        f"/api/v1/appointments/{appointment_id}/consultation",
        json={"reason_for_visit": "Duplicate"},
    )
    assert duplicate.status_code == 409


def test_private_pdf_upload_extraction_download_and_owner_checks(records_context):
    ids = records_context["ids"]
    client = as_user(records_context, ids["patient"])
    pdf = _minimal_pdf()
    uploaded = client.post(
        "/api/v1/patients/me/documents",
        data={"title": "Synthetic visit note"},
        files={"file": ("untrusted-name.txt", pdf, "text/plain")},
    )
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert document["mime_type"] == "application/pdf"
    assert document["title"] == "Synthetic visit note"
    assert "file_key" not in document and "extracted_text" not in document
    with Session(records_context["engine"]) as db:
        stored = db.get(PatientDocument, UUID(document["id"]))
        assert stored is not None and "Synthetic health record" in stored.extracted_text

    downloaded = client.get(f"/api/v1/patients/me/documents/{document['id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == pdf
    assert downloaded.headers["cache-control"] == "private, no-store"
    assert downloaded.headers["x-content-type-options"] == "nosniff"
    assert "untrusted-name.txt" not in downloaded.headers["content-disposition"]
    assert len(list(records_context["storage"].iterdir())) == 1

    other_patient = as_user(records_context, ids["other_patient"])
    assert (
        other_patient.get(f"/api/v1/patients/me/documents/{document['id']}/download").status_code
        == 404
    )
    doctor = as_user(records_context, ids["doctor"])
    assert (
        doctor.get(f"/api/v1/patients/{ids['patient']}/documents/{document['id']}/download").content
        == pdf
    )
    unlinked = as_user(records_context, ids["other_doctor"])
    assert (
        unlinked.get(
            f"/api/v1/patients/{ids['patient']}/documents/{document['id']}/download"
        ).status_code
        == 404
    )


def test_document_upload_rejects_invalid_and_oversized_files(records_context):
    client = as_user(records_context, records_context["ids"]["patient"])
    bad = client.post(
        "/api/v1/patients/me/documents",
        data={"title": "Synthetic invalid file"},
        files={"file": ("not-pdf.pdf", b"not a supported file", "application/pdf")},
    )
    assert bad.status_code == 422
    too_large = client.post(
        "/api/v1/patients/me/documents",
        data={"title": "Synthetic oversized file"},
        files={"file": ("too-large.bin", b"x" * 1_048_577, "application/octet-stream")},
    )
    assert too_large.status_code == 413
    assert client.get("/api/v1/patients/me/documents").json()["total"] == 0


def test_timeline_combines_patient_events_and_is_patient_scoped(records_context):
    ids = records_context["ids"]
    patient = as_user(records_context, ids["patient"])
    history = patient.post(
        "/api/v1/patients/me/history",
        json={"kind": "condition", "name": "Synthetic timeline condition"},
    )
    assert history.status_code == 201
    uploaded = patient.post(
        "/api/v1/patients/me/documents",
        data={"title": "Synthetic timeline document"},
        files={"file": ("note.pdf", _minimal_pdf(), "application/pdf")},
    )
    assert uploaded.status_code == 201

    timeline = patient.get("/api/v1/patients/me/timeline?limit=10")
    assert timeline.status_code == 200
    event_types = {item["event_type"] for item in timeline.json()["items"]}
    assert {"appointment", "history", "document"} <= event_types
    assert timeline.json()["limit"] == 10
    assert patient.get("/api/v1/patients/me/timeline?limit=101").status_code == 422

    doctor = as_user(records_context, ids["doctor"])
    doctor_timeline = doctor.get(f"/api/v1/patients/{ids['patient']}/timeline")
    assert doctor_timeline.status_code == 200
    unrelated_doctor = as_user(records_context, ids["other_doctor"])
    assert unrelated_doctor.get(f"/api/v1/patients/{ids['patient']}/timeline").status_code == 404


def test_private_document_migration_and_constraints_exist(registration_engine):
    with registration_engine.connect() as connection:
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        config_path = Settings.model_config["env_file"].parent / "apps/api/alembic.ini"
        assert revision == ScriptDirectory.from_config(Config(str(config_path))).get_current_head()
        table = connection.execute(text("SELECT to_regclass('patient_documents')")).scalar_one()
        assert table is not None
        constraints = set(
            connection.execute(
                text(
                    "SELECT conname FROM pg_constraint "
                    "WHERE conrelid = 'patient_documents'::regclass"
                )
            ).scalars()
        )
        assert "ck_patient_document_file_key" in constraints
        assert "ck_patient_document_size" in constraints


@pytest.mark.parametrize(
    "kind", ["condition", "allergy", "medication", "surgery", "family", "lifestyle", "vaccination"]
)
def test_history_categories_crud_overview_and_isolation(records_context, kind):
    ids = records_context["ids"]
    client = as_user(records_context, ids["patient"])
    base = "/api/v1/patients/me"
    payload = {"kind": kind, "name": "Synthetic record", "start_date": "2025-01-01"}
    if kind == "allergy":
        payload.update(severity="mild", reaction="Synthetic rash")
    if kind == "medication":
        payload.update(medication_status="current", dosage="5 mg", frequency="daily")
    created = client.post(base + "/history", json=payload)
    assert created.status_code == 201
    item_id = created.json()["id"]
    path = base + "/history/" + item_id
    assert client.get(path).json()["kind"] == kind
    overview = client.get(base + "/history/overview")
    assert overview.status_code == 200
    assert overview.json()["active_counts"][kind] == 1
    assert client.get(base + "/medical-profile").json()["user_id"] == str(ids["patient"])
    assert client.patch(path, json={"end_date": "2024-01-01"}).status_code == 422
    patch = {"name": "Updated synthetic record"}
    if kind == "medication":
        patch["medication_status"] = "previous"
    assert client.patch(path, json=patch).status_code == 200
    assert client.get(base + "/history", params={"kind": kind}).json()["total"] == 1
    as_user(records_context, ids["other_patient"])
    assert client.get(path).status_code == 404
    assert client.patch(path, json={"name": "Forbidden"}).status_code == 404
    assert client.delete(path).status_code == 404
    assert client.get(base + "/history/overview").json()["active_counts"][kind] == 0
    as_user(records_context, ids["doctor"])
    assert client.get(base + "/medical-profile").status_code == 403
    as_user(records_context, ids["patient"])
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(base + "/history/overview").json()["active_counts"][kind] == 0
