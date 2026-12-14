from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.db.session import get_session
from app.models import (
    Appointment,
    ConsultationHistory,
    DoctorProfile,
    DoctorVerificationDecision,
    IndexingJob,
    SoapReport,
    User,
    UserRole,
)
from app.services.indexing_jobs import enqueue_indexing, retry_failed

router = APIRouter(prefix="/admin", tags=["Admin management"])


@router.get("/dashboard")
def dashboard(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    def count(model, *filters):
        return session.scalar(select(func.count()).select_from(model).where(*filters)) or 0

    return {
        "patients": count(User, User.role == UserRole.PATIENT),
        "doctors": count(User, User.role == UserRole.DOCTOR),
        "pending_verifications": count(DoctorProfile, DoctorProfile.status == "pending"),
        "appointments": count(Appointment),
        "completed_consultations": count(ConsultationHistory),
        "signed_soap_reports": count(SoapReport, SoapReport.status == "signed"),
        "reviews": 0,
    }


@router.get("/users")
def users(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    q: str | None = None,
    role: UserRole | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    stmt = select(User).order_by(User.created_at.desc())
    total = select(func.count()).select_from(User)
    if role:
        stmt = stmt.where(User.role == role)
        total = total.where(User.role == role)
    if q:
        stmt = stmt.where(User.email.ilike(f"%{q}%"))
        total = total.where(User.email.ilike(f"%{q}%"))
    items = session.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {
        "items": [
            {
                "id": item.id,
                "email": item.email,
                "role": item.role,
                "is_active": item.is_active,
                "created_at": item.created_at,
            }
            for item in items
        ],
        "total": session.scalar(total) or 0,
        "page": page,
        "page_size": page_size,
    }


@router.post("/users/{user_id}/active")
def set_active(
    user_id: UUID,
    active: bool,
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    target = session.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")
    if target.id == admin.id and not active:
        raise HTTPException(409, "Admin cannot deactivate self")
    target.is_active = active
    session.commit()
    return {"id": target.id, "is_active": target.is_active}


@router.get("/indexing")
def indexing(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    return dict(
        session.execute(select(IndexingJob.status, func.count()).group_by(IndexingJob.status)).all()
    )


@router.post("/indexing/retry")
def retry(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    return {"retried": retry_failed(session)}


@router.get("/audit")
def audit(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items = session.scalars(
        select(DoctorVerificationDecision)
        .order_by(DoctorVerificationDecision.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "doctor_id": item.doctor_id,
                "decision": item.decision,
                "reason": item.reason,
                "created_at": item.created_at,
            }
            for item in items
        ],
        "page": page,
        "page_size": page_size,
    }


@router.post("/reindex/{patient_id}/{source_id}")
def reindex(
    patient_id: UUID,
    source_id: UUID,
    source_type: str,
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    if source_type not in {"medical_history", "document", "consultation"}:
        raise HTTPException(422, "Unsupported source type")
    enqueue_indexing(session, patient_id, source_id, source_type, "upsert")
    session.commit()
    return {"queued": True}


@router.get("/health")
def health(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    session.execute(select(1))
    return {"postgresql": "ok", "qdrant": "configured", "indexing_worker": "enabled"}
