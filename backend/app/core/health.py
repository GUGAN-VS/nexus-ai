"""Health check: tells Docker and monitoring tools that the API is running.

Phase 9 adds a readiness check as well: can the API reach the database and Ollama?
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class Health(BaseModel):
    """The response's shape. FastAPI checks it and shows it in the API docs."""

    status: Literal["ok"]


@router.get("/health")
def health() -> Health:
    return Health(status="ok")
