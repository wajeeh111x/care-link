"""Patient-owned clinical history and appointment-linked consultation records."""

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class MedicalHistoryKind(StrEnum):
    CONDITION = "condition"
    ALLERGY = "allergy"
    MEDICATION = "medication"
    SURGERY = "surgery"
    FAMILY = "family"
    LIFESTYLE = "lifestyle"
    VACCINATION = "vaccination"


class MedicalHistoryProvenance(StrEnum):
    PATIENT_REPORTED = "patient_reported"
    CLINICIAN_DOCUMENTED = "clinician_documented"
    IMPORTED = "imported"
    APPOINTMENT = "appointment"


class MedicationStatus(StrEnum):
    CURRENT = "current"
    PREVIOUS = "previous"


class AllergySeverity(StrEnum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"
    LIFE_THREATENING = "life_threatening"
    UNKNOWN = "unknown"


class MedicalHistoryItem(Base):
    """A structured, auditable patient history entry; details support future RAG indexing."""

    __tablename__ = "medical_history_items"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('condition', 'allergy', 'medication', 'surgery', 'family', "
            "'lifestyle', 'vaccination')",
            name="ck_medical_history_kind",
        ),
        CheckConstraint(
            "provenance IN ('patient_reported', 'clinician_documented', 'imported', 'appointment')",
            name="ck_medical_history_provenance",
        ),
        CheckConstraint("length(trim(name)) > 0", name="ck_medical_history_name"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_medical_history_date_order",
        ),
        CheckConstraint(
            "(kind = 'allergy' AND severity IS NOT NULL AND reaction IS NOT NULL "
            "AND length(trim(reaction)) > 0) "
            "OR (kind <> 'allergy' AND severity IS NULL AND reaction IS NULL)",
            name="ck_medical_history_allergy_fields",
        ),
        CheckConstraint(
            "severity IS NULL OR severity IN ('mild', 'moderate', 'severe', "
            "'life_threatening', 'unknown')",
            name="ck_medical_history_severity",
        ),
        CheckConstraint(
            "(kind = 'medication' AND medication_status IS NOT NULL "
            "AND dosage IS NOT NULL AND frequency IS NOT NULL "
            "AND length(trim(dosage)) > 0 AND length(trim(frequency)) > 0) "
            "OR (kind <> 'medication' AND medication_status IS NULL "
            "AND dosage IS NULL AND frequency IS NULL)",
            name="ck_medical_history_medication_fields",
        ),
        CheckConstraint(
            "medication_status IS NULL OR medication_status IN ('current', 'previous')",
            name="ck_medical_history_medication_status",
        ),
        CheckConstraint(
            "(archived_at IS NULL AND archived_by IS NULL) OR "
            "(archived_at IS NOT NULL AND archived_by IS NOT NULL)",
            name="ck_medical_history_archive_metadata",
        ),
        Index("ix_medical_history_patient_kind", "patient_id", "kind"),
        Index("ix_medical_history_patient_dates", "patient_id", "start_date", "end_date"),
        Index("ix_medical_history_source_appointment", "source_appointment_id"),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    details: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSONB),
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    severity: Mapped[str | None] = mapped_column(String(24))
    reaction: Mapped[str | None] = mapped_column(String(500))
    medication_status: Mapped[str | None] = mapped_column(String(16))
    dosage: Mapped[str | None] = mapped_column(String(160))
    frequency: Mapped[str | None] = mapped_column(String(160))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    recorded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(500))
    source_appointment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    patient = relationship("PatientProfile", back_populates="medical_history_items")
    author = relationship("User", foreign_keys=[recorded_by])
    archive_actor = relationship("User", foreign_keys=[archived_by])


class MedicalHistoryAuditEvent(Base):
    """Append-only before/after audit snapshots for history item changes."""

    __tablename__ = "medical_history_audit_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('created', 'updated', 'archived')", name="ck_medical_history_event_type"
        ),
        CheckConstraint(
            "(event_type = 'created' AND before_state IS NULL AND after_state IS NOT NULL) OR "
            "(event_type = 'updated' AND before_state IS NOT NULL AND after_state IS NOT NULL) OR "
            "(event_type = 'archived' AND before_state IS NOT NULL AND after_state IS NOT NULL)",
            name="ck_medical_history_audit_states",
        ),
        Index("ix_medical_history_audit_item_time", "history_item_id", "created_at"),
        Index("ix_medical_history_audit_actor", "actor_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    history_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("medical_history_items.id", ondelete="RESTRICT"), nullable=False
    )
    actor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    before_state: Mapped[dict | None] = mapped_column(JSONB)
    after_state: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    history_item = relationship("MedicalHistoryItem")
    actor = relationship("User")


class ConsultationHistory(Base):
    """A visit history entry whose patient and doctor must match its appointment."""

    __tablename__ = "consultation_history"
    __table_args__ = (
        UniqueConstraint("appointment_id", name="uq_consultation_history_appointment"),
        ForeignKeyConstraint(
            ["appointment_id", "patient_id", "doctor_id"],
            ["appointments.id", "appointments.patient_id", "appointments.doctor_id"],
            ondelete="RESTRICT",
            name="fk_consultation_history_appointment_participants",
        ),
        ForeignKeyConstraint(["patient_id"], ["patient_profiles.user_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["doctor_id"], ["doctor_profiles.user_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="RESTRICT"),
        CheckConstraint("length(trim(reason_for_visit)) > 0", name="ck_consultation_reason"),
        CheckConstraint(
            "provenance IN ('patient_reported', 'clinician_documented', 'imported', 'appointment')",
            name="ck_consultation_provenance",
        ),
        Index("ix_consultation_history_patient_time", "patient_id", "consulted_at"),
        Index("ix_consultation_history_doctor_time", "doctor_id", "consulted_at"),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    appointment_id: Mapped[UUID] = mapped_column(nullable=False)
    patient_id: Mapped[UUID] = mapped_column(nullable=False)
    doctor_id: Mapped[UUID] = mapped_column(nullable=False)
    consulted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason_for_visit: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[UUID] = mapped_column(nullable=False)
    provenance: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    appointment = relationship("Appointment", back_populates="consultation_history", viewonly=True)
    patient = relationship("PatientProfile", back_populates="consultation_history")
    doctor = relationship("DoctorProfile", back_populates="consultation_history")
    author = relationship("User", foreign_keys=[recorded_by])
