from datetime import date, datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def valid_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Invalid IANA timezone") from exc
    return value


class AvailabilityBase(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    scheduling_timezone: str = Field(min_length=1, max_length=64)
    is_active: bool = True
    slot_duration_minutes: int = Field(default=30, ge=5, le=240)

    _timezone = field_validator("scheduling_timezone")(valid_timezone)

    @model_validator(mode="after")
    def validate_range(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class AvailabilityCreate(AvailabilityBase):
    pass


class AvailabilityUpdate(BaseModel):
    start_time: time | None = None
    end_time: time | None = None
    scheduling_timezone: str | None = Field(default=None, max_length=64)
    is_active: bool | None = None

    _timezone = field_validator("scheduling_timezone")(lambda v: valid_timezone(v) if v else v)


class AvailabilityResponse(AvailabilityBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class ExceptionCreate(BaseModel):
    start_at: datetime
    end_at: datetime
    scheduling_timezone: str = Field(min_length=1, max_length=64)
    is_available: bool = False
    reason: str | None = Field(default=None, max_length=500)

    _timezone = field_validator("scheduling_timezone")(valid_timezone)

    @model_validator(mode="after")
    def validate_range(self):
        if self.end_at.tzinfo is None or self.end_at.utcoffset() is None:
            raise ValueError("Exception timestamps must include timezone")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class ExceptionResponse(ExceptionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class Slot(BaseModel):
    start_at: datetime
    end_at: datetime
    scheduling_timezone: str
    consultation_type: str


class SlotResponse(BaseModel):
    doctor_id: UUID
    date: date
    slots: list[Slot]
