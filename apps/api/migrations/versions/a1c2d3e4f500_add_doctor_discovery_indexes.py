"""add doctor discovery indexes"""

from alembic import op

revision = "a1c2d3e4f500"
down_revision = "9b7c4d2e1f00"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_doctor_discovery_filters",
        "doctor_profiles",
        ["status", "specialization", "city", "gender", "fee", "experience_years"],
    )


def downgrade():
    op.drop_index("ix_doctor_discovery_filters", table_name="doctor_profiles")
