"""Migrations (MNT-02): the models and the migrations describe the same tables, and every migration can be undone."""

from collections.abc import Callable

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import URL, inspect

# Every module's tables, so Base.metadata lists them all
import app.models  # noqa: F401
from app.core.database import Base, create_sync_engine


def test_models_match_the_migrations(test_database_url: URL) -> None:
    """Fails when a model changed without a migration, or a migration without its model."""
    engine = create_sync_engine(test_database_url)
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    engine.dispose()

    # Each difference is something `alembic revision --autogenerate` would put in a new migration
    assert differences == []


def test_every_migration_can_be_undone(test_database_url: URL, run_alembic: Callable[..., None]) -> None:
    run_alembic(command.downgrade, "base")

    engine = create_sync_engine(test_database_url)
    with engine.connect() as connection:
        tables = inspect(connection).get_table_names()
    engine.dispose()
    # Only Alembic's own table, which records the current migration, may remain
    assert set(tables) <= {"alembic_version"}

    # Back to the latest migration, for the tests that run after this one
    run_alembic(command.upgrade, "head")
