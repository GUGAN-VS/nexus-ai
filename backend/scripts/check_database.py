"""Check that the backend reaches PostgreSQL, that pgvector is on, and which migration the database is at.

Run it from the backend folder, with the virtual environment active:
    python scripts/check_database.py
"""

from sqlalchemy import Connection, text
from sqlalchemy.engine import make_url

from app.core.database import create_sync_engine, database_url


def scalar(connection: Connection, sql: str):
    """Run a query that returns one value, and return that value (or None)."""
    return connection.execute(text(sql)).scalar()


def main() -> None:
    url = make_url(database_url())
    # Never print the password
    print(f"Connecting to {url.host}:{url.port}, database '{url.database}', as user '{url.username}'")

    engine = create_sync_engine()
    with engine.connect() as connection:
        version = scalar(connection, "SHOW server_version")
        vector = scalar(connection, "SELECT extversion FROM pg_extension WHERE extname = 'vector'")
        # alembic_version is the table where Alembic records which migration the database is at
        revision = None
        if scalar(connection, "SELECT to_regclass('alembic_version') IS NOT NULL"):
            revision = scalar(connection, "SELECT version_num FROM alembic_version")
    engine.dispose()

    print(f"PostgreSQL {version}")
    print(f"pgvector: {'version ' + vector if vector else 'not enabled yet (run: alembic upgrade head)'}")
    print(f"Migration: {revision or 'none applied yet (run: alembic upgrade head)'}")


if __name__ == "__main__":
    main()
