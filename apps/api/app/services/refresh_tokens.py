"""Secure refresh token session management."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import RefreshSession, User

REFRESH_TOKEN_DAYS = 7
REFRESH_TOKEN_SECONDS = REFRESH_TOKEN_DAYS * 24 * 60 * 60


class InvalidRefreshToken(Exception):
    """Sanitized internal category for refresh diagnostics."""

    def __init__(self, reason: str = "invalid") -> None:
        super().__init__(reason)
        self.reason = reason


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_refresh_session(
    session: Session,
    user_id: UUID,
) -> str:
    token = generate_refresh_token()
    now = datetime.now(UTC)

    session.add(
        RefreshSession(
            user_id=user_id,
            family_id=uuid4(),
            token_hash=hash_refresh_token(token),
            created_at=now,
            expires_at=now + timedelta(seconds=REFRESH_TOKEN_SECONDS),
        )
    )

    session.flush()
    return token


def revoke_family(
    session: Session,
    family_id: UUID,
) -> None:
    session.execute(
        update(RefreshSession)
        .where(
            RefreshSession.family_id == family_id,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )


def lock_token(
    session: Session,
    token: str,
) -> RefreshSession | None:
    if not token or len(token) != 64:
        return None

    token_hash = hash_refresh_token(token)

    candidate = session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == token_hash)
    )

    if candidate is None:
        return None

    # Serialize refresh operations for the same user.
    user = session.scalar(
        select(User)
        .where(User.id == candidate.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if user is None:
        return None

    return session.scalar(
        select(RefreshSession)
        .where(RefreshSession.token_hash == token_hash)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def rotate_refresh_token(
    session: Session,
    token: str,
) -> tuple[UUID, str]:
    current = lock_token(session, token)

    if current is None:
        raise InvalidRefreshToken("missing_or_unknown")

    now = datetime.now(UTC)

    # Detect reuse of an already revoked token.
    if current.revoked_at is not None:
        revoke_family(session, current.family_id)
        session.commit()
        raise InvalidRefreshToken("replayed_or_revoked")

    if current.expires_at <= now:
        raise InvalidRefreshToken("expired")

    user = session.get(User, current.user_id)

    if user is None or not user.is_active:
        revoke_family(session, current.family_id)
        session.commit()
        raise InvalidRefreshToken("inactive_user")

    new_token = generate_refresh_token()

    replacement = RefreshSession(
        user_id=current.user_id,
        family_id=current.family_id,
        token_hash=hash_refresh_token(new_token),
        created_at=now,
        expires_at=current.expires_at,
    )

    session.add(replacement)
    session.flush()

    current.revoked_at = now
    current.replaced_by_id = replacement.id

    user_id = current.user_id

    session.commit()

    return user_id, new_token


def revoke_refresh_token(
    session: Session,
    token: str,
) -> None:
    current = lock_token(session, token)

    if current is not None:
        revoke_family(session, current.family_id)

    session.commit()
