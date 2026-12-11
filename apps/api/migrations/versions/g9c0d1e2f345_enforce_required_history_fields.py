"""enforce non-null allergy reaction and medication instructions"""

from alembic import op

revision = "g9c0d1e2f345"
down_revision = "f8b9c0d1e234"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_medical_history_allergy_fields", "medical_history_items", type_="check")
    op.create_check_constraint(
        "ck_medical_history_allergy_fields",
        "medical_history_items",
        "(kind = 'allergy' AND severity IS NOT NULL AND reaction IS NOT NULL "
        "AND length(trim(reaction)) > 0) "
        "OR (kind <> 'allergy' AND severity IS NULL AND reaction IS NULL)",
    )
    op.drop_constraint(
        "ck_medical_history_medication_fields", "medical_history_items", type_="check"
    )
    op.create_check_constraint(
        "ck_medical_history_medication_fields",
        "medical_history_items",
        "(kind = 'medication' AND medication_status IS NOT NULL "
        "AND dosage IS NOT NULL AND frequency IS NOT NULL "
        "AND length(trim(dosage)) > 0 AND length(trim(frequency)) > 0) "
        "OR (kind <> 'medication' AND medication_status IS NULL "
        "AND dosage IS NULL AND frequency IS NULL)",
    )


def downgrade():
    raise RuntimeError("Downgrade would reintroduce nullable required clinical fields.")
