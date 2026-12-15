"""Patient-owned structured history, private documents and a unified timeline."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response
from httpx import HTTPError
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.permissions import require_patient, require_verified_doctor
from app.db.session import get_session
from app.models import (
    Appointment,
    ConsultationHistory,
    MedicalHistoryAuditEvent,
    MedicalHistoryItem,
    PatientDocument,
    PatientProfile,
    User,
)
from app.schemas.patient_records import (
    ConsultationHistoryCreate,
    ConsultationHistoryPage,
    ConsultationHistoryResponse,
    MedicalHistoryCreate,
    MedicalHistoryOverview,
    MedicalHistoryPage,
    MedicalHistoryResponse,
    MedicalHistoryUpdate,
    PatientDocumentPage,
    PatientDocumentResponse,
    PatientDocumentUpdate,
    PatientMedicalProfile,
    PatientTimeline,
    TimelineEvent,
)
from app.services.clinical_access import require_patient_link
from app.services.indexing_jobs import enqueue_indexing
from app.services.private_storage import (
    InvalidPatientUpload,
    private_storage,
    validate_patient_upload,
)

router = APIRouter(prefix="/patients", tags=["Patient records"])


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def _linked_doctor_or_404(session: Session, doctor: User, patient_id: UUID) -> None:
    require_patient_link(session, doctor, patient_id)


def _history_snapshot(item: MedicalHistoryItem) -> dict:
    return {
        "kind": item.kind,
        "name": item.name,
        "details": item.details,
        "severity": item.severity,
        "reaction": item.reaction,
        "medication_status": item.medication_status,
        "dosage": item.dosage,
        "frequency": item.frequency,
        "start_date": item.start_date.isoformat() if item.start_date else None,
        "end_date": item.end_date.isoformat() if item.end_date else None,
        "provenance": item.provenance,
    }


def _history_query(patient_id: UUID, kind: str | None, include_archived: bool):
    query = select(MedicalHistoryItem).where(MedicalHistoryItem.patient_id == patient_id)
    count = (
        select(func.count())
        .select_from(MedicalHistoryItem)
        .where(MedicalHistoryItem.patient_id == patient_id)
    )
    if kind:
        query = query.where(MedicalHistoryItem.kind == kind)
        count = count.where(MedicalHistoryItem.kind == kind)
    if not include_archived:
        query = query.where(MedicalHistoryItem.archived_at.is_(None))
        count = count.where(MedicalHistoryItem.archived_at.is_(None))
    return query.order_by(MedicalHistoryItem.created_at.desc(), MedicalHistoryItem.id), count


def _list_history(
    session: Session,
    patient_id: UUID,
    kind: str | None,
    page: int,
    page_size: int,
    include_archived: bool = False,
):
    statement, count_statement = _history_query(patient_id, kind, include_archived)
    return {
        "items": session.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all(),
        "page": page,
        "page_size": page_size,
        "total": session.scalar(count_statement) or 0,
    }


@router.get("/me/history", response_model=MedicalHistoryPage)
def get_my_history(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    kind: str | None = Query(
        None, pattern="^(condition|allergy|medication|surgery|family|lifestyle|vaccination)$"
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    include_archived: bool = False,
):
    return _list_history(session, user.id, kind, page, page_size, include_archived)


@router.get("/me/medical-profile", response_model=PatientMedicalProfile)
def get_medical_profile(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    profile = session.get(PatientProfile, user.id)
    if profile is None:
        raise HTTPException(404, "Patient profile not found")
    return profile


@router.get("/me/history/overview", response_model=MedicalHistoryOverview)
def get_history_overview(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    counts = dict(
        session.execute(
            select(MedicalHistoryItem.kind, func.count())
            .where(
                MedicalHistoryItem.patient_id == user.id,
                MedicalHistoryItem.archived_at.is_(None),
            )
            .group_by(MedicalHistoryItem.kind)
        ).all()
    )
    return {
        "profile": get_medical_profile(user, session),
        "active_counts": {
            kind: counts.get(kind, 0)
            for kind in (
                "condition",
                "allergy",
                "medication",
                "surgery",
                "family",
                "lifestyle",
                "vaccination",
            )
        },
    }


@router.get("/me/history/{item_id}", response_model=MedicalHistoryResponse)
def get_history_item(
    item_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(MedicalHistoryItem).where(
            MedicalHistoryItem.id == item_id,
            MedicalHistoryItem.patient_id == user.id,
            MedicalHistoryItem.archived_at.is_(None),
        )
    )
    if item is None:
        raise HTTPException(404, "History item not found")
    return item


@router.post(
    "/me/history", response_model=MedicalHistoryResponse, status_code=status.HTTP_201_CREATED
)
def create_history_item(
    data: MedicalHistoryCreate,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    item = MedicalHistoryItem(
        patient_id=user.id,
        recorded_by=user.id,
        provenance="patient_reported",
        **data.model_dump(),
    )
    session.add(item)
    session.flush()
    session.add(
        MedicalHistoryAuditEvent(
            history_item_id=item.id,
            actor_id=user.id,
            event_type="created",
            after_state=_history_snapshot(item),
        )
    )
    session.flush()
    enqueue_indexing(session, user.id, item.id, "medical_history", "upsert")
    session.commit()
    session.refresh(item)
    return item


@router.patch("/me/history/{item_id}", response_model=MedicalHistoryResponse)
def update_history_item(
    item_id: UUID,
    data: MedicalHistoryUpdate,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(MedicalHistoryItem).where(
            MedicalHistoryItem.id == item_id,
            MedicalHistoryItem.patient_id == user.id,
            MedicalHistoryItem.archived_at.is_(None),
        )
    )
    if item is None:
        raise HTTPException(404, "History item not found")
    before = _history_snapshot(item)
    values = data.model_dump(exclude_unset=True)
    editable_fields = (
        "kind",
        "name",
        "details",
        "severity",
        "reaction",
        "medication_status",
        "dosage",
        "frequency",
        "start_date",
        "end_date",
    )
    merged = {field: before[field] for field in editable_fields} | values
    # Revalidate cross-field requirements without allowing patient changes to kind,
    # authorship, provenance or owner identity.
    try:
        validated = MedicalHistoryCreate.model_validate(merged)
    except ValidationError:
        raise HTTPException(422, "Invalid history fields or date range") from None
    for field, value in validated.model_dump().items():
        if field != "kind":
            setattr(item, field, value)
    session.add(
        MedicalHistoryAuditEvent(
            history_item_id=item.id,
            actor_id=user.id,
            event_type="updated",
            before_state=before,
            after_state=_history_snapshot(item),
        )
    )
    enqueue_indexing(session, user.id, item.id, "medical_history", "upsert")
    session.commit()
    session.refresh(item)
    return item


@router.delete("/me/history/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_history_item(
    item_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(MedicalHistoryItem).where(
            MedicalHistoryItem.id == item_id,
            MedicalHistoryItem.patient_id == user.id,
            MedicalHistoryItem.archived_at.is_(None),
        )
    )
    if item is None:
        raise HTTPException(404, "History item not found")
    before = _history_snapshot(item)
    item.archived_at = datetime.now(UTC)
    item.archived_by = user.id
    after = before | {"archived_at": item.archived_at.isoformat()}
    session.add(
        MedicalHistoryAuditEvent(
            history_item_id=item.id,
            actor_id=user.id,
            event_type="archived",
            before_state=before,
            after_state=after,
        )
    )
    enqueue_indexing(session, user.id, item.id, "medical_history", "remove")
    session.commit()
    return None


@router.get("/{patient_id}/history", response_model=MedicalHistoryPage)
def get_patient_history_for_doctor(
    patient_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    kind: str | None = Query(
        None, pattern="^(condition|allergy|medication|surgery|family|lifestyle|vaccination)$"
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _list_history(session, patient_id, kind, page, page_size)


def _consultation_page(session: Session, patient_id: UUID, page: int, page_size: int):
    base = select(ConsultationHistory).where(ConsultationHistory.patient_id == patient_id)
    count = (
        select(func.count())
        .select_from(ConsultationHistory)
        .where(ConsultationHistory.patient_id == patient_id)
    )
    return {
        "items": session.scalars(
            base.order_by(ConsultationHistory.consulted_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all(),
        "page": page,
        "page_size": page_size,
        "total": session.scalar(count) or 0,
    }


@router.get("/me/consultations", response_model=ConsultationHistoryPage)
def get_my_consultations(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return _consultation_page(session, user.id, page, page_size)


@router.get("/{patient_id}/consultations", response_model=ConsultationHistoryPage)
def get_patient_consultations_for_doctor(
    patient_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _consultation_page(session, patient_id, page, page_size)


@router.post(
    "/appointments/{appointment_id}/consultation",
    response_model=ConsultationHistoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_consultation(
    appointment_id: UUID,
    data: ConsultationHistoryCreate,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    appointment = session.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id, Appointment.doctor_id == doctor.id
        )
    )
    if appointment is None:
        raise HTTPException(404, "Appointment not found")
    if str(getattr(appointment.status, "value", appointment.status)) != "completed":
        raise HTTPException(409, "Consultation history requires a completed appointment")
    if session.scalar(
        select(ConsultationHistory.id).where(ConsultationHistory.appointment_id == appointment_id)
    ):
        raise HTTPException(409, "Consultation history already exists")
    consulted_at = data.consulted_at or appointment.end_at
    if consulted_at.tzinfo is None:
        raise HTTPException(422, "consulted_at must include a timezone")
    item = ConsultationHistory(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_id=appointment.doctor_id,
        consulted_at=consulted_at,
        reason_for_visit=data.reason_for_visit,
        summary=data.summary,
        recorded_by=doctor.id,
        provenance="clinician_documented",
    )
    session.add(item)
    session.flush()
    enqueue_indexing(session, appointment.patient_id, item.id, "consultation", "upsert")
    session.commit()
    session.refresh(item)
    return item


def _document_query(patient_id: UUID):
    return select(PatientDocument).where(
        PatientDocument.patient_id == patient_id,
        PatientDocument.archived_at.is_(None),
    )


def _list_documents(session: Session, patient_id: UUID, page: int, page_size: int):
    statement = _document_query(patient_id).order_by(
        PatientDocument.uploaded_at.desc(), PatientDocument.id
    )
    count = (
        select(func.count())
        .select_from(PatientDocument)
        .where(
            PatientDocument.patient_id == patient_id,
            PatientDocument.archived_at.is_(None),
        )
    )
    return {
        "items": session.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all(),
        "page": page,
        "page_size": page_size,
        "total": session.scalar(count) or 0,
    }


@router.get("/me/documents", response_model=PatientDocumentPage)
def get_my_documents(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    return _list_documents(session, user.id, page, page_size)


@router.post(
    "/me/documents",
    response_model=PatientDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_my_document(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    title: Annotated[str, Form(min_length=1, max_length=200)],
    file: Annotated[UploadFile, File()],
    category: Annotated[str, Form(min_length=1, max_length=64)] = "other",
):
    title = title.strip()
    category = category.strip()
    if not title:
        raise HTTPException(422, "Document title is required")
    if not category:
        raise HTTPException(422, "Document category is required")
    content = await file.read(settings.max_upload_size_bytes + 1)
    await file.close()
    if not content:
        raise HTTPException(422, "Document is empty")
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(413, "Document exceeds the configured upload limit")
    try:
        validated = validate_patient_upload(content)
    except InvalidPatientUpload as exc:
        raise HTTPException(422, str(exc)) from None

    storage = private_storage(settings)
    file_key = storage.new_key(validated.extension)
    try:
        storage.store(file_key, content)
    except (OSError, HTTPError, ValueError):
        raise HTTPException(503, "Private document storage is unavailable") from None
    document = PatientDocument(
        patient_id=user.id,
        uploaded_by=user.id,
        title=title,
        category=category.strip(),
        original_filename=(file.filename or "document")[:255],
        file_key=file_key,
        mime_type=validated.mime_type,
        file_size_bytes=len(content),
        sha256=validated.sha256,
        extracted_text=validated.extracted_text,
        processing_status="processed" if validated.extracted_text else "needs_review",
    )
    session.add(document)
    session.flush()
    enqueue_indexing(session, user.id, document.id, "document", "upsert")
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        storage.delete(file_key)
        raise
    session.refresh(document)
    return document


def _patient_document_or_404(session: Session, patient_id: UUID, document_id: UUID):
    document = session.scalar(_document_query(patient_id).where(PatientDocument.id == document_id))
    if document is None:
        raise HTTPException(404, "Document not found")
    return document


@router.get("/me/documents/{document_id}", response_model=PatientDocumentResponse)
def get_my_document(
    document_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    return _patient_document_or_404(session, user.id, document_id)


@router.patch("/me/documents/{document_id}", response_model=PatientDocumentResponse)
def update_my_document(
    document_id: UUID,
    data: PatientDocumentUpdate,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    document = _patient_document_or_404(session, user.id, document_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(document, field, value)
    enqueue_indexing(session, user.id, document.id, "document", "upsert")
    session.commit()
    session.refresh(document)
    return document


def _download_response(document: PatientDocument, settings: Settings):
    storage = private_storage(settings)
    try:
        content = storage.read(document.file_key)
    except (OSError, HTTPError, ValueError):
        raise HTTPException(404, "Document not found") from None
    if content is None:
        raise HTTPException(404, "Document not found")
    extension = document.file_key.rsplit(".", 1)[-1]
    safe_name = f"carelink-document-{document.id}.{extension}"
    return Response(
        content,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.get("/me/documents/{document_id}/download")
def download_my_document(
    document_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    return _download_response(_patient_document_or_404(session, user.id, document_id), settings)


@router.delete("/me/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_my_document(
    document_id: UUID,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    document = _patient_document_or_404(session, user.id, document_id)
    document.archived_at = datetime.now(UTC)
    document.archived_by = user.id
    enqueue_indexing(session, user.id, document.id, "document", "remove")
    session.commit()
    return None


@router.get("/{patient_id}/documents", response_model=PatientDocumentPage)
def get_patient_documents_for_doctor(
    patient_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _list_documents(session, patient_id, page, page_size)


@router.get("/{patient_id}/documents/{document_id}/download")
def download_patient_document_for_doctor(
    patient_id: UUID,
    document_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _download_response(_patient_document_or_404(session, patient_id, document_id), settings)


def _timeline_for(session: Session, patient_id: UUID, limit: int) -> PatientTimeline:
    events: list[TimelineEvent] = []
    appointments = session.scalars(
        select(Appointment)
        .where(Appointment.patient_id == patient_id)
        .order_by(Appointment.start_at.desc())
        .limit(limit)
    ).all()
    events.extend(
        TimelineEvent(
            id=f"appointment:{item.id}",
            event_type="appointment",
            occurred_at=item.start_at,
            title="Doctor appointment",
            summary=item.consultation_type,
            status=str(getattr(item.status, "value", item.status)),
        )
        for item in appointments
    )
    history_events = session.scalars(
        select(MedicalHistoryAuditEvent)
        .join(MedicalHistoryItem, MedicalHistoryItem.id == MedicalHistoryAuditEvent.history_item_id)
        .where(MedicalHistoryItem.patient_id == patient_id)
        .order_by(MedicalHistoryAuditEvent.created_at.desc())
        .limit(limit)
    ).all()
    for event in history_events:
        snapshot = event.after_state or event.before_state or {}
        events.append(
            TimelineEvent(
                id=f"history:{event.id}",
                event_type="history",
                occurred_at=event.created_at,
                title=f"Medical history {event.event_type}",
                summary=f"{snapshot.get('kind', 'record')}: {snapshot.get('name', 'History item')}",
            )
        )
    documents = session.scalars(
        select(PatientDocument)
        .where(
            PatientDocument.patient_id == patient_id,
            PatientDocument.archived_at.is_(None),
        )
        .order_by(PatientDocument.uploaded_at.desc())
        .limit(limit)
    ).all()
    events.extend(
        TimelineEvent(
            id=f"document:{item.id}",
            event_type="document",
            occurred_at=item.uploaded_at,
            title="Document added",
            summary=item.title,
        )
        for item in documents
    )
    consultations = session.scalars(
        select(ConsultationHistory)
        .where(ConsultationHistory.patient_id == patient_id)
        .order_by(ConsultationHistory.consulted_at.desc())
        .limit(limit)
    ).all()
    events.extend(
        TimelineEvent(
            id=f"consultation:{item.id}",
            event_type="consultation",
            occurred_at=item.consulted_at,
            title="Consultation history",
            summary=item.reason_for_visit,
        )
        for item in consultations
    )
    events.sort(key=lambda item: (item.occurred_at, item.id), reverse=True)
    return PatientTimeline(items=events[:limit], limit=limit)


@router.get("/me/timeline", response_model=PatientTimeline)
def get_my_timeline(
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
    limit: int = Query(50, ge=1, le=100),
):
    return _timeline_for(session, user.id, limit)


@router.get("/{patient_id}/timeline", response_model=PatientTimeline)
def get_patient_timeline_for_doctor(
    patient_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    limit: int = Query(50, ge=1, le=100),
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _timeline_for(session, patient_id, limit)


@router.get("/{patient_id}/documents/{document_id}", response_model=PatientDocumentResponse)
def get_patient_document_for_doctor(
    patient_id: UUID,
    document_id: UUID,
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    _linked_doctor_or_404(session, doctor, patient_id)
    return _patient_document_or_404(session, patient_id, document_id)
