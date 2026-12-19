"""Shared test setup. pytest reads this file first and offers its fixtures to every test file.

Database tests use their own database, named after the development one with "_test" added (nexus_test),
so they never touch development data. Each test run deletes it, creates it again and applies every
migration. After each test, all tables are emptied, so every test starts from the same state.
PostgreSQL only needs to be running (docker compose up -d, in the repository root); in CI it runs
as a service container (.github/workflows/ci.yml).

Async tests are marked with pytest.mark.anyio, using the pytest plugin of AnyIO, which FastAPI uses.
"""

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator
from functools import partial
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import URL, create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

# Every module's tables, so Base.metadata lists them all. Imported as `from app import ...`, because
# `import app.models` would create the name `app`, which the app fixture below uses.
from app import models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_async_db_engine, create_session_factory, create_sync_engine, database_url
from app.main import create_app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

# An Alembic command such as command.upgrade, called with a revision such as "head"
AlembicCommand = Callable[[Config, str], None]


def _run_alembic(url: URL, alembic_command: AlembicCommand, revision: str) -> None:
    """Like `alembic upgrade head` in a terminal, but on the database at `url`."""
    config = Config(ALEMBIC_INI)
    engine = create_sync_engine(url)
    with engine.begin() as connection:
        # alembic/env.py uses this connection instead of DATABASE_URL
        config.attributes["connection"] = connection
        alembic_command(config, revision)
    engine.dispose()


@pytest.fixture(scope="session")
def test_database_url() -> URL:
    """Creates the test database, empty, applies every migration, and returns its address.

    scope="session": this runs once per test run, before the first test that needs it.
    """
    try:
        development_url = make_url(database_url())
    except RuntimeError as error:
        pytest.fail(str(error), pytrace=False)
    url = development_url.set(database=f"{development_url.database}_test")

    # Creating a database can't happen inside a transaction (hence AUTOCOMMIT), and needs a connection
    # to another database: "postgres", which every PostgreSQL server has.
    server = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            # FORCE closes connections still open to it, e.g. from a test run that was stopped halfway
            connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError as error:
        pytest.fail(
            "Can't reach PostgreSQL for the database tests. Start it in the repository root with: "
            f"docker compose up -d\n{error.orig}",
            pytrace=False,
        )
    finally:
        server.dispose()

    _run_alembic(url, command.upgrade, "head")
    return url


@pytest.fixture
def run_alembic(test_database_url: URL) -> Callable[[AlembicCommand, str], None]:
    """Runs an Alembic command on the test database, e.g. run_alembic(command.downgrade, "base")."""
    return partial(_run_alembic, test_database_url)


@pytest.fixture
def anyio_backend() -> tuple[str, dict[str, object]]:
    """The event loop that runs async tests and async fixtures.

    psycopg's async mode can't use Windows' default event loop (ProactorEventLoop), so the tests use
    SelectorEventLoop, which is also what Linux uses.
    """
    return "asyncio", {"loop_factory": asyncio.SelectorEventLoop}


@pytest.fixture
async def session_factory(test_database_url: URL) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Makes sessions on the test database, the way the API makes them. Empties every table afterwards."""
    engine = create_async_db_engine(test_database_url)
    yield create_session_factory(engine)

    # TRUNCATE empties whole tables at once
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    async with engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables}"))
    await engine.dispose()


@pytest.fixture
async def db_session(session_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    """One session on the test database, closed after the test."""
    async with session_factory() as session:
        yield session


@pytest.fixture
def upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """An empty folder for uploaded files, used instead of UPLOAD_DIR. Every test that uses the app gets one.

    tmp_path is a new temporary folder for each test, which pytest provides and cleans up.
    """
    folder = tmp_path / "uploads"
    monkeypatch.setenv("UPLOAD_DIR", str(folder))
    # Settings are read once and kept: clear them so the next read sees UPLOAD_DIR, and again afterwards
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture
async def app(session_factory: async_sessionmaker[AsyncSession], upload_dir: Path) -> FastAPI:
    """The real app, connected to the test database. A test can add routes of its own to it."""
    app = create_app()
    # The lifespan sets this when the server starts; here it points to the test database instead
    app.state.session_factory = session_factory
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """Sends requests to the app. Keeps cookies, like a browser."""
    # ASGITransport hands requests straight to the app, in the test's own event loop: no server needed
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client


@pytest.fixture
async def other_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A second browser on the same app, e.g. for a second user signed in at the same time."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client
