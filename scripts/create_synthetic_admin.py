"""Create one local synthetic admin account; never prints credentials."""

from getpass import getpass
from uuid import uuid4

from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import build_engine
from app.models import User, UserRole
from sqlalchemy import select
from sqlalchemy.orm import Session


def main() -> None:
    settings = Settings()
    engine = build_engine(settings.database_url.get_secret_value())
    with Session(engine) as session:
        if session.scalar(select(User.id).where(User.role == UserRole.ADMIN)):
            engine.dispose()
            raise SystemExit("A synthetic admin already exists")
    email = input("Synthetic admin email: ").strip().lower()
    password = getpass("Synthetic admin password: ")
    if len(password) < 15 or password != password.strip():
        raise SystemExit(
            "Password must be at least 15 characters and not surrounding-whitespace-only"
        )
    with Session(engine) as session, session.begin():
        if session.scalar(select(User.id).where(User.email == email)):
            raise SystemExit("That email already exists")
        session.add(
            User(
                id=uuid4(),
                email=email,
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
    engine.dispose()
    print("Synthetic admin created")


if __name__ == "__main__":
    main()
