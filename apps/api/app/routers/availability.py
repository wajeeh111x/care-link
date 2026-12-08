from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import require_verified_doctor
from app.db.session import get_session
from app.models import Appointment, AvailabilityException, DoctorAvailability, DoctorProfile, User
from app.schemas.availability import (
    AvailabilityCreate,
    AvailabilityResponse,
    AvailabilityUpdate,
    ExceptionCreate,
    ExceptionResponse,
    Slot,
    SlotResponse,
)

router = APIRouter(prefix="/doctors", tags=["Availability"])


def _weekly(session, doctor_id):
    return session.scalars(
        select(DoctorAvailability)
        .where(DoctorAvailability.doctor_id == doctor_id)
        .order_by(DoctorAvailability.weekday, DoctorAvailability.start_time)
    ).all()


@router.get("/me/availability", response_model=list[AvailabilityResponse])
def list_availability(
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    return _weekly(session, user.id)


@router.post(
    "/me/availability", response_model=AvailabilityResponse, status_code=status.HTTP_201_CREATED
)
def create_availability(
    data: AvailabilityCreate,
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    overlap = session.scalar(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_id == user.id,
            DoctorAvailability.weekday == data.weekday,
            DoctorAvailability.start_time < data.end_time,
            DoctorAvailability.end_time > data.start_time,
        )
    )
    if overlap:
        raise HTTPException(409, "Availability overlaps an existing period")
    item = DoctorAvailability(doctor_id=user.id, **data.model_dump())
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.patch("/me/availability/{availability_id}", response_model=AvailabilityResponse)
def update_availability(
    availability_id: UUID,
    data: AvailabilityUpdate,
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(DoctorAvailability).where(
            DoctorAvailability.id == availability_id, DoctorAvailability.doctor_id == user.id
        )
    )
    if not item:
        raise HTTPException(404, "Availability not found")
    values = data.model_dump(exclude_unset=True)
    start, end = values.get("start_time", item.start_time), values.get("end_time", item.end_time)
    if end <= start:
        raise HTTPException(422, "end_time must be after start_time")
    overlap = session.scalar(
        select(DoctorAvailability).where(
            DoctorAvailability.id != item.id,
            DoctorAvailability.doctor_id == user.id,
            DoctorAvailability.weekday == item.weekday,
            DoctorAvailability.start_time < end,
            DoctorAvailability.end_time > start,
        )
    )
    if overlap:
        raise HTTPException(409, "Availability overlaps an existing period")
    for key, value in values.items():
        setattr(item, key, value)
    session.commit()
    session.refresh(item)
    return item


@router.delete("/me/availability/{availability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(
    availability_id: UUID,
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(DoctorAvailability).where(
            DoctorAvailability.id == availability_id, DoctorAvailability.doctor_id == user.id
        )
    )
    if not item:
        raise HTTPException(404, "Availability not found")
    session.delete(item)
    session.commit()


@router.get("/me/availability/exceptions", response_model=list[ExceptionResponse])
def list_exceptions(
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    return session.scalars(
        select(AvailabilityException)
        .where(AvailabilityException.doctor_id == user.id)
        .order_by(AvailabilityException.start_at)
    ).all()


@router.post("/me/availability/exceptions", response_model=ExceptionResponse, status_code=201)
def create_exception(
    data: ExceptionCreate,
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = AvailabilityException(doctor_id=user.id, **data.model_dump())
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.delete("/me/availability/exceptions/{exception_id}", status_code=204)
def delete_exception(
    exception_id: UUID,
    user: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    item = session.scalar(
        select(AvailabilityException).where(
            AvailabilityException.id == exception_id, AvailabilityException.doctor_id == user.id
        )
    )
    if not item:
        raise HTTPException(404, "Exception not found")
    session.delete(item)
    session.commit()


@router.get("/{doctor_id}/slots", response_model=list[SlotResponse])
def available_slots(
    doctor_id: UUID,
    session: Annotated[Session, Depends(get_session)],
    start_date: Annotated[date, Query(...)],
    end_date: Annotated[date | None, Query()] = None,
    consultation_type: Annotated[str, Query(pattern="^(online|in-person)$")] = "online",
):
    end_date = end_date or start_date
    if end_date < start_date or (end_date - start_date).days > 31:
        raise HTTPException(422, "Date range must be 0-31 days")
    from app.routers.doctors import public_statement

    doctor = session.scalar(public_statement().where(DoctorProfile.user_id == doctor_id))
    if not doctor or consultation_type not in (doctor.consultation_types or []):
        raise HTTPException(404, "Doctor not found")
    now = datetime.now(UTC)
    results = []
    weekly = session.scalars(
        select(DoctorAvailability).where(
            DoctorAvailability.doctor_id == doctor_id, DoctorAvailability.is_active.is_(True)
        )
    ).all()
    exceptions = session.scalars(
        select(AvailabilityException).where(
            AvailabilityException.doctor_id == doctor_id, AvailabilityException.end_at > now
        )
    ).all()
    appointments = session.scalars(
        select(Appointment).where(
            Appointment.doctor_id == doctor_id,
            Appointment.end_at > now,
            Appointment.status.in_(["requested", "confirmed", "in_progress"]),
        )
    ).all()
    for day_offset in range((end_date - start_date).days + 1):
        day = start_date + timedelta(days=day_offset)
        slots = []
        for rule in [r for r in weekly if r.weekday == day.weekday()]:
            tz = ZoneInfo(rule.scheduling_timezone)
            cursor = datetime.combine(day, rule.start_time, tzinfo=tz)
            end = datetime.combine(day, rule.end_time, tzinfo=tz)
            while cursor + timedelta(minutes=rule.slot_duration_minutes) <= end:
                slot_end = cursor + timedelta(minutes=rule.slot_duration_minutes)
                s_utc, e_utc = cursor.astimezone(UTC), slot_end.astimezone(UTC)
                blocked = any(
                    not x.is_available and x.start_at < e_utc and x.end_at > s_utc
                    for x in exceptions
                )
                booked = any(x.start_at < e_utc and x.end_at > s_utc for x in appointments)
                if s_utc > now and not blocked and not booked:
                    slots.append(
                        Slot(
                            start_at=s_utc,
                            end_at=e_utc,
                            scheduling_timezone=rule.scheduling_timezone,
                            consultation_type=consultation_type,
                        )
                    )
                cursor = slot_end
        results.append(SlotResponse(doctor_id=doctor_id, date=day, slots=slots))
    return results
