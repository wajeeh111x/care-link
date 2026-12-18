from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import VerificationStatus


class DoctorProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    specialization: str | None = Field(default=None, min_length=1, max_length=160)
    qualifications: str | None = Field(default=None, min_length=1, max_length=2000)
    experience_years: int | None = Field(default=None, ge=0, le=100, strict=True)
    city: str | None = Field(default=None, min_length=1, max_length=120)
    gender: str | None = Field(default=None, min_length=1, max_length=40)
    fee: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    consultation_types: list[Literal["online", "in-person"]] | None = Field(
        default=None, max_length=2
    )
    clinic: str | None = Field(default=None, min_length=1, max_length=200)
    bio: str | None = Field(default=None, min_length=1, max_length=4000)

    @field_validator("consultation_types")
    @classmethod
    def unique_consultation_types(cls, value):
        if value is not None and len(set(value)) != len(value):
            raise ValueError("Consultation types must be unique")
        return value


class DoctorProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    full_name: str
    specialization: str | None
    specialty_slug: str | None = None
    specialty_name: str | None = None
    gender: str | None
    qualifications: str | None
    license_no: str
    status: VerificationStatus
    experience_years: int
    fee: Decimal
    consultation_types: list[str]
    city: str | None
    clinic: str | None
    bio: str | None
    rating_avg: Decimal
    rating_count: int


class PublicDoctorProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    full_name: str
    specialization: str | None
    specialty_slug: str | None = None
    specialty_name: str | None = None
    gender: str | None
    qualifications: str | None
    experience_years: int
    fee: Decimal
    consultation_types: list[str]
    city: str | None
    clinic: str | None
    bio: str | None
    rating_avg: Decimal
    rating_count: int


class PublicDoctorDirectory(BaseModel):
    items: list[PublicDoctorProfile]
    page: int
    page_size: int
    total: int


class LinkedPatient(BaseModel):
    patient_id: UUID
    full_name: str
    latest_appointment_at: datetime
    latest_appointment_id: UUID
    latest_appointment_status: str
