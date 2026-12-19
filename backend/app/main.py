"""Creates the FastAPI application.

Run it from the backend folder with:  uvicorn app.main:app --reload
On Windows, keep --reload: it also makes Uvicorn use an event loop that psycopg's async mode supports.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI

from app.core.config import get_settings
from app.core.database import create_async_db_engine, create_session_factory
from app.core.errors import add_error_handlers
from app.core.health import router as health_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.dependencies import get_current_admin
from app.modules.auth.router import router as auth_router
from app.modules.chat.ollama import OllamaClient
from app.modules.chat.router import router as chat_router
from app.modules.documents.router import admin_router as documents_admin_router
from app.modules.documents.router import router as documents_router
from app.modules.settings.router import admin_router as settings_admin_router
from app.modules.settings.router import router as settings_router
from app.modules.sharing.router import router as sharing_router
from app.modules.users.router import admin_router as users_admin_router
from app.modules.users.router import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once when the server starts (the code before yield) and once when it stops (the code after)."""
    # Creating the engine doesn't connect yet: the first request that needs the database does.
    engine = create_async_db_engine()
    # Requests get their database session from here (get_db_session in app/core/database.py)
    app.state.session_factory = create_session_factory(engine)
    # The client for Ollama, which writes the answers (get_llm in app/modules/chat/ollama.py)
    settings = get_settings()
    app.state.llm = OllamaClient(settings.ollama_url, settings.ollama_model)
    yield
    # Close the pooled connections cleanly
    await app.state.llm.aclose()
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
    app.include_router(settings_router, prefix="/api")
    app.include_router(documents_router, prefix="/api")
    app.include_router(sharing_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    app.include_router(chat_router, prefix="/api")

    # Admin-only routes live under /api/admin. This one dependency makes every route below it require
    # an Admin, so a route can't be left unprotected by mistake (docs/API.md §1).
    admin_router = APIRouter(prefix="/api/admin", dependencies=[Depends(get_current_admin)])
    admin_router.include_router(users_admin_router)
    admin_router.include_router(audit_router)
    admin_router.include_router(settings_admin_router)
    admin_router.include_router(documents_admin_router)
    app.include_router(admin_router)
    return app


app = create_app()
