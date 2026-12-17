"""Creates the FastAPI application.

Run it from the backend folder with:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.errors import add_error_handlers
from app.core.health import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    show_docs = settings.environment != "production"

    app = FastAPI(
        title="Nexus AI API",
        version="0.1.0",
        # Everything lives under /api, so the frontend can forward one path prefix to the backend
        docs_url="/api/docs" if show_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if show_docs else None,
    )

    # Every error, including FastAPI's own, gets the same JSON shape (app/core/errors.py)
    add_error_handlers(app)

    # Each module adds its routes here as it is built (Phase 4 onwards)
    app.include_router(health_router, prefix="/api")
    return app


app = create_app()
