from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_verified_doctor
from app.db.session import get_session
from app.models import User
from app.services.medical_models import Unavailable, adapter_for, resolve, routes
from app.services.specialties import specialty_for

router = APIRouter(prefix="/medical-models", tags=["Medical models"])
Doctor = Annotated[User, Depends(require_verified_doctor)]
Database = Annotated[Session, Depends(get_session)]


class Capability(BaseModel):
    name: str
    modality: str
    task: str
    available: bool


def specialty(doctor: User):
    profile = doctor.doctor_profile
    if not profile or not profile.specialization:
        raise HTTPException(403, "Doctor specialty required")
    return specialty_for(profile.specialization).slug


@router.get("", response_model=list[Capability])
def capabilities(doctor: Doctor, session: Database):
    try:
        return [
            Capability(
                name=r["name"],
                modality=r["modality"],
                task=r["task"],
                available=adapter_for(r) is not None,
            )
            for r in routes(session, specialty(doctor))
        ]
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Model registry unavailable") from exc


@router.get("/availability", response_model=dict[str, bool])
def availability(
    doctor: Doctor,
    session: Database,
    modality: Annotated[str, Query(min_length=1, max_length=80)],
    task: Annotated[str, Query(min_length=1, max_length=80)],
):
    try:
        resolve(session, specialty(doctor), modality, task)
    except ValueError as exc:
        raise HTTPException(422, "Unsupported task or input") from exc
    except (SQLAlchemyError, Unavailable) as exc:
        raise HTTPException(503, "No verified provider available") from exc
    return {"available": True}
