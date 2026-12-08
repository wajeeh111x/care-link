"""prevent overlapping active appointments per patient"""

from alembic import op

revision = "d6f7a8b9c012"
down_revision = "c5e6f7a8b901"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE appointments ADD CONSTRAINT ex_appointments_patient_active_overlap "
        "EXCLUDE USING gist (patient_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        "WHERE (status IN ('requested','confirmed','in_progress'))"
    )


def downgrade():
    op.drop_constraint("ex_appointments_patient_active_overlap", "appointments", type_="exclude")
