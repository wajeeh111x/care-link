from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SoapReport(Base):
    __tablename__ = "soap_reports"
    __table_args__ = (
        UniqueConstraint("appointment_id", name="uq_soap_primary_appointment"),
        Index("ix_soap_patient", "patient_id"),
    )
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    appointment_id: Mapped[UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT"), nullable=False
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    doctor_id: Mapped[UUID] = mapped_column(
        ForeignKey("doctor_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    subjective: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    objective: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    assessment: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    plan: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default="draft", server_default="draft", nullable=False
    )
    ai_generated: Mapped[bool] = mapped_column(
        default=False, server_default="false", nullable=False
    )
    source_references: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SoapAddendum(Base):
    __tablename__ = "soap_addenda"
    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    report_id: Mapped[UUID] = mapped_column(
        ForeignKey("soap_reports.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
