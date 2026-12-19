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
from sqlalchemy.orm import Session, sessionmaker

# Every module's tables, so Base.metadata lists them all. Imported as `from app import ...`, because
# `import app.models` would create the name `app`, which the app fixture below uses.
from app import models  # noqa: F401
from app.core import embeddings
from app.core.config import get_settings
from app.core.database import Base, create_async_db_engine, create_session_factory, create_sync_engine, database_url
from app.core.embeddings import DIMENSIONS, Embed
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
def worker_sessions(test_database_url: URL) -> Iterator[sessionmaker[Session]]:
    """Synchronous sessions on the test database, like the worker's (app/worker.py), to run its functions."""
    engine = create_sync_engine(test_database_url)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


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


def build_pdf(pages: list[str]) -> bytes:
    """A small but real PDF, with one page for each item of `pages`. Each line of an item is a line of text.

    PDF is a text format at heart: numbered objects (the catalog, the page list, a font, each page and
    its content), then a table of where each object starts, so a reader can jump to it. Text is drawn
    with the standard Helvetica font, which knows ASCII characters only.
    """

    def escape(line: str) -> str:
        # Text goes in brackets, so a backslash or bracket in it needs a backslash
        return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    page_ids = [4 + 2 * index for index in range(len(pages))]
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for page_id, page in zip(page_ids, pages, strict=True):
        # Start 1 inch from the left and 10 inches up; T* moves to the next line, 14 points down
        lines = " T* ".join(f"({escape(line)}) Tj" for line in page.splitlines())
        content = f"BT /F1 12 Tf 14 TL 72 720 Td {lines} ET".encode("ascii")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {page_id + 1} 0 R >>".encode()
        )
        objects.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")

    pdf = b"%PDF-1.7\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    table_offset = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    pdf += "".join(f"{offset:010d} 00000 n \n" for offset in offsets).encode()
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{table_offset}\n%%EOF\n".encode()
    return pdf


@pytest.fixture
def make_pdf() -> Callable[[list[str]], bytes]:
    """Makes real PDFs for tests: make_pdf(["Page one.", "", "Page three."]). See build_pdf."""
    return build_pdf


def fake_embed(texts: list[str]) -> list[list[float]]:
    """Stands in for the embedding model, which takes about 15 seconds to load.

    Each embedding starts with its text's length, so a test can tell which text an embedding belongs to.
    """
    return [[float(len(text))] + [0.0] * (DIMENSIONS - 1) for text in texts]


@pytest.fixture
def fake_embedder(monkeypatch: pytest.MonkeyPatch) -> Embed:
    """Makes the worker use fake_embed instead of the real model (tests/test_embeddings.py tests that one)."""
    monkeypatch.setattr(embeddings, "load_embedder", lambda model_name: fake_embed)
    return fake_embed
