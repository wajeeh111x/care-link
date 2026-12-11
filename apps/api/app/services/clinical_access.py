"""Shared appointment-based authorization for clinical record reads."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Appointment, User


def require_patient_link(session: Session, doctor: User, patient_id: UUID) -> None:
    linked = session.scalar(
        select(Appointment.id)
        .where(Appointment.doctor_id == doctor.id, Appointment.patient_id == patient_id)
        .limit(1)
    )
    if linked is None:
        raise HTTPException(404, "Patient record not found")
