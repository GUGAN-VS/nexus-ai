"""Migrations (MNT-02): the models and the migrations describe the same tables, and every migration can be undone."""

import uuid
from collections.abc import Callable

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import URL, inspect, text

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


def test_migration_0010_processes_ready_documents_again(
    test_database_url: URL, run_alembic: Callable[..., None]
) -> None:
    """Chunks saved before embeddings existed are deleted, and their documents queued to be processed again."""
    owner, ready, waiting = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    run_alembic(command.downgrade, "0009")
    engine = create_sync_engine(test_database_url)
    try:
        # The database as 0009 left it: a Ready document with a chunk, and one still waiting for its first job
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, email, full_name, password_hash, role) "
                    "VALUES (:owner, 'owner@example.com', 'Owner', 'not a real hash', 'user')"
                ),
                {"owner": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO documents (id, owner_id, original_filename, content_type, size_bytes, storage_key,"
                    " status, processed_at) VALUES"
                    " (:ready, :owner, 'ready.txt', 'text/plain', 10, 'key-1', 'ready', now()),"
                    " (:waiting, :owner, 'waiting.txt', 'text/plain', 10, 'key-2', 'uploaded', NULL)"
                ),
                {"ready": ready, "waiting": waiting, "owner": owner},
            )
            connection.execute(
                text(
                    "INSERT INTO processing_jobs (document_id, status)"
                    " VALUES (:ready, 'succeeded'), (:waiting, 'queued')"
                ),
                {"ready": ready, "waiting": waiting},
            )
            connection.execute(
                text(
                    "INSERT INTO document_chunks (document_id, chunk_index, page_number, content, token_count)"
                    " VALUES (:ready, 0, NULL, 'An old chunk.', 4)"
                ),
                {"ready": ready},
            )

        run_alembic(command.upgrade, "head")

        with engine.connect() as connection:
            documents = connection.execute(text("SELECT id, status, processed_at FROM documents")).all()
            jobs = connection.execute(text("SELECT document_id, status, attempt FROM processing_jobs")).all()
            chunk_count = connection.execute(text("SELECT count(*) FROM document_chunks")).scalar_one()
        assert set(documents) == {(ready, "uploaded", None), (waiting, "uploaded", None)}
        # The Ready document gets a second attempt; the waiting one keeps its only job
        assert sorted(jobs) == sorted([(ready, "succeeded", 1), (ready, "queued", 2), (waiting, "queued", 1)])
        assert chunk_count == 0
    finally:
        # Empty again, and at the latest migration, whatever happened, for the tests that run after this one
        tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
        with engine.begin() as connection:
            connection.execute(text(f"TRUNCATE {tables}"))
        engine.dispose()
        run_alembic(command.upgrade, "head")
