from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AppointmentCreate(BaseModel):
    doctor_id: UUID
    start_at: datetime
    consultation_type: str = Field(pattern="^(online|in-person)$")
    duration_minutes: int = Field(ge=5, le=240)

    @field_validator("start_at")
    @classmethod
    def timezone_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("start_at must include timezone")
        return value.astimezone(UTC)


class AppointmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    patient_id: UUID
    doctor_id: UUID
    start_at: datetime
    end_at: datetime
    duration_minutes: int
    scheduling_timezone: str
    status: str
    consultation_type: str
    created_at: datetime
    updated_at: datetime
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None


class AppointmentPage(BaseModel):
    items: list[AppointmentResponse]
    page: int
    page_size: int
    total: int


class AppointmentTransition(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
