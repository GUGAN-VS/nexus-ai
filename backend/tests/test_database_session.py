"""Routes get a database session through the DbSession dependency (app/core/database.py)."""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import DbSession
from app.main import create_app

pytestmark = pytest.mark.anyio


async def test_a_route_gets_a_session_on_the_configured_database(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    app = create_app()
    # The lifespan sets this when the server starts. Here it points to the test database instead.
    app.state.session_factory = session_factory

    @app.get("/api/test/database")
    async def current_database(session: DbSession) -> dict[str, str]:
        return {"database": await session.scalar(text("SELECT current_database()"))}

    # ASGITransport hands requests straight to the app, in the test's own event loop: no server needed
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/test/database")

    assert response.status_code == 200
    assert response.json()["database"].endswith("_test")


async def test_connections_work_in_utc(db_session: AsyncSession) -> None:
    """Times come back from PostgreSQL in UTC, whatever the server's own time zone is (app/core/database.py)."""
    assert await db_session.scalar(text("SHOW timezone")) == "UTC"
