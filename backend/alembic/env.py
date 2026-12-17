"""Alembic runs this file for every migration command (MNT-02).

It takes the database address from the app's settings, so the password stays in backend/.env,
and it compares migrations against the app's table definitions (Base.metadata).
The tests run migrations too, on their own database: they pass in a connection (tests/conftest.py).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

# Every module's tables, so autogenerate can compare them with the database
import app.models  # noqa: F401
from app.core.database import Base, create_sync_engine, database_url

config = context.config
# Logging settings from alembic.ini, only on the command line: inside pytest they would replace pytest's own.
if config.config_file_name is not None and "connection" not in config.attributes:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Print the SQL instead of running it: alembic upgrade head --sql"""
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to the database and apply the migrations."""
    given_connection = config.attributes.get("connection")
    if given_connection is not None:
        run_migrations(given_connection)
        return

    engine = create_sync_engine()
    with engine.connect() as connection:
        run_migrations(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
