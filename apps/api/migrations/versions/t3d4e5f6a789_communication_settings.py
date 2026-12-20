"""Store private avatar references and notification preferences."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "t3d4e5f6a789"
down_revision = "s2c3d4e5f678"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "communication_settings",
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("avatar_key", sa.String(36)),
        sa.Column("notification_preferences", JSONB()),
    )
    op.create_index(
        "ix_call_history_receiver_status_started",
        "call_history",
        ["receiver_id", "status", "started_at"],
    )


def downgrade():
    op.drop_index("ix_call_history_receiver_status_started", table_name="call_history")
    op.drop_table("communication_settings")
