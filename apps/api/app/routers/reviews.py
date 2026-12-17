from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_patient, require_verified_doctor
from app.db.session import get_session
from app.models import Appointment, DoctorProfile, DoctorReview, User

router = APIRouter(prefix="/reviews", tags=["Doctor reviews"])


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str | None = Field(default=None, max_length=2000)


@router.post("/appointments/{appointment_id}", status_code=201)
def create(
    appointment_id: UUID,
    data: ReviewCreate,
    patient: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    a = session.scalar(
        select(Appointment).where(
            Appointment.id == appointment_id,
            Appointment.patient_id == patient.id,
            Appointment.status == "completed",
        ).with_for_update()
    )
    if not a:
        raise HTTPException(404, "Completed appointment not found")
    if session.scalar(select(DoctorReview.id).where(DoctorReview.appointment_id == appointment_id)):
        raise HTTPException(409, "Review already exists")
    review = DoctorReview(
        appointment_id=a.id, patient_id=patient.id, doctor_id=a.doctor_id, **data.model_dump()
    )
    session.add(review)
    profile = session.get(DoctorProfile, a.doctor_id, with_for_update=True)
    count = profile.rating_count
    profile.rating_avg = (profile.rating_avg * count + data.rating) / (count + 1)
    profile.rating_count = count + 1
    session.commit()
    session.refresh(review)
    return review


@router.get("/doctors/{doctor_id}")
def doctor_reviews(doctor_id: UUID, session: Annotated[Session, Depends(get_session)]):
    avg, count = session.execute(
        select(func.avg(DoctorReview.rating), func.count()).where(
            DoctorReview.doctor_id == doctor_id
        )
    ).one()
    return {
        "rating_avg": float(avg or 0),
        "rating_count": count or 0,
        "items": session.scalars(
            select(DoctorReview)
            .where(DoctorReview.doctor_id == doctor_id)
            .order_by(DoctorReview.created_at.desc())
        ).all(),
    }


@router.get("/mine")
def my_reviews(
    patient: Annotated[User, Depends(require_patient)],
    session: Annotated[Session, Depends(get_session)],
):
    rows = session.execute(
        select(DoctorReview.appointment_id, DoctorReview.rating)
        .where(DoctorReview.patient_id == patient.id)
    )
    return [{"appointment_id": row.appointment_id, "rating": row.rating} for row in rows]


@router.get("/received")
def received_reviews(
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
):
    own = DoctorReview.doctor_id == doctor.id
    avg, count = session.execute(
        select(func.avg(DoctorReview.rating), func.count()).where(own)
    ).one()
    recent = session.execute(
        select(DoctorReview.rating, DoctorReview.feedback)
        .where(own)
        .order_by(DoctorReview.created_at.desc())
        .limit(5)
    )
    return {
        "average": float(avg or 0),
        "count": count,
        "recent": [{"rating": row.rating, "feedback": row.feedback} for row in recent],
    }
