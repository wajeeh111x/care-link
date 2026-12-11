from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_patient, require_verified_doctor
from app.db.session import get_session
from app.models import (
    Appointment,
    AppointmentStatusEvent,
    AvailabilityException,
    ConsultationHistory,
    DoctorAvailability,
    DoctorProfile,
    User,
    UserRole,
    VerificationStatus,
)
from app.models.appointments import ACTIVE_STATUSES
from app.routers.auth import get_current_user
from app.schemas.appointments import (
    AppointmentCreate,
    AppointmentPage,
    AppointmentResponse,
    AppointmentTransition,
)
from app.schemas.patient_records import ConsultationHistoryCreate, ConsultationHistoryResponse

router = APIRouter(prefix="/appointments", tags=["Appointments"])


@router.post(
    "/{appointment_id}/consultation",
    response_model=ConsultationHistoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_consultation_history(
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
    item = ConsultationHistory(
        appointment_id=appointment.id,
        patient_id=appointment.patient_id,
        doctor_id=doctor.id,
        consulted_at=data.consulted_at or appointment.end_at,
        reason_for_visit=data.reason_for_visit,
        summary=data.summary,
        recorded_by=doctor.id,
        provenance="clinician_documented",
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def _transition(session, appointment_id, actor, target, reason=None):
    item = session.scalar(
        select(Appointment)
        .where(Appointment.id == appointment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if item is None or actor.id not in (item.patient_id, item.doctor_id):
        raise HTTPException(404, "Appointment not found")
    old = item.status.value if hasattr(item.status, "value") else item.status
    allowed = {
        "requested": {"confirmed", "cancelled"},
        "confirmed": {"in_progress", "cancelled", "no_show"},
        "in_progress": {"completed"},
    }
    if target not in allowed.get(old, set()):
        raise HTTPException(409, "Invalid appointment status transition")
    now = datetime.now(UTC)
    if target == "in_progress" and not (item.start_at <= now < item.end_at):
        raise HTTPException(409, "Consultation can only start during its scheduled time")
    if target == "completed" and old != "in_progress":
        raise HTTPException(409, "Consultation has not started")
    if target == "no_show" and now < item.end_at:
        raise HTTPException(409, "No-show can only be recorded after the appointment ends")
    if target == "cancelled":
        item.cancelled_at, item.cancelled_by, item.cancellation_reason = now, actor.id, reason
    item.status = target
    session.add(
        AppointmentStatusEvent(
            appointment_id=item.id,
            actor_id=actor.id,
            from_status=old,
            to_status=target,
            reason=reason,
        )
    )
    session.commit()
    session.refresh(item)
    return item


@router.post("/{appointment_id}/confirm", response_model=AppointmentResponse)
def confirm(
    appointment_id: UUID,
    actor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(select(Appointment).where(Appointment.id == appointment_id))
    if item is None or item.doctor_id != actor.id:
        raise HTTPException(404, "Appointment not found")
    return _transition(session, appointment_id, actor, "confirmed")


@router.post("/{appointment_id}/start", response_model=AppointmentResponse)
def start(
    appointment_id: UUID,
    actor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    return _transition(session, appointment_id, actor, "in_progress")


@router.post("/{appointment_id}/complete", response_model=AppointmentResponse)
def complete(
    appointment_id: UUID,
    actor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    return _transition(session, appointment_id, actor, "completed")


@router.post("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel(
    appointment_id: UUID,
    data: AppointmentTransition,
    actor: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    if actor.role not in (UserRole.PATIENT, UserRole.DOCTOR):
        raise HTTPException(403, "Insufficient permissions")
    if actor.role == UserRole.DOCTOR:
        require_verified_doctor(actor)
    item = session.scalar(select(Appointment).where(Appointment.id == appointment_id))
    if item is None or actor.id not in (item.patient_id, item.doctor_id):
        raise HTTPException(404, "Appointment not found")
    return _transition(session, appointment_id, actor, "cancelled", data.reason)


@router.post("/{appointment_id}/no-show", response_model=AppointmentResponse)
def no_show(
    appointment_id: UUID,
    actor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(select(Appointment).where(Appointment.id == appointment_id))
    if item is None or item.doctor_id != actor.id:
        raise HTTPException(404, "Appointment not found")
    return _transition(session, appointment_id, actor, "no_show")


def _slot(session: Session, data: AppointmentCreate, now: datetime):
    doctor = session.scalar(
        select(DoctorProfile)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            DoctorProfile.user_id == data.doctor_id,
            DoctorProfile.status == VerificationStatus.VERIFIED,
            User.role == UserRole.DOCTOR,
            User.is_active.is_(True),
        )
    )
    if doctor is None:
        raise HTTPException(404, "Doctor not found")
    if data.consultation_type not in (doctor.consultation_types or []):
        raise HTTPException(409, "Consultation type unavailable")
    if data.start_at <= now:
        raise HTTPException(409, "Appointment must be in the future")
    end = data.start_at + timedelta(minutes=data.duration_minutes)
    rules = session.scalars(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_id == data.doctor_id, DoctorAvailability.is_active.is_(True)
        )
    ).all()
    valid = any(
        (local := data.start_at.astimezone(ZoneInfo(r.scheduling_timezone))).weekday() == r.weekday
        and local.time() >= r.start_time
        and (local + timedelta(minutes=data.duration_minutes)).time() <= r.end_time
        and data.duration_minutes == r.slot_duration_minutes
        for r in rules
    )
    if not valid:
        raise HTTPException(409, "Selected slot is unavailable")
    if session.scalar(
        select(AvailabilityException.id).where(
            AvailabilityException.doctor_id == data.doctor_id,
            AvailabilityException.is_available.is_(False),
            AvailabilityException.start_at < end,
            AvailabilityException.end_at > data.start_at,
        )
    ):
        raise HTTPException(409, "Selected slot is blocked")
    return end


@router.post("", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def book(
    data: AppointmentCreate,
    user: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    end = _slot(session, data, datetime.now(UTC))
    if session.scalar(
        select(Appointment.id).where(
            Appointment.patient_id == user.id,
            Appointment.status.in_(ACTIVE_STATUSES),
            Appointment.start_at < end,
            Appointment.end_at > data.start_at,
        )
    ):
        raise HTTPException(409, "Patient already has an overlapping appointment")
    item = Appointment(
        patient_id=user.id,
        doctor_id=data.doctor_id,
        start_at=data.start_at,
        end_at=end,
        duration_minutes=data.duration_minutes,
        scheduling_timezone="UTC",
        consultation_type=data.consultation_type,
    )
    session.add(item)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Appointment conflicts with another booking") from exc
    session.refresh(item)
    return item


@router.get("", response_model=AppointmentPage)
def list_appointments(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
):
    if user.role not in (UserRole.PATIENT, UserRole.DOCTOR):
        raise HTTPException(403, "Insufficient permissions")
    column = Appointment.patient_id if user.role == UserRole.PATIENT else Appointment.doctor_id
    statement = select(Appointment).where(column == user.id).order_by(Appointment.start_at.desc())
    if status_filter:
        statement = statement.where(Appointment.status == status_filter)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    return {
        "items": session.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all(),
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/{appointment_id}", response_model=AppointmentResponse)
def get_appointment(
    appointment_id: UUID,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_session)],
):
    if user.role not in (UserRole.PATIENT, UserRole.DOCTOR):
        raise HTTPException(403, "Insufficient permissions")
    column = Appointment.patient_id if user.role == UserRole.PATIENT else Appointment.doctor_id
    item = session.scalar(
        select(Appointment).where(Appointment.id == appointment_id, column == user.id)
    )
    if item is None:
        raise HTTPException(404, "Appointment not found")
    return item
