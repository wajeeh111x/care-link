"""Account persistence only; never serialize ORM users as public responses."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.documents import PatientDocument
    from app.models.medical_history import ConsultationHistory, MedicalHistoryItem


class UserRole(StrEnum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class VerificationDecision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


def enum_type(enum, name):
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda cls: [item.value for item in cls],
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("id", "role", name="uq_users_id_role"),
        CheckConstraint(
            "email = lower(trim(email)) AND position('@' in email) > 1",
            name="ck_users_email_normalized",
        ),
        CheckConstraint("length(trim(password_hash)) > 0", name="ck_users_password_hash_nonempty"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(Text, deferred=True, deferred_raiseload=True)
    role: Mapped[UserRole] = mapped_column(enum_type(UserRole, "user_role"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    patient_profile: Mapped["PatientProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    doctor_profile: Mapped["DoctorProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self):
        return f"User(id={self.id!r})"


class CommunicationSettings(Base):
    __tablename__ = "communication_settings"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    avatar_key: Mapped[str | None] = mapped_column(String(36))
    notification_preferences: Mapped[dict | None] = mapped_column(JSONB)


class PatientProfile(Base):
    __tablename__ = "patient_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "user_role"],
            ["users.id", "users.role"],
            ondelete="CASCADE",
            name="fk_patient_user_role",
        ),
        CheckConstraint("user_role = 'patient'", name="ck_patient_role"),
        CheckConstraint("length(trim(full_name)) > 0", name="ck_patient_name"),
        CheckConstraint(
            "blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')",
            name="ck_patient_blood_group",
        ),
    )
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_role: Mapped[str] = mapped_column(String(7), default="patient", server_default="patient")
    full_name: Mapped[str] = mapped_column(String(200))
    dob: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(40))
    phone: Mapped[str | None] = mapped_column(String(32))
    city: Mapped[str | None] = mapped_column(String(120))
    blood_group: Mapped[str | None] = mapped_column(String(3))
    emergency_contact: Mapped[str | None] = mapped_column(String(300))
    user: Mapped[User] = relationship(back_populates="patient_profile")
    medical_history_items: Mapped[list["MedicalHistoryItem"]] = relationship(
        back_populates="patient", passive_deletes=True
    )
    consultation_history: Mapped[list["ConsultationHistory"]] = relationship(
        back_populates="patient", passive_deletes=True
    )
    documents: Mapped[list["PatientDocument"]] = relationship(
        back_populates="patient", passive_deletes=True
    )


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "user_role"],
            ["users.id", "users.role"],
            ondelete="CASCADE",
            name="fk_doctor_user_role",
        ),
        CheckConstraint("user_role = 'doctor'", name="ck_doctor_role"),
        CheckConstraint("length(trim(full_name)) > 0", name="ck_doctor_name"),
        CheckConstraint("length(trim(license_no)) > 0", name="ck_doctor_license"),
        CheckConstraint("experience_years >= 0", name="ck_doctor_experience"),
        CheckConstraint("fee >= 0", name="ck_doctor_fee"),
        CheckConstraint(
            "rating_avg BETWEEN 0 AND 5 AND rating_count >= 0", name="ck_doctor_rating"
        ),
        CheckConstraint(
            "consultation_types <@ ARRAY['online','in-person']::varchar[]",
            name="ck_doctor_consultation_types",
        ),
        Index("ix_doctor_status_city", "status", "city"),
        Index(
            "ix_doctor_discovery_filters",
            "status",
            "specialization",
            "city",
            "gender",
            "fee",
            "experience_years",
        ),
    )
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_role: Mapped[str] = mapped_column(String(7), default="doctor", server_default="doctor")
    full_name: Mapped[str] = mapped_column(String(200))
    specialization: Mapped[str | None] = mapped_column(String(160))
    gender: Mapped[str | None] = mapped_column(String(40))
    photo_url: Mapped[str | None] = mapped_column(Text)
    qualifications: Mapped[str | None] = mapped_column(Text)
    license_no: Mapped[str] = mapped_column(String(120))
    status: Mapped[VerificationStatus] = mapped_column(
        enum_type(VerificationStatus, "doctor_verification_status"),
        default=VerificationStatus.PENDING,
        server_default="pending",
    )
    experience_years: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, server_default="0")
    consultation_types: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), default=list, server_default=text("'{}'")
    )
    city: Mapped[str | None] = mapped_column(String(120))
    clinic: Mapped[str | None] = mapped_column(String(200))
    bio: Mapped[str | None] = mapped_column(Text)
    rating_avg: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=0, server_default="0")
    rating_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    user: Mapped[User] = relationship(back_populates="doctor_profile")
    consultation_history: Mapped[list["ConsultationHistory"]] = relationship(
        back_populates="doctor", passive_deletes=True
    )


class DoctorVerificationDecision(Base):
    __tablename__ = "doctor_verification_decisions"
    __table_args__ = (
        Index("ix_verification_decisions_admin", "admin_id"),
        Index("ix_verification_decisions_doctor", "doctor_id"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    doctor_id: Mapped[UUID] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE")
    )
    admin_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decision: Mapped[VerificationDecision] = mapped_column(
        enum_type(VerificationDecision, "verification_decision")
    )
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
