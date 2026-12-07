from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import VerificationDecision
from app.schemas.doctor_profiles import DoctorProfileResponse


class DoctorListItem(DoctorProfileResponse):
    pass


class VerificationDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str | None = Field(default=None, min_length=1, max_length=2000)


class VerificationDecisionResponse(BaseModel):
    doctor_id: UUID
    decision: VerificationDecision
    reason: str | None
    admin_id: UUID
    created_at: datetime


class DoctorListResponse(BaseModel):
    items: list[DoctorListItem]
    page: int
    page_size: int
    total: int
