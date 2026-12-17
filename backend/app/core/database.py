"""Database access (ADR-007): SQLAlchemy 2.0 with the psycopg 3 driver.

An engine is a pool of open connections to PostgreSQL, which code borrows and gives back.
There are two kinds, for the same database:
- The API uses an asynchronous engine. While one request waits for PostgreSQL, the server works on others.
- Alembic and the worker (Phase 5) use a normal, synchronous engine. They do one thing at a time anyway.
The same postgresql+psycopg:// address works for both: create_async_engine switches psycopg to its async mode.

Windows catch: psycopg's async mode can't run on Windows' default event loop (ProactorEventLoop).
Uvicorn picks a compatible one (SelectorEventLoop) when started with --reload, and the tests choose one
in tests/conftest.py. Linux, where the app runs in production, uses a compatible loop by default.
"""

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import URL, DateTime, Engine, MetaData, Text, create_engine
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

# Predictable names for indexes and constraints, e.g. "fk_documents_owner_id_users".
# Alembic needs a constraint's name to change or drop it in a later migration.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Parent class of every table. Each module's models.py defines its tables as subclasses."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # The column type used for each Python type in the models (docs/DATABASE.md §2):
    # every str is TEXT, and every datetime is a timestamptz, which PostgreSQL stores in UTC.
    type_annotation_map = {str: Text(), datetime: DateTime(timezone=True)}


# Every connection works in UTC. PostgreSQL stores a timestamptz in UTC, but gives it back in the
# connection's time zone, which is the server's setting: UTC in Docker, but often local time (+05:30)
# for a PostgreSQL installed on Windows. With UTC, times leave the API as "...Z" (docs/API.md §3).
CONNECT_ARGS = {"options": "-c timezone=UTC"}


def database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy backend/.env.example to backend/.env and fill it in.")
    return url


def create_sync_engine(url: str | URL | None = None) -> Engine:
    """For Alembic and the worker. Connects to DATABASE_URL unless given another address, as the tests do."""
    # pool_pre_ping checks a connection still works before using it, e.g. after the database restarted.
    url = url if url is not None else database_url()
    return create_engine(url, pool_pre_ping=True, connect_args=CONNECT_ARGS)


def create_async_db_engine(url: str | URL | None = None) -> AsyncEngine:
    """For the API. It's created when the server starts and closed when it stops (lifespan in app/main.py)."""
    url = url if url is not None else database_url()
    return create_async_engine(url, pool_pre_ping=True, connect_args=CONNECT_ARGS)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False keeps an object's values readable after a commit. Otherwise SQLAlchemy would
    # reload them on the next read, which async code can't do without an explicit await.
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: each request gets its own session, closed when the request ends.

    A session is one unit of work. It borrows a connection from the engine's pool, keeps track of the
    objects it loads and changes, and writes the changes in one transaction on commit. Without a commit,
    nothing is saved: closing the session rolls back.
    """
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session


# A route that needs the database declares a parameter like `session: DbSession`.
DbSession = Annotated[AsyncSession, Depends(get_db_session)]
