"""Explicit public registration inputs; privilege fields are never accepted."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator

from app.services.specialties import is_known


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, hide_input_in_errors=True)

    full_name: str = Field(min_length=1, max_length=200)
    gender: str | None = Field(default=None, min_length=1, max_length=40)
    city: str | None = Field(default=None, min_length=1, max_length=120)


class PatientRegistrationProfile(ProfileInput):
    dob: date | None = None
    phone: str | None = Field(default=None, min_length=1, max_length=32)
    blood_group: Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] | None = None
    emergency_contact: str | None = Field(default=None, min_length=1, max_length=300)

    @field_validator("dob")
    @classmethod
    def past_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value > datetime.now(UTC).date():
            raise ValueError("Birth date cannot be in the future")
        return value


class DoctorRegistrationProfile(ProfileInput):
    specialization: str | None = Field(default=None, min_length=1, max_length=160)
    specialization_description: str | None = Field(default=None, min_length=2, max_length=160)

    @field_validator("specialization")
    @classmethod
    def valid_specialization(cls, value: str | None) -> str | None:
        if value is not None and not is_known(value):
            raise ValueError("Choose a listed specialty or Other")
        return value

    license_no: str = Field(min_length=1, max_length=120)
    qualifications: str | None = Field(default=None, min_length=1, max_length=2000)
    experience_years: int = Field(default=0, ge=0, le=100, strict=True)
    fee: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    consultation_types: list[Literal["online", "in-person"]] = Field(
        default_factory=list, max_length=2
    )
    clinic: str | None = Field(default=None, min_length=1, max_length=200)
    bio: str | None = Field(default=None, min_length=1, max_length=4000)


class RegistrationBase(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    email: EmailStr = Field(max_length=320)
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def valid_password(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if not raw.strip() or "\x00" in raw:
            raise ValueError("Invalid password")
        try:
            raw.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Invalid password") from None
        return value


class PatientRegistration(RegistrationBase):
    role: Literal["patient"]
    profile: PatientRegistrationProfile


class DoctorRegistration(RegistrationBase):
    role: Literal["doctor"]
    profile: DoctorRegistrationProfile


RegistrationRequest = Annotated[
    PatientRegistration | DoctorRegistration, Field(discriminator="role")
]


class RegistrationResponse(BaseModel):
    id: UUID
    email: str
    role: Literal["patient", "doctor"]
    is_active: bool
    created_at: datetime
    verification_status: Literal["pending"] | None
