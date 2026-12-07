"""add doctor verification audit decisions"""

import sqlalchemy as sa
from alembic import op

revision = "9b7c4d2e1f00"
down_revision = "8e3f1a7b2c4d"
branch_labels = None
depends_on = None


def upgrade():
    decision = sa.Enum("approved", "rejected", name="verification_decision", native_enum=False)
    op.create_table(
        "doctor_verification_decisions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("doctor_id", sa.Uuid(), nullable=False),
        sa.Column("admin_id", sa.Uuid(), nullable=False),
        sa.Column("decision", decision, nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctor_profiles.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_verification_decisions_doctor", "doctor_verification_decisions", ["doctor_id"]
    )
    op.create_index(
        "ix_verification_decisions_admin", "doctor_verification_decisions", ["admin_id"]
    )


def downgrade():
    op.drop_index("ix_verification_decisions_admin", table_name="doctor_verification_decisions")
    op.drop_index("ix_verification_decisions_doctor", table_name="doctor_verification_decisions")
    op.drop_table("doctor_verification_decisions")
