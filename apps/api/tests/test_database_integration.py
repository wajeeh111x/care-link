import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.db.session import build_engine, session_factory


@pytest.fixture
def database_engine():
    settings = Settings()
    url = settings.test_database_url.get_secret_value()
    if not url:
        pytest.skip("TEST_DATABASE_URL not configured; separate PostgreSQL test database required")
    parsed = make_url(url)
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.fail("Test database name must end with _test")
    development = settings.database_url.get_secret_value()
    if development and parsed.database == make_url(development).database:
        pytest.fail("Test database must differ from the development database")
    engine = build_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.mark.integration
def test_postgresql_connection(database_engine):
    with database_engine.connect() as connection:
        assert connection.scalar(text("SELECT 1")) == 1
        assert int(connection.scalar(text("SHOW server_version_num"))) // 10000 in (16, 18)


@pytest.mark.integration
def test_session_transaction_rollback(database_engine):
    factory = session_factory(database_engine)
    with factory() as session:
        session.execute(text("CREATE TEMP TABLE phase14_probe (value integer) ON COMMIT DROP"))
        session.execute(text("INSERT INTO phase14_probe VALUES (1)"))
        assert session.scalar(text("SELECT count(*) FROM phase14_probe")) == 1
        session.rollback()
        assert session.scalar(text("SELECT to_regclass('pg_temp.phase14_probe')")) is None
    assert database_engine.pool.checkedout() == 0
