"""The API's side of processing: putting documents in the worker's queue (ADR-005)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.processing.models import ProcessingJob


def enqueue(db: AsyncSession, document_id: uuid.UUID, attempt: int = 1) -> None:
    """Adds a job for the worker to the session. The caller commits it together with the document, so
    every saved document has a job, and the worker never sees a job for a document that wasn't saved."""
    db.add(ProcessingJob(document_id=document_id, attempt=attempt))


async def enqueue_again(db: AsyncSession, document_id: uuid.UUID) -> None:
    """Adds a job for another attempt at a document (PRC-08), numbered after its earlier jobs. The caller commits."""
    last_attempt = await db.scalar(
        select(func.max(ProcessingJob.attempt)).where(ProcessingJob.document_id == document_id)
    )
    enqueue(db, document_id, attempt=(last_attempt or 0) + 1)
