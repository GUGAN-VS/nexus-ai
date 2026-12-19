"""The API's side of processing: putting documents in the worker's queue (ADR-005)."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.processing.models import ProcessingJob


def enqueue(db: AsyncSession, document_id: uuid.UUID, attempt: int = 1) -> None:
    """Adds a job for the worker to the session. The caller commits it together with the document, so
    every saved document has a job, and the worker never sees a job for a document that wasn't saved."""
    db.add(ProcessingJob(document_id=document_id, attempt=attempt))
