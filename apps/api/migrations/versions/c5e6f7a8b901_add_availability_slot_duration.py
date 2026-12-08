"""add configurable availability slot duration"""

import sqlalchemy as sa
from alembic import op

revision = "c5e6f7a8b901"
down_revision = "b4d5e6f7a801"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "doctor_availability",
        sa.Column("slot_duration_minutes", sa.Integer(), server_default="30", nullable=False),
    )
    op.create_check_constraint(
        "ck_availability_slot_duration",
        "doctor_availability",
        "slot_duration_minutes BETWEEN 5 AND 240",
    )


def downgrade():
    op.drop_constraint("ck_availability_slot_duration", "doctor_availability", type_="check")
    op.drop_column("doctor_availability", "slot_duration_minutes")
