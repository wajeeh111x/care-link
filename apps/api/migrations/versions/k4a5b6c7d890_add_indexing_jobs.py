import sqlalchemy as sa
from alembic import op

revision = "k4a5b6c7d890"
down_revision = "j3f4a5b6c789"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("indexing_jobs", sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True), sa.Column("patient_id", sa.UUID(), sa.ForeignKey("patient_profiles.user_id", ondelete="CASCADE"), nullable=False), sa.Column("source_id", sa.UUID(), nullable=False), sa.Column("source_type", sa.String(40), nullable=False), sa.Column("operation", sa.String(16), nullable=False), sa.Column("payload", sa.JSON(), nullable=False), sa.Column("status", sa.String(16), server_default="pending", nullable=False), sa.Column("error", sa.Text()), sa.Column("attempts", sa.Integer(), server_default="0", nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("processed_at", sa.DateTime(timezone=True)))
    op.create_index("ix_indexing_jobs_status_created", "indexing_jobs", ["status", "created_at"])

def downgrade():
    op.drop_index("ix_indexing_jobs_status_created", table_name="indexing_jobs")
    op.drop_table("indexing_jobs")
