"""add document category, filename and processing status"""

import sqlalchemy as sa
from alembic import op

revision = "i2e3f4a5b678"
down_revision = "h1d2e3f4a567"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "patient_documents",
        sa.Column("category", sa.String(64), server_default="other", nullable=False),
    )
    op.add_column(
        "patient_documents",
        sa.Column("original_filename", sa.String(255), server_default="document", nullable=False),
    )
    op.add_column(
        "patient_documents",
        sa.Column("processing_status", sa.String(16), server_default="processed", nullable=False),
    )
    op.create_check_constraint(
        "ck_patient_document_category", "patient_documents", "length(trim(category)) > 0"
    )
    op.create_check_constraint(
        "ck_patient_document_processing_status",
        "patient_documents",
        "processing_status IN ('processed', 'needs_review', 'failed')",
    )


def downgrade():
    op.drop_constraint("ck_patient_document_processing_status", "patient_documents", type_="check")
    op.drop_constraint("ck_patient_document_category", "patient_documents", type_="check")
    op.drop_column("patient_documents", "processing_status")
    op.drop_column("patient_documents", "original_filename")
    op.drop_column("patient_documents", "category")
