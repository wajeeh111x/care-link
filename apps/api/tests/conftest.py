from collections.abc import Iterator
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.core.diagnostics import redact_database_diagnostic
from app.db.session import build_engine
from app.main import create_app


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.longrepr:
        # Driver exception reprs may include connection parameters. Preserve the
        # traceback shape while replacing URLs and secret-valued fields.
        report.longrepr = redact_database_diagnostic(report.longrepr)


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        app_env="test",
        data_mode="synthetic",
        cors_origins=["http://localhost:4321"],
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def registration_engine():
    settings = Settings()
    url = settings.test_database_url.get_secret_value()
    if not url:
        pytest.skip("Separate test database required")
    assert make_url(url).database == "carelink_test"
    assert make_url(settings.database_url.get_secret_value()).database != "carelink_test"
    engine = build_engine(url)
    schema = "phase22_" + uuid4().hex
    initialized = False
    try:
        with engine.begin() as connection:
            assert connection.connection.driver_connection.pgconn.ssl_in_use
            connection.execute(text("CREATE SCHEMA " + schema))
            connection.execute(text("SET LOCAL search_path TO " + schema))
            config = Config(str(Settings.model_config["env_file"].parent / "apps/api/alembic.ini"))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        initialized = True

        # Committed isolated schema permits real multi-connection commit/race tests.
        @event.listens_for(engine, "checkout")
        def set_test_schema(dbapi_connection, connection_record, connection_proxy):
            with dbapi_connection.cursor() as cursor:
                cursor.execute("SET search_path TO " + schema)
            dbapi_connection.commit()

        yield engine
    finally:
        try:
            if initialized:
                with engine.begin() as connection:
                    connection.execute(text("DROP SCHEMA IF EXISTS " + schema + " CASCADE"))
        finally:
            engine.dispose()
