"""add structured patient medical and consultation history"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "f8b9c0d1e234"
down_revision = "e7a8b9c0d123"
branch_labels = None
depends_on = None


def upgrade():
    op.create_unique_constraint(
        "uq_appointments_id_patient_doctor",
        "appointments",
        ["id", "patient_id", "doctor_id"],
    )
    op.create_table(
        "medical_history_items",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "patient_id",
            sa.UUID(),
            sa.ForeignKey("patient_profiles.user_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("severity", sa.String(24)),
        sa.Column("reaction", sa.String(500)),
        sa.Column("medication_status", sa.String(16)),
        sa.Column("dosage", sa.String(160)),
        sa.Column("frequency", sa.String(160)),
        sa.Column("start_date", sa.Date()),
        sa.Column("end_date", sa.Date()),
        sa.Column(
            "recorded_by",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("provenance", sa.String(32), nullable=False),
        sa.Column("source_reference", sa.String(500)),
        sa.Column(
            "source_appointment_id",
            sa.UUID(),
            sa.ForeignKey("appointments.id", ondelete="RESTRICT"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("archived_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.CheckConstraint(
            "kind IN ('condition', 'allergy', 'medication', 'surgery', 'family', "
            "'lifestyle', 'vaccination')",
            name="ck_medical_history_kind",
        ),
        sa.CheckConstraint(
            "provenance IN ('patient_reported', 'clinician_documented', 'imported', 'appointment')",
            name="ck_medical_history_provenance",
        ),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_medical_history_name"),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name="ck_medical_history_date_order",
        ),
        sa.CheckConstraint(
            "(kind = 'allergy' AND severity IS NOT NULL AND reaction IS NOT NULL "
            "AND length(trim(reaction)) > 0) "
            "OR (kind <> 'allergy' AND severity IS NULL AND reaction IS NULL)",
            name="ck_medical_history_allergy_fields",
        ),
        sa.CheckConstraint(
            "severity IS NULL OR severity IN ('mild', 'moderate', 'severe', "
            "'life_threatening', 'unknown')",
            name="ck_medical_history_severity",
        ),
        sa.CheckConstraint(
            "(kind = 'medication' AND medication_status IS NOT NULL "
            "AND dosage IS NOT NULL AND frequency IS NOT NULL "
            "AND length(trim(dosage)) > 0 AND length(trim(frequency)) > 0) "
            "OR (kind <> 'medication' AND medication_status IS NULL "
            "AND dosage IS NULL AND frequency IS NULL)",
            name="ck_medical_history_medication_fields",
        ),
        sa.CheckConstraint(
            "medication_status IS NULL OR medication_status IN ('current', 'previous')",
            name="ck_medical_history_medication_status",
        ),
        sa.CheckConstraint(
            "(archived_at IS NULL AND archived_by IS NULL) OR "
            "(archived_at IS NOT NULL AND archived_by IS NOT NULL)",
            name="ck_medical_history_archive_metadata",
        ),
    )
    op.create_index(
        "ix_medical_history_patient_kind", "medical_history_items", ["patient_id", "kind"]
    )
    op.create_index(
        "ix_medical_history_patient_dates",
        "medical_history_items",
        ["patient_id", "start_date", "end_date"],
    )
    op.create_index(
        "ix_medical_history_source_appointment",
        "medical_history_items",
        ["source_appointment_id"],
    )

    op.create_table(
        "medical_history_audit_events",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column(
            "history_item_id",
            sa.UUID(),
            sa.ForeignKey("medical_history_items.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            sa.UUID(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("before_state", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("after_state", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "event_type IN ('created', 'updated', 'archived')", name="ck_medical_history_event_type"
        ),
        sa.CheckConstraint(
            "(event_type = 'created' AND before_state IS NULL AND after_state IS NOT NULL) OR "
            "(event_type = 'updated' AND before_state IS NOT NULL AND after_state IS NOT NULL) OR "
            "(event_type = 'archived' AND before_state IS NOT NULL AND after_state IS NOT NULL)",
            name="ck_medical_history_audit_states",
        ),
    )
    op.create_index(
        "ix_medical_history_audit_item_time",
        "medical_history_audit_events",
        ["history_item_id", "created_at"],
    )
    op.create_index(
        "ix_medical_history_audit_actor",
        "medical_history_audit_events",
        ["actor_id", "created_at"],
    )

    op.create_table(
        "consultation_history",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("appointment_id", sa.UUID(), nullable=False),
        sa.Column("patient_id", sa.UUID(), nullable=False),
        sa.Column("doctor_id", sa.UUID(), nullable=False),
        sa.Column("consulted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason_for_visit", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("recorded_by", sa.UUID(), nullable=False),
        sa.Column("provenance", sa.String(32), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("appointment_id", name="uq_consultation_history_appointment"),
        sa.ForeignKeyConstraint(
            ["appointment_id", "patient_id", "doctor_id"],
            ["appointments.id", "appointments.patient_id", "appointments.doctor_id"],
            ondelete="RESTRICT",
            name="fk_consultation_history_appointment_participants",
        ),
        sa.ForeignKeyConstraint(["patient_id"], ["patient_profiles.user_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctor_profiles.user_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("length(trim(reason_for_visit)) > 0", name="ck_consultation_reason"),
        sa.CheckConstraint(
            "provenance IN ('patient_reported', 'clinician_documented', 'imported', 'appointment')",
            name="ck_consultation_provenance",
        ),
    )
    op.create_index(
        "ix_consultation_history_patient_time",
        "consultation_history",
        ["patient_id", "consulted_at"],
    )
    op.create_index(
        "ix_consultation_history_doctor_time", "consultation_history", ["doctor_id", "consulted_at"]
    )


def downgrade():
    raise RuntimeError(
        "Medical history is clinical data and this migration is intentionally irreversible; "
        "use a reviewed data-preserving migration instead."
    )
