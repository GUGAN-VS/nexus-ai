"""The worker's job loop (ADR-005): claim the oldest queued job, process its document, record the result.

The worker runs as its own process (app/worker.py), so heavy processing never slows the API down. It uses
a normal, synchronous database connection (ADR-007): it does one document at a time, and has nothing else
to do while it waits. Each step uses its own short transaction, so nothing stays locked while a document
is processed, which can take a while.
"""

import logging
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import insert, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core import embeddings
from app.core.config import get_settings
from app.modules.documents import storage
from app.modules.documents.models import Document
from app.modules.processing import chunking, extraction
from app.modules.processing.chunking import Chunk
from app.modules.processing.errors import ProcessingError
from app.modules.processing.models import DocumentChunk, ProcessingJob

logger = logging.getLogger(__name__)

# How long to wait before looking again, when there's nothing to do
POLL_SECONDS = 2.0
# What the owner sees when something unforeseen goes wrong. The details go to the log and the job.
UNEXPECTED_FAILURE = "Processing failed unexpectedly. Retry it, and if it fails again, tell your Admin."
# What the owner sees when the worker stopped in the middle of their document (PRC-09)
INTERRUPTED = "Processing was interrupted. Retry it."

SessionFactory = sessionmaker[Session]


@dataclass(frozen=True)
class ClaimedJob:
    """What processing needs to know about a job, copied out of the database session that claimed it."""

    id: uuid.UUID
    document_id: uuid.UUID
    storage_key: str
    content_type: str


def claim_next_job(session_factory: SessionFactory) -> ClaimedJob | None:
    """Takes the oldest queued job, and marks it running and its document Processing. None if there's none.

    FOR UPDATE locks the job's row until the commit. SKIP LOCKED makes another worker skip a locked row
    instead of waiting for it, so two workers never take the same job (docs/DATABASE.md §5).
    """
    with session_factory() as db:
        query = (
            select(ProcessingJob)
            .where(ProcessingJob.status == "queued")
            .order_by(ProcessingJob.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = db.scalar(query)
        if job is None:
            return None
        # It exists: deleting it would delete this job too, which has to wait for the lock
        document = db.get_one(Document, job.document_id)
        job.status = "running"
        job.started_at = datetime.now(UTC)
        document.status = "processing"
        db.commit()
        return ClaimedJob(job.id, document.id, document.storage_key, document.content_type)


def process(job: ClaimedJob) -> tuple[list[Chunk], list[list[float]]]:
    """Turns the document into chunks of text and their embeddings (PRC-03 to PRC-06), in the same order.

    Raises ProcessingError if it can't.
    """
    path = storage.path_for(job.storage_key)
    if not path.is_file():
        raise ProcessingError("The uploaded file is missing. Delete this document and upload it again.")
    model_name = get_settings().embedding_model
    pages = extraction.extract_pages(path, job.content_type)
    chunks = chunking.split_into_chunks(pages, chunking.load_tokenizer(model_name))
    vectors = embeddings.load_embedder(model_name)([chunk.content for chunk in chunks])
    logger.info("Document %s: %s pages with text, %s chunks", job.document_id, len(pages), len(chunks))
    return chunks, vectors


def finish_job(
    session_factory: SessionFactory, job: ClaimedJob, chunks: list[Chunk], vectors: list[list[float]]
) -> None:
    """Saves the chunks with their embeddings, and marks the job succeeded and the document Ready (PRC-02).

    All in one transaction: either everything is saved or nothing is, so a document is never Ready with
    only some of its chunks.
    """
    now = datetime.now(UTC)
    with session_factory() as db:
        # Locks the document's row until the commit, so it can't be deleted halfway through. If it's
        # gone already, there's nothing to save: deleting it deleted this job too.
        document_id = db.scalar(select(Document.id).where(Document.id == job.document_id).with_for_update())
        if document_id is None:
            return

        if chunks:
            # One INSERT for all the chunks, rather than one per chunk
            db.execute(
                insert(DocumentChunk),
                [
                    {
                        "document_id": document_id,
                        "chunk_index": index,
                        "page_number": chunk.page_number,
                        "content": chunk.content,
                        "token_count": chunk.token_count,
                        "embedding": vector,
                    }
                    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
                ],
            )
        db.execute(update(ProcessingJob).where(ProcessingJob.id == job.id).values(status="succeeded", finished_at=now))
        db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(status="ready", failure_reason=None, processed_at=now)
        )
        db.commit()


def fail_job(session_factory: SessionFactory, job: ClaimedJob, failure: str, error_message: str) -> None:
    """Marks the job and its document failed (PRC-02).

    `failure` is the reason the owner sees; `error_message` the technical one, kept with the job.
    UPDATE statements rather than loaded objects: if the document was deleted meanwhile, they simply
    change nothing.
    """
    with session_factory() as db:
        db.execute(
            update(ProcessingJob)
            .where(ProcessingJob.id == job.id)
            .values(status="failed", error_message=error_message, finished_at=datetime.now(UTC))
        )
        db.execute(
            update(Document).where(Document.id == job.document_id).values(status="failed", failure_reason=failure)
        )
        db.commit()


def recover_interrupted_jobs(session_factory: SessionFactory) -> int:
    """Fails the jobs that were running when the worker last stopped, and their documents (PRC-09).

    Ctrl+C lets the current document finish, but a crash, a power cut or a forced stop leaves its job
    running, and its document Processing, for ever. Failed, they can be retried (PRC-08). Returns how many.
    Call it only when the worker starts: it assumes this is the only worker, so no running job can be
    another worker's (docs/DATABASE.md §5).
    """
    with session_factory() as db:
        # RETURNING gives back a value from every row the UPDATE changed: here, the jobs' documents
        document_ids = db.scalars(
            update(ProcessingJob)
            .where(ProcessingJob.status == "running")
            .values(status="failed", error_message="The worker stopped during this job.", finished_at=datetime.now(UTC))
            .returning(ProcessingJob.document_id)
        ).all()
        if document_ids:
            db.execute(
                update(Document)
                .where(Document.id.in_(document_ids))
                .values(status="failed", failure_reason=INTERRUPTED)
            )
        db.commit()
    return len(document_ids)


def run_next_job(session_factory: SessionFactory) -> bool:
    """Runs one job, if there is one. Returns whether there was."""
    job = claim_next_job(session_factory)
    if job is None:
        return False

    logger.info("Processing document %s (job %s)", job.document_id, job.id)
    try:
        chunks, vectors = process(job)
        # Saving is inside the try too: if it fails, the document fails, instead of staying Processing
        finish_job(session_factory, job, chunks, vectors)
    except ProcessingError as error:
        # The error that caused it, if any, is kept with the job, but not shown to the owner
        details = f"{error} ({error.__cause__!r})" if error.__cause__ else str(error)
        logger.info("Document %s failed: %s", job.document_id, details)
        fail_job(session_factory, job, str(error), details)
    except Exception as error:
        # A bug, or something nobody foresaw. The traceback goes to the log, the error to the job.
        logger.exception("Processing document %s failed unexpectedly", job.document_id)
        fail_job(session_factory, job, UNEXPECTED_FAILURE, repr(error))
    else:
        logger.info("Document %s is ready", job.document_id)
    return True


def run(session_factory: SessionFactory, stop: threading.Event) -> None:
    """Runs jobs until `stop` is set. When there's nothing to do, it looks again every POLL_SECONDS."""
    while not stop.is_set():
        try:
            worked = run_next_job(session_factory)
        except OperationalError:
            # The database is unreachable, e.g. restarting. Keep trying instead of stopping the worker.
            logger.warning("Can't reach the database. Trying again in %s seconds.", POLL_SECONDS)
            worked = False
        if not worked:
            stop.wait(POLL_SECONDS)
