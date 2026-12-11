"""add private patient document metadata"""

import sqlalchemy as sa
from alembic import op

revision = "h1d2e3f4a567"
down_revision = "g9c0d1e2f345"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "patient_documents",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "patient_id",
            sa.UUID(),
            sa.ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "appointment_id", sa.UUID(), sa.ForeignKey("appointments.id", ondelete="RESTRICT")
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("file_key", sa.String(40), nullable=False),
        sa.Column("mime_type", sa.String(32), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("extracted_text", sa.Text()),
        sa.Column(
            "uploaded_by",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("archived_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.UniqueConstraint("file_key", name="uq_patient_document_file_key"),
        sa.CheckConstraint("length(trim(title)) > 0", name="ck_patient_document_title"),
        sa.CheckConstraint(
            "mime_type IN ('application/pdf', 'image/jpeg', 'image/png')",
            name="ck_patient_document_mime",
        ),
        sa.CheckConstraint(
            "file_size_bytes BETWEEN 1 AND 52428800", name="ck_patient_document_size"
        ),
        sa.CheckConstraint(
            "length(sha256) = 64 AND sha256 ~ '^[0-9a-f]{64}$'",
            name="ck_patient_document_sha256",
        ),
        sa.CheckConstraint(
            "file_key ~ '^[0-9a-f]{32}[.](pdf|jpg|png)$'",
            name="ck_patient_document_file_key",
        ),
        sa.CheckConstraint(
            "(archived_at IS NULL AND archived_by IS NULL) OR "
            "(archived_at IS NOT NULL AND archived_by IS NOT NULL)",
            name="ck_patient_document_archive_metadata",
        ),
    )
    op.create_index(
        "ix_patient_documents_patient_uploaded", "patient_documents", ["patient_id", "uploaded_at"]
    )
    op.create_index("ix_patient_documents_appointment", "patient_documents", ["appointment_id"])


def downgrade():
    raise RuntimeError("Downgrade would delete private patient documents and is not supported.")
