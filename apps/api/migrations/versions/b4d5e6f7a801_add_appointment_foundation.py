"""add appointment and availability foundation"""

import sqlalchemy as sa
from alembic import op

revision = "b4d5e6f7a801"
down_revision = "a1c2d3e4f500"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "doctor_availability",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "doctor_id",
            sa.UUID(),
            sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("scheduling_timezone", sa.String(64), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_availability_weekday"),
        sa.CheckConstraint("end_time > start_time", name="ck_availability_time_order"),
        sa.UniqueConstraint(
            "doctor_id", "weekday", "start_time", "end_time", name="uq_doctor_weekly_availability"
        ),
    )
    op.create_index(
        "ix_availability_doctor_weekday", "doctor_availability", ["doctor_id", "weekday"]
    )
    op.create_table(
        "availability_exceptions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "doctor_id",
            sa.UUID(),
            sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduling_timezone", sa.String(64), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("reason", sa.String(500)),
        sa.CheckConstraint("end_at > start_at", name="ck_exception_time_order"),
    )
    op.create_index(
        "ix_availability_exceptions_doctor_start",
        "availability_exceptions",
        ["doctor_id", "start_at"],
    )
    op.create_table(
        "appointments",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "patient_id",
            sa.UUID(),
            sa.ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id",
            sa.UUID(),
            sa.ForeignKey("doctor_profiles.user_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("scheduling_timezone", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), server_default="requested", nullable=False),
        sa.Column("consultation_type", sa.String(16), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("cancelled_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("cancellation_reason", sa.String(500)),
        sa.CheckConstraint("end_at > start_at", name="ck_appointment_time_order"),
        sa.CheckConstraint(
            "duration_minutes > 0 AND duration_minutes <= 1440", name="ck_appointment_duration"
        ),
        sa.CheckConstraint(
            "status IN ('requested','confirmed','in_progress','completed','cancelled','no_show')",
            name="ck_appointment_status",
        ),
        sa.CheckConstraint(
            "consultation_type IN ('online','in-person')", name="ck_appointment_consultation_type"
        ),
    )
    op.create_index("ix_appointments_doctor_start", "appointments", ["doctor_id", "start_at"])
    op.create_index("ix_appointments_patient_start", "appointments", ["patient_id", "start_at"])
    op.execute(
        "ALTER TABLE appointments ADD CONSTRAINT ex_appointments_doctor_active_overlap "
        "EXCLUDE USING gist (doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        "WHERE (status IN ('requested','confirmed','in_progress'))"
    )


def downgrade():
    op.drop_constraint("ex_appointments_doctor_active_overlap", "appointments", type_="exclude")
    op.drop_table("appointments")
    op.drop_table("availability_exceptions")
    op.drop_table("doctor_availability")
