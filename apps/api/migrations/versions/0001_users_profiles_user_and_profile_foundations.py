"""user and profile foundations"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_users_profiles"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "patient",
                "doctor",
                "admin",
                name="user_role",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "email = lower(trim(email)) AND position('@' in email) > 1",
            name="ck_users_email_normalized",
        ),
        sa.CheckConstraint(
            "length(trim(password_hash)) > 0", name="ck_users_password_hash_nonempty"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("id", "role", name="uq_users_id_role"),
    )
    op.create_table(
        "doctor_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("user_role", sa.String(length=7), server_default="doctor", nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("gender", sa.String(length=40), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("qualifications", sa.Text(), nullable=True),
        sa.Column("license_no", sa.String(length=120), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "verified",
                "rejected",
                name="doctor_verification_status",
                native_enum=False,
                create_constraint=True,
            ),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("experience_years", sa.Integer(), server_default="0", nullable=False),
        sa.Column("fee", sa.Numeric(precision=12, scale=2), server_default="0", nullable=False),
        sa.Column(
            "consultation_types",
            postgresql.ARRAY(sa.String(length=16)),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("clinic", sa.String(length=200), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column(
            "rating_avg", sa.Numeric(precision=3, scale=2), server_default="0", nullable=False
        ),
        sa.Column("rating_count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "consultation_types <@ ARRAY['online','in-person']::varchar[]",
            name="ck_doctor_consultation_types",
        ),
        sa.CheckConstraint("user_role = 'doctor'", name="ck_doctor_role"),
        sa.CheckConstraint("experience_years >= 0", name="ck_doctor_experience"),
        sa.CheckConstraint("fee >= 0", name="ck_doctor_fee"),
        sa.CheckConstraint("length(trim(full_name)) > 0", name="ck_doctor_name"),
        sa.CheckConstraint("length(trim(license_no)) > 0", name="ck_doctor_license"),
        sa.CheckConstraint(
            "rating_avg BETWEEN 0 AND 5 AND rating_count >= 0", name="ck_doctor_rating"
        ),
        sa.ForeignKeyConstraint(
            ["user_id", "user_role"],
            ["users.id", "users.role"],
            name="fk_doctor_user_role",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index("ix_doctor_status_city", "doctor_profiles", ["status", "city"], unique=False)
    op.create_table(
        "patient_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("user_role", sa.String(length=7), server_default="patient", nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("dob", sa.Date(), nullable=True),
        sa.Column("gender", sa.String(length=40), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=True),
        sa.Column("city", sa.String(length=120), nullable=True),
        sa.Column("blood_group", sa.String(length=3), nullable=True),
        sa.Column("emergency_contact", sa.String(length=300), nullable=True),
        sa.CheckConstraint(
            "blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')",
            name="ck_patient_blood_group",
        ),
        sa.CheckConstraint("user_role = 'patient'", name="ck_patient_role"),
        sa.CheckConstraint("length(trim(full_name)) > 0", name="ck_patient_name"),
        sa.ForeignKeyConstraint(
            ["user_id", "user_role"],
            ["users.id", "users.role"],
            name="fk_patient_user_role",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade():
    op.drop_table("patient_profiles")
    op.drop_index("ix_doctor_status_city", table_name="doctor_profiles")
    op.drop_table("doctor_profiles")
    op.drop_table("users")
