"""Add private chat media and transient call signaling."""

import sqlalchemy as sa
from alembic import op

revision = "q0a1b2c3d456"
down_revision = "p9f0a1b2c345"
branch_labels = depends_on = None
depends_on = None


def upgrade():
    op.add_column("direct_messages", sa.Column("media", sa.LargeBinary()))
    op.add_column("direct_messages", sa.Column("media_type", sa.String(40)))
    op.add_column("direct_conversations", sa.Column("call_state", sa.JSON()))


def downgrade():
    op.drop_column("direct_conversations", "call_state")
    op.drop_column("direct_messages", "media_type")
    op.drop_column("direct_messages", "media")
