"""add appointment status audit history"""

import sqlalchemy as sa
from alembic import op

revision = "e7a8b9c0d123"
down_revision = "d6f7a8b9c012"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "appointment_status_events",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "appointment_id",
            sa.UUID(),
            sa.ForeignKey("appointments.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("from_status", sa.String(16), nullable=False),
        sa.Column("to_status", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(500)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_appointment_status_events_appointment",
        "appointment_status_events",
        ["appointment_id", "created_at"],
    )


def downgrade():
    op.drop_index(
        "ix_appointment_status_events_appointment", table_name="appointment_status_events"
    )
    op.drop_table("appointment_status_events")
