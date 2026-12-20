"""Reconcile the development-only initial communication schema."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "u4e5f6a7b890"
down_revision = "t3d4e5f6a789"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_context().as_sql:
        return
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    if inspector.has_table("communication_settings"):
        return
    op.create_table(
        "communication_settings",
        sa.Column(
            "user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("avatar_key", sa.String(36)),
        sa.Column("notification_preferences", JSONB()),
    )
    connection.execute(sa.text(
        "INSERT INTO communication_settings (user_id, avatar_key, notification_preferences) "
        "SELECT id, avatar_key, notification_preferences FROM users "
        "WHERE avatar_key IS NOT NULL OR notification_preferences IS NOT NULL"
    ))
    op.drop_column("users", "avatar_key")
    op.drop_column("users", "notification_preferences")


def downgrade():
    # The previous revision's canonical schema already has this table.
    pass
