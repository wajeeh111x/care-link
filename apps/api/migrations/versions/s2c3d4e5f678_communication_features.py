"""Add communication reactions, notifications, presence and preferences."""

import sqlalchemy as sa
from alembic import op

revision = "s2c3d4e5f678"
down_revision = "r1b2c3d4e567"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("direct_messages", sa.Column("file_name", sa.String(180)))
    op.add_column("direct_messages", sa.Column("file_size", sa.Integer()))
    op.add_column("direct_messages", sa.Column("reply_to_id", sa.UUID()))
    op.add_column("direct_messages", sa.Column("edited_at", sa.DateTime(timezone=True)))
    op.add_column("direct_messages", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.create_foreign_key("fk_direct_messages_reply", "direct_messages", "direct_messages", ["reply_to_id"], ["id"], ondelete="SET NULL")
    op.create_table(
        "message_reactions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("message_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("reaction", sa.String(8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["message_id"], ["direct_messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("message_id", "user_id", name="uq_message_reaction_user"),
    )
    op.create_table(
        "user_presence",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("state", sa.String(12), server_default="online", nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("hide_last_seen", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_table(
        "conversation_preferences",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("pinned", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("muted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["direct_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("conversation_id", "user_id", name="uq_conversation_pref_user"),
    )
    op.create_table(
        "notification_events",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("conversation_id", sa.UUID()),
        sa.Column("message_id", sa.UUID()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["conversation_id"], ["direct_conversations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["message_id"], ["direct_messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_events_user_created", "notification_events", ["user_id", "created_at"])


def downgrade():
    op.drop_index("ix_notification_events_user_created", table_name="notification_events")
    op.drop_table("notification_events")
    op.drop_table("conversation_preferences")
    op.drop_table("user_presence")
    op.drop_table("message_reactions")
    op.drop_constraint("fk_direct_messages_reply", "direct_messages", type_="foreignkey")
    for name in ("deleted_at", "edited_at", "reply_to_id", "file_size", "file_name"):
        op.drop_column("direct_messages", name)
