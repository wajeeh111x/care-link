"""add doctor specialization"""

import sqlalchemy as sa
from alembic import op

revision = "8e3f1a7b2c4d"
down_revision = "67f8c623a05f"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("doctor_profiles", sa.Column("specialization", sa.String(length=160)))


def downgrade():
    op.drop_column("doctor_profiles", "specialization")
