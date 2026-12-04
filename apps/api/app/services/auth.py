from secrets import token_urlsafe

from sqlalchemy import select
from sqlalchemy.orm import Session, undefer

from app.core.passwords import hash_password, verify_password
from app.models import User

# Equal-cost work for unknown accounts; no plaintext or real credential is stored.
_DUMMY_HASH = hash_password(token_urlsafe(32))


def authenticate_user(session: Session, email: str, password: str) -> User | None:
    user = session.scalar(
        select(User).options(undefer(User.password_hash)).where(User.email == email)
    )
    valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid or not user.is_active:
        return None
    return user
