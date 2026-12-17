"""Shared appointment-based authorization for clinical record reads."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Appointment, User


def clinical_appointments(doctor_id: UUID):
    """Only qualifying visits with this doctor grant chart access."""
    return (Appointment.doctor_id == doctor_id) & Appointment.status.in_(
        ("confirmed", "completed")
    )


def require_patient_link(session: Session, doctor: User, patient_id: UUID) -> None:
    linked = session.scalar(
        select(Appointment.id)
        .where(clinical_appointments(doctor.id), Appointment.patient_id == patient_id)
        .limit(1)
    )
    if linked is None:
        raise HTTPException(404, "Patient record not found")
