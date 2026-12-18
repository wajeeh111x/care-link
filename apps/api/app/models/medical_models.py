"""Registry metadata for disabled medical-model routes."""

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MedicalModel(Base):
    __tablename__ = "medical_models"
    __table_args__ = (
        CheckConstraint(
            "status IN ('unverified','disabled','verified_free')",
        ),
        UniqueConstraint("specialty", "modality", "task", name="uq_medical_route"),
    )

    slug: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[str | None] = mapped_column(String(80))
    specialty: Mapped[str] = mapped_column(String(160), nullable=False)
    modality: Mapped[str] = mapped_column(String(80), nullable=False)
    task: Mapped[str] = mapped_column(String(80), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(100))
    endpoint: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default="unverified")
