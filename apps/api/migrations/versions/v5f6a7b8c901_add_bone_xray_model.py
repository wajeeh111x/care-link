"""Add the reviewed Orthopedics bone X-ray preview route."""

import sqlalchemy as sa
from alembic import op

revision = "v5f6a7b8c901"
down_revision = "u4e5f6a7b890"
branch_labels = None
depends_on = None


def upgrade():
    op.bulk_insert(
        sa.table(
            "medical_models",
            sa.column("slug", sa.String),
            sa.column("name", sa.String),
            sa.column("specialty", sa.String),
            sa.column("modality", sa.String),
            sa.column("task", sa.String),
        ),
        [
            {
                "slug": "bone-xray",
                "name": "Orthopedics X-ray appearance preview",
                "specialty": "orthopedics",
                "modality": "bone_xray",
                "task": "appearance",
            }
        ],
    )


def downgrade():
    op.execute(sa.text("DELETE FROM medical_models WHERE slug = 'bone-xray'"))
