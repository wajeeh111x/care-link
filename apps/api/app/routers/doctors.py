from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_doctor, require_verified_doctor
from app.db.session import get_session
from app.models import (
    Appointment,
    DoctorProfile,
    PatientProfile,
    User,
    UserRole,
    VerificationStatus,
)
from app.schemas.doctor_profiles import (
    DoctorProfileResponse,
    DoctorProfileUpdate,
    LinkedPatient,
    PublicDoctorDirectory,
    PublicDoctorProfile,
)
from app.services.clinical_access import clinical_appointments

router = APIRouter(prefix="/doctors", tags=["Doctor profiles"])


@router.get("/me/patients", response_model=list[LinkedPatient])
def list_linked_patients(
    doctor: Annotated[User, Depends(require_verified_doctor)],
    session: Annotated[Session, Depends(get_session)],
    q: str | None = Query(default=None, max_length=100),
):
    query = (
        select(PatientProfile.user_id, PatientProfile.full_name, func.max(Appointment.start_at))
        .join(Appointment, Appointment.patient_id == PatientProfile.user_id)
        .where(clinical_appointments(doctor.id))
        .group_by(PatientProfile.user_id, PatientProfile.full_name)
        .order_by(PatientProfile.full_name)
    )
    if q:
        query = query.where(func.lower(PatientProfile.full_name).contains(q.lower()))
    patients = []
    for row in session.execute(query).all():
        latest = session.scalar(
            select(Appointment)
            .where(clinical_appointments(doctor.id), Appointment.patient_id == row[0])
            .order_by(Appointment.start_at.desc())
            .limit(1)
        )
        patients.append(
            LinkedPatient(
                patient_id=row[0],
                full_name=row[1],
                latest_appointment_at=row[2],
                latest_appointment_id=latest.id,
                latest_appointment_status=str(getattr(latest.status, "value", latest.status)),
            )
        )
    return patients


def public_statement():
    return (
        select(DoctorProfile)
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            User.role == UserRole.DOCTOR,
            User.is_active.is_(True),
            DoctorProfile.status == VerificationStatus.VERIFIED,
        )
    )


@router.get("", response_model=PublicDoctorDirectory)
def list_public_doctors(
    session: Annotated[Session, Depends(get_session)],
    q: str | None = Query(default=None, min_length=1, max_length=100),
    specialization: str | None = Query(default=None, min_length=1, max_length=160),
    city: str | None = Query(default=None, min_length=1, max_length=120),
    gender: str | None = Query(default=None, min_length=1, max_length=40),
    min_fee: Annotated[Decimal | None, Query(ge=0, max_digits=12, decimal_places=2)] = None,
    max_fee: Annotated[Decimal | None, Query(ge=0, max_digits=12, decimal_places=2)] = None,
    min_experience: int | None = Query(default=None, ge=0, le=100),
    consultation_type: str | None = Query(default=None, pattern="^(online|in-person)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    filters = []
    if q:
        filters.append(func.lower(DoctorProfile.full_name).contains(q.lower()))
    if specialization:
        filters.append(func.lower(DoctorProfile.specialization) == specialization.lower())
    if city:
        filters.append(func.lower(DoctorProfile.city) == city.lower())
    if gender:
        filters.append(func.lower(DoctorProfile.gender) == gender.lower())
    if min_fee is not None:
        filters.append(DoctorProfile.fee >= min_fee)
    if max_fee is not None:
        filters.append(DoctorProfile.fee <= max_fee)
    if min_experience is not None:
        filters.append(DoctorProfile.experience_years >= min_experience)
    if consultation_type:
        filters.append(DoctorProfile.consultation_types.contains([consultation_type]))
    statement = (
        public_statement().where(*filters).order_by(DoctorProfile.full_name, DoctorProfile.user_id)
    )
    count = select(func.count()).select_from(statement.subquery())
    total = session.scalar(count) or 0
    items = session.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": items, "page": page, "page_size": page_size, "total": total}


def profile_or_404(user: User) -> DoctorProfile:
    if user.doctor_profile is None or user.doctor_profile.user_id != user.id:
        raise HTTPException(status_code=404, detail="Doctor profile not found")
    return user.doctor_profile


@router.get("/me", response_model=DoctorProfileResponse)
def get_my_profile(user: Annotated[User, Depends(require_doctor)]) -> DoctorProfile:
    return profile_or_404(user)


@router.patch("/me", response_model=DoctorProfileResponse)
def update_my_profile(
    data: DoctorProfileUpdate,
    user: Annotated[User, Depends(require_doctor)],
    session: Annotated[Session, Depends(get_session)],
) -> DoctorProfile:
    profile = profile_or_404(user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    session.commit()
    session.refresh(profile)
    return profile


@router.get("/{doctor_id}", response_model=PublicDoctorProfile)
def get_public_doctor(
    doctor_id: UUID,
    session: Annotated[Session, Depends(get_session)],
) -> DoctorProfile:
    profile = session.scalar(public_statement().where(DoctorProfile.user_id == doctor_id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return profile
