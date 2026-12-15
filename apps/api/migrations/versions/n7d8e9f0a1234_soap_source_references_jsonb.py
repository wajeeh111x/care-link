"""Align SOAP source references with the JSONB model type."""

import sqlalchemy as sa
from alembic import op

revision = "n7d8e9f0a1234"
down_revision = "m6c7d8e9f012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "soap_reports",
        "source_references",
        existing_type=sa.JSON(),
        type_=sa.dialects.postgresql.JSONB(),
        postgresql_using="source_references::jsonb",
    )


def downgrade() -> None:
    op.alter_column(
        "soap_reports",
        "source_references",
        existing_type=sa.dialects.postgresql.JSONB(),
        type_=sa.JSON(),
        postgresql_using="source_references::json",
    )
