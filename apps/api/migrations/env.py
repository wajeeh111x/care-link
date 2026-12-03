from alembic import context

from app.core.config import Settings
from app.db.base import Base
from app.db.session import build_engine

url = Settings().database_url.get_secret_value()
if not url:
    raise RuntimeError("DATABASE_URL must be configured before running migrations")

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = build_engine(url)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
