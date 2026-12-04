"""Secure refresh token session persistence."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"

    __table_args__ = (
        Index("ix_refresh_sessions_family", "family_id"),
        Index("ix_refresh_sessions_user", "user_id"),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_refresh_session_expiry",
        ),
        CheckConstraint(
            "length(token_hash) = 64",
            name="ck_refresh_token_hash_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
        server_default=text("gen_random_uuid()"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    family_id: Mapped[UUID] = mapped_column(default=uuid4)

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    replaced_by_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("refresh_sessions.id", ondelete="SET NULL")
    )

    def __repr__(self):
        return f"RefreshSession(id={self.id!r})"
