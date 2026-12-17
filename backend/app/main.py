"""Creates the FastAPI application.

Run it from the backend folder with:  uvicorn app.main:app --reload
On Windows, keep --reload: it also makes Uvicorn use an event loop that psycopg's async mode supports.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.database import create_async_db_engine, create_session_factory
from app.core.errors import add_error_handlers
from app.core.health import router as health_router
from app.modules.auth.router import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once when the server starts (the code before yield) and once when it stops (the code after)."""
    # Creating the engine doesn't connect yet: the first request that needs the database does.
    engine = create_async_db_engine()
    # Requests get their database session from here (get_db_session in app/core/database.py)
    app.state.session_factory = create_session_factory(engine)
    yield
    # Close the pooled connections cleanly
    await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    show_docs = settings.environment != "production"

    app = FastAPI(
        title="Nexus AI API",
        version="0.1.0",
        lifespan=lifespan,
        # Everything lives under /api, so the frontend can forward one path prefix to the backend
        docs_url="/api/docs" if show_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if show_docs else None,
    )

    # Every error, including FastAPI's own, gets the same JSON shape (app/core/errors.py)
    add_error_handlers(app)

    # Each module adds its routes here as it is built (Phase 4 onwards)
    app.include_router(health_router, prefix="/api")
    app.include_router(auth_router, prefix="/api")
    return app


app = create_app()
