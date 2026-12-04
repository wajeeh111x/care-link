"""Guarded additive Phase 2.1 migration; run only after test verification."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from app.core.config import Settings
from app.db.session import build_engine
from sqlalchemy import inspect, text
from sqlalchemy.engine import make_url


def main():
    settings = Settings()
    development = settings.database_url.get_secret_value()
    testing = settings.test_database_url.get_secret_value()
    if make_url(development).database != "carelink_dev":
        raise RuntimeError("Expected carelink_dev")
    if make_url(testing).database != "carelink_test":
        raise RuntimeError("Expected separate carelink_test")
    for url, label in [(testing, "test"), (development, "development")]:
        engine = build_engine(url)
        try:
            with engine.begin() as connection:
                if not connection.connection.driver_connection.pgconn.ssl_in_use:
                    raise RuntimeError("TLS is required")
                connection.execute(text("SET LOCAL lock_timeout = '5s'"))
                tables = set(inspect(connection).get_table_names())
                current = MigrationContext.configure(connection).get_current_revision()
                if current not in (None, "0001_users_profiles"):
                    raise RuntimeError("Unexpected revision; manual review needed")
                if current is None and tables - {"alembic_version"}:
                    raise RuntimeError(
                        "Existing unversioned tables; refusing automatic changes"
                    )
                cfg = Config(
                    str(Path(__file__).resolve().parents[1] / "apps/api/alembic.ini")
                )
                cfg.attributes["connection"] = connection
                command.upgrade(cfg, "0001_users_profiles")
                assert (
                    MigrationContext.configure(connection).get_current_revision()
                    == "0001_users_profiles"
                )
            print(f"{label}: migration verified and committed")
        finally:
            engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 -- never print provider exceptions or credentials
        print(
            f"Migration stopped ({type(exc).__name__}); details withheld to protect credentials."
        )
        raise SystemExit(1) from None
