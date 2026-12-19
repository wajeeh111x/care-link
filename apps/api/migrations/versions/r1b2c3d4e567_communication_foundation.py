"""Add durable communication call history."""

import sqlalchemy as sa
from alembic import op

revision = "r1b2c3d4e567"
down_revision = "q0a1b2c3d456"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "call_history",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("caller_id", sa.UUID(), nullable=False),
        sa.Column("receiver_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(8), server_default="audio", nullable=False),
        sa.Column("status", sa.String(16), server_default="ringing", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("duration_seconds", sa.Integer()),
        sa.ForeignKeyConstraint(["conversation_id"], ["direct_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["caller_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["receiver_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_call_history_conversation_started", "call_history", ["conversation_id", "started_at"])
    op.create_index("ix_call_history_caller_started", "call_history", ["caller_id", "started_at"])


def downgrade():
    op.drop_index("ix_call_history_caller_started", table_name="call_history")
    op.drop_index("ix_call_history_conversation_started", table_name="call_history")
    op.drop_table("call_history")
