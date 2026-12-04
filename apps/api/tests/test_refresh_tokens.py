from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import RefreshSession, User, UserRole
from app.services.refresh_tokens import (
    InvalidRefreshToken,
    create_refresh_session,
    hash_refresh_token,
    revoke_refresh_token,
    rotate_refresh_token,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def refresh_account(registration_engine):
    from uuid import uuid4

    with Session(registration_engine) as session:
        user = User(
            email=f"refresh-{uuid4().hex}@example.com",
            password_hash="synthetic-test-only",
            role=UserRole.PATIENT,
            is_active=True,
        )
        session.add(user)
        session.flush()

        user_id = user.id
        token = create_refresh_session(session, user_id)
        session.commit()

    return user_id, token


def test_rotation(registration_engine, refresh_account):
    user_id, token = refresh_account

    with Session(registration_engine) as session:
        returned_id, replacement = rotate_refresh_token(session, token)

        assert returned_id == user_id
        assert replacement != token

        original = session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token))
        )

        new = session.scalar(
            select(RefreshSession).where(
                RefreshSession.token_hash == hash_refresh_token(replacement)
            )
        )

        assert original.revoked_at is not None
        assert original.replaced_by_id == new.id
        assert original.family_id == new.family_id
        assert original.expires_at == new.expires_at
        assert new.revoked_at is None


def test_token_reuse(registration_engine, refresh_account):
    _, token = refresh_account

    with Session(registration_engine) as session:
        _, replacement = rotate_refresh_token(session, token)

        with pytest.raises(InvalidRefreshToken):
            rotate_refresh_token(session, token)

        with pytest.raises(InvalidRefreshToken):
            rotate_refresh_token(session, replacement)


def test_logout_revocation(registration_engine, refresh_account):
    _, token = refresh_account

    with Session(registration_engine) as session:
        revoke_refresh_token(session, token)

        with pytest.raises(InvalidRefreshToken):
            rotate_refresh_token(session, token)


def test_expired_token(registration_engine, refresh_account):
    _, token = refresh_account
    now = datetime.now(UTC)

    with Session(registration_engine) as session:
        session.execute(
            update(RefreshSession)
            .where(RefreshSession.token_hash == hash_refresh_token(token))
            .values(
                created_at=now - timedelta(days=8),
                expires_at=now - timedelta(days=1),
            )
        )
        session.commit()

        with pytest.raises(InvalidRefreshToken):
            rotate_refresh_token(session, token)


def test_inactive_user(registration_engine, refresh_account):
    user_id, token = refresh_account

    with Session(registration_engine) as session:
        session.execute(update(User).where(User.id == user_id).values(is_active=False))
        session.commit()

        with pytest.raises(InvalidRefreshToken):
            rotate_refresh_token(session, token)


def test_concurrent_rotation(registration_engine, refresh_account):
    _, token = refresh_account

    def attempt():
        with Session(registration_engine) as session:
            try:
                rotate_refresh_token(session, token)
                return True
            except InvalidRefreshToken:
                return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))

    assert results.count(True) == 1
    assert results.count(False) == 1

    with Session(registration_engine) as session:
        original = session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token))
        )

        active = session.scalars(
            select(RefreshSession).where(
                RefreshSession.family_id == original.family_id,
                RefreshSession.revoked_at.is_(None),
            )
        ).all()

        assert not active
