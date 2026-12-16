"""Alembic runs this file for every migration command (MNT-02).

It takes the database address from the app's settings, so the password stays in backend/.env,
and it compares migrations against the app's table definitions (Base.metadata).
"""

from logging.config import fileConfig

from alembic import context

from app.core.database import Base, create_sync_engine, database_url

# Import each module's models here as they are created, so autogenerate can see their tables, e.g.
# import app.modules.users.models  # noqa: F401  (Phase 4)

config = context.config
if config.config_file_name is not None:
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


def run_migrations_online() -> None:
    """Connect to the database and apply the migrations."""
    engine = create_sync_engine()
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
