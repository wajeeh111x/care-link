from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import DoctorProfile, User, UserRole, VerificationStatus
from app.schemas.specialties import SpecialtyCategory
from app.services.specialties import SPECIALTIES, specialty_for

router = APIRouter(prefix="/specialties", tags=["Doctor specialties"])


@router.get("", response_model=list[SpecialtyCategory])
def list_specialties(session: Annotated[Session, Depends(get_session)]):
    rows = session.execute(
        select(DoctorProfile.specialization, func.count(DoctorProfile.user_id))
        .join(User, User.id == DoctorProfile.user_id)
        .where(
            User.role == UserRole.DOCTOR,
            User.is_active.is_(True),
            DoctorProfile.status == VerificationStatus.VERIFIED,
        )
        .group_by(DoctorProfile.specialization)
    ).all()
    counts = {}
    for specialization, count in rows:
        item = specialty_for(specialization)
        counts[item.slug] = counts.get(item.slug, 0) + count
    return [
        SpecialtyCategory(
            id=item.slug,
            name=item.name,
            specialization=item.specialization,
            slug=item.slug,
            description=item.description,
            icon=item.icon,
            verified_doctor_count=counts.get(item.slug, 0),
            active=True,
            display_order=item.order,
        )
        for item in SPECIALTIES
    ]
