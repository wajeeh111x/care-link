"""Private patient document metadata; document bytes live outside static assets."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PatientDocument(Base):
    __tablename__ = "patient_documents"
    __table_args__ = (
        UniqueConstraint("file_key", name="uq_patient_document_file_key"),
        CheckConstraint("length(trim(title)) > 0", name="ck_patient_document_title"),
        CheckConstraint("length(trim(category)) > 0", name="ck_patient_document_category"),
        CheckConstraint(
            "processing_status IN ('processed', 'needs_review', 'failed')",
            name="ck_patient_document_processing_status",
        ),
        CheckConstraint(
            "mime_type IN ('application/pdf', 'image/jpeg', 'image/png')",
            name="ck_patient_document_mime",
        ),
        CheckConstraint("file_size_bytes BETWEEN 1 AND 52428800", name="ck_patient_document_size"),
        CheckConstraint(
            "length(sha256) = 64 AND sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_patient_document_sha256",
        ),
        CheckConstraint(
            "file_key ~ '^[0-9a-f]{32}[.](pdf|jpg|png)$'", name="ck_patient_document_file_key"
        ),
        CheckConstraint(
            "(archived_at IS NULL AND archived_by IS NULL) OR "
            "(archived_at IS NOT NULL AND archived_by IS NOT NULL)",
            name="ck_patient_document_archive_metadata",
        ),
        Index("ix_patient_documents_patient_uploaded", "patient_id", "uploaded_at"),
        Index("ix_patient_documents_appointment", "appointment_id"),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[UUID] = mapped_column(
        ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"), nullable=False
    )
    appointment_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="other", server_default="other"
    )
    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False, default="document", server_default="document"
    )
    file_key: Mapped[str] = mapped_column(String(40), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    processing_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="processed", server_default="processed"
    )
    uploaded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))

    patient = relationship("PatientProfile", back_populates="documents")
    uploader = relationship("User", foreign_keys=[uploaded_by])
    archive_actor = relationship("User", foreign_keys=[archived_by])
