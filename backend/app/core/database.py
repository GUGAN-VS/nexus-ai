"""Database access (ADR-007): SQLAlchemy 2.0 with the psycopg 3 driver.

Alembic and the worker (Phase 5) use the normal, synchronous engine created here.
The API's asynchronous engine is added in Phase 4, together with the first endpoints that need it.
"""

from sqlalchemy import Engine, MetaData, create_engine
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
    """Parent class of every table. Each module's models.py defines its tables as subclasses (Phase 4 onwards)."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy backend/.env.example to backend/.env and fill it in.")
    return url


def create_sync_engine() -> Engine:
    # An engine keeps a small pool of open connections and reuses them.
    # pool_pre_ping checks a connection still works before using it, e.g. after the database restarted.
    return create_engine(database_url(), pool_pre_ping=True)
