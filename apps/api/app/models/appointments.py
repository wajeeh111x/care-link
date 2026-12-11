"""Scheduling foundation models; all appointment instants are stored in UTC."""

from datetime import datetime, time
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
    literal_column,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AppointmentStatus(StrEnum):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class ConsultationType(StrEnum):
    ONLINE = "online"
    IN_PERSON = "in-person"


ACTIVE_STATUSES = ("requested", "confirmed", "in_progress")


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("id", "patient_id", "doctor_id", name="uq_appointments_id_patient_doctor"),
        CheckConstraint("end_at > start_at", name="ck_appointment_time_order"),
        CheckConstraint(
            "duration_minutes > 0 AND duration_minutes <= 1440", name="ck_appointment_duration"
        ),
        Index("ix_appointments_doctor_start", "doctor_id", "start_at"),
        Index("ix_appointments_patient_start", "patient_id", "start_at"),
        ExcludeConstraint(
            ("doctor_id", "="),
            (literal_column("tstzrange(start_at, end_at, '[)')"), "&&"),
            where=text("status IN ('requested','confirmed','in_progress')"),
            name="ex_appointments_doctor_active_overlap",
        ),
        ExcludeConstraint(
            ("patient_id", "="),
            (literal_column("tstzrange(start_at, end_at, '[)')"), "&&"),
            where=text("status IN ('requested','confirmed','in_progress')"),
            name="ex_appointments_patient_active_overlap",
        ),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    doctor_id: Mapped[UUID] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduling_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        String(16), nullable=False, default=AppointmentStatus.REQUESTED, server_default="requested"
    )
    consultation_type: Mapped[ConsultationType] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    patient = relationship("PatientProfile", foreign_keys=[patient_id])
    doctor = relationship("DoctorProfile", foreign_keys=[doctor_id])
    consultation_history = relationship(
        "ConsultationHistory", back_populates="appointment", uselist=False, viewonly=True
    )


class AppointmentStatusEvent(Base):
    __tablename__ = "appointment_status_events"
    __table_args__ = (
        Index("ix_appointment_status_events_appointment", "appointment_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    appointment_id: Mapped[UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT"), nullable=False
    )
    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    from_status: Mapped[str] = mapped_column(String(16), nullable=False)
    to_status: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DoctorAvailability(Base):
    __tablename__ = "doctor_availability"
    __table_args__ = (
        UniqueConstraint(
            "doctor_id", "weekday", "start_time", "end_time", name="uq_doctor_weekly_availability"
        ),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_availability_weekday"),
        CheckConstraint("end_time > start_time", name="ck_availability_time_order"),
        Index("ix_availability_doctor_weekday", "doctor_id", "weekday"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    doctor_id: Mapped[UUID] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False
    )
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    scheduling_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    slot_duration_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default="30"
    )


class AvailabilityException(Base):
    __tablename__ = "availability_exceptions"
    __table_args__ = (
        CheckConstraint("end_at > start_at", name="ck_exception_time_order"),
        Index("ix_availability_exceptions_doctor_start", "doctor_id", "start_at"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    doctor_id: Mapped[UUID] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduling_timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    reason: Mapped[str | None] = mapped_column(String(500))
