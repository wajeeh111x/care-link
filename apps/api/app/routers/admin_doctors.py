from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.db.session import get_session
from app.models import (
    DoctorProfile,
    DoctorVerificationDecision,
    User,
    VerificationDecision,
    VerificationStatus,
)
from app.schemas.admin_doctors import (
    DoctorListResponse,
    VerificationDecisionRequest,
    VerificationDecisionResponse,
)
from app.schemas.doctor_profiles import DoctorProfileResponse
from app.services.specialties import aliases_for, other_specialty_filter, specialty_for

router = APIRouter(prefix="/admin/doctors", tags=["Admin doctor verification"])


def get_profile(session: Session, doctor_id: UUID, lock: bool = False) -> DoctorProfile:
    statement = select(DoctorProfile).where(DoctorProfile.user_id == doctor_id)
    if lock:
        statement = statement.with_for_update()
    profile = session.scalar(statement)
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return profile


@router.get("", response_model=DoctorListResponse)
def list_doctors(
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
    status: Annotated[VerificationStatus | None, Query()] = None,
    specialty: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> DoctorListResponse:
    statement = select(DoctorProfile).order_by(DoctorProfile.user_id)
    count = select(func.count()).select_from(DoctorProfile)
    if status is not None:
        statement = statement.where(DoctorProfile.status == status)
        count = count.where(DoctorProfile.status == status)
    if specialty:
        values = aliases_for(specialty)
        specialty_filter = (
            other_specialty_filter(DoctorProfile.specialization)
            if specialty.lower() == "other"
            else func.lower(DoctorProfile.specialization).in_(values)
        )
        statement = statement.where(specialty_filter)
        count = count.where(specialty_filter)
    total = session.scalar(count) or 0
    items = session.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    payload = []
    for item in items:
        value = DoctorProfileResponse.model_validate(item).model_dump()
        category = specialty_for(item.specialization)
        value.update(specialty_slug=category.slug, specialty_name=category.name)
        payload.append(value)
    return DoctorListResponse(items=payload, page=page, page_size=page_size, total=total)


@router.get("/{doctor_id}", response_model=DoctorProfileResponse)
def view_doctor(
    doctor_id: UUID,
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> DoctorProfile:
    return get_profile(session, doctor_id)


def decide(
    doctor_id: UUID,
    decision: VerificationDecision,
    data: VerificationDecisionRequest,
    admin: User,
    session: Session,
) -> VerificationDecisionResponse:
    # Authentication may have opened a read transaction; start the decision
    # transaction from a clean session so the row lock covers status transition.
    session.rollback()
    with session.begin():
        profile = get_profile(session, doctor_id, lock=True)
        if profile.status != VerificationStatus.PENDING:
            raise HTTPException(status_code=409, detail="Doctor verification already decided")
        if decision == VerificationDecision.REJECTED and not data.reason:
            raise HTTPException(status_code=422, detail="Rejection reason is required")
        profile.status = (
            VerificationStatus.VERIFIED
            if decision == VerificationDecision.APPROVED
            else VerificationStatus.REJECTED
        )
        audit = DoctorVerificationDecision(
            doctor_id=doctor_id, admin_id=admin.id, decision=decision, reason=data.reason
        )
        session.add(audit)
        session.flush()
        return VerificationDecisionResponse(
            doctor_id=doctor_id,
            decision=decision,
            reason=data.reason,
            admin_id=admin.id,
            created_at=audit.created_at,
        )


@router.post("/{doctor_id}/verify", response_model=VerificationDecisionResponse)
def verify(
    doctor_id: UUID,
    data: VerificationDecisionRequest,
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    return decide(doctor_id, VerificationDecision.APPROVED, data, admin, session)


@router.post("/{doctor_id}/reject", response_model=VerificationDecisionResponse)
def reject(
    doctor_id: UUID,
    data: VerificationDecisionRequest,
    admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
):
    return decide(doctor_id, VerificationDecision.REJECTED, data, admin, session)
