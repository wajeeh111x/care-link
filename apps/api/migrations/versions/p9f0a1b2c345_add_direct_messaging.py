"""Add appointment-authorized doctor/patient messaging."""

import sqlalchemy as sa
from alembic import op

revision = "p9f0a1b2c345"
down_revision = "o8e9f0a1b234"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "direct_conversations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("typing_user_id", sa.UUID(), nullable=True),
        sa.Column("typing_until", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctor_profiles.user_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient_profiles.user_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["typing_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("doctor_id", "patient_id", name="uq_direct_conversation_participants"),
    )
    op.create_index(
        "ix_direct_conversations_patient_updated", "direct_conversations", ["patient_id", "updated_at"]
    )
    op.create_index(
        "ix_direct_conversations_doctor_updated", "direct_conversations", ["doctor_id", "updated_at"]
    )
    op.create_table(
        "direct_messages",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("sender_id", sa.UUID(), nullable=False),
        sa.Column("client_message_id", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["conversation_id"], ["direct_conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("conversation_id", "client_message_id", name="uq_direct_message_client_id"),
    )
    op.create_index(
        "ix_direct_messages_conversation_created", "direct_messages", ["conversation_id", "created_at"]
    )
    op.create_index(
        "ix_direct_messages_conversation_unread", "direct_messages", ["conversation_id", "read_at"]
    )


def downgrade() -> None:
    op.drop_table("direct_messages")
    op.drop_index("ix_direct_conversations_doctor_updated", table_name="direct_conversations")
    op.drop_index("ix_direct_conversations_patient_updated", table_name="direct_conversations")
    op.drop_table("direct_conversations")
