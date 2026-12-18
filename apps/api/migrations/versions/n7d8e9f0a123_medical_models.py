"""Register specialist model candidates. All start disabled."""

import sqlalchemy as sa
from alembic import op

revision = "n7d8e9f0a123"
down_revision = "m6c7d8e9f012"
branch_labels = None
depends_on = None


def upgrade():
    table = op.create_table(
        "medical_models",
        sa.Column("slug", sa.String(80), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("version", sa.String(80)),
        sa.Column("specialty", sa.String(160), nullable=False),
        sa.Column("modality", sa.String(80), nullable=False),
        sa.Column("task", sa.String(80), nullable=False),
        sa.Column("provider", sa.String(100)),
        sa.Column("endpoint", sa.String(500)),
        sa.Column("status", sa.String(24), nullable=False, server_default="unverified"),
        sa.CheckConstraint("status IN ('unverified','disabled','verified_free')"),
        sa.UniqueConstraint("specialty", "modality", "task", name="uq_medical_route"),
    )
    candidates = [
        ("cxr", "TorchXRayVision DenseNet121", "radiology", "chest_xray", "classification"),
        ("pulmonary", "TorchXRayVision DenseNet121", "pulmonology", "chest_xray", "classification"),
        ("skin", "MedGemma 4B IT", "dermatology", "skin_photo", "description"),
        ("fundus", "MedGemma 4B IT", "ophthalmology", "fundus_photo", "description"),
        ("ecg", "ECG-FM", "cardiology", "digital_ecg", "interpretation"),
        ("brain", "MedSAM", "neurology", "brain_mri_with_prompt", "segmentation"),
    ]
    op.bulk_insert(
        table,
        [dict(slug=s, name=n, specialty=d, modality=m, task=t) for s, n, d, m, t in candidates],
    )


def downgrade():
    op.drop_table("medical_models")
