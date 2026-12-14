import sqlalchemy as sa
from alembic import op
revision="m6c7d8e9f012"; down_revision="l5b6c7d8e901"; branch_labels=None; depends_on=None
def upgrade():
    op.create_table("doctor_reviews",sa.Column("id",sa.UUID(),server_default=sa.text("gen_random_uuid()"),primary_key=True),sa.Column("appointment_id",sa.UUID(),sa.ForeignKey("appointments.id",ondelete="RESTRICT"),nullable=False),sa.Column("patient_id",sa.UUID(),sa.ForeignKey("patient_profiles.user_id",ondelete="RESTRICT"),nullable=False),sa.Column("doctor_id",sa.UUID(),sa.ForeignKey("doctor_profiles.user_id",ondelete="RESTRICT"),nullable=False),sa.Column("rating",sa.Integer(),nullable=False),sa.Column("feedback",sa.Text()),sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),sa.CheckConstraint("rating BETWEEN 1 AND 5",name="ck_doctor_review_rating"),sa.UniqueConstraint("appointment_id",name="uq_doctor_review_appointment"))
def downgrade(): op.drop_table("doctor_reviews")
