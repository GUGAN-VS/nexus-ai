"""Documents (DOC-01 to DOC-05, PRC-08): uploading, listing, deleting and retrying, with the access rules (SRS §4).

Every access check is here, in the service, so every caller gets the same rules (SEC-02). A document the
user can't access is reported as not found, exactly like one that doesn't exist (SEC-03).
"""

import logging
import uuid
from collections.abc import AsyncIterator

from sqlalchemy import ColumnElement, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.modules.documents import storage
from app.modules.documents.models import Document
from app.modules.processing import service as processing_service
from app.modules.settings import service as settings_service
from app.modules.sharing.models import DocumentShare
from app.modules.users.models import User

logger = logging.getLogger(__name__)

# Long enough for any real file name; most file systems allow 255 characters
MAX_FILENAME_LENGTH = 255


class DocumentNotFoundError(NotFoundError):
    code = "document_not_found"
    detail = "This document doesn't exist, or it isn't shared with you."


class DocumentNotFailedError(ConflictError):
    code = "document_not_failed"
    detail = "Only a document whose processing failed can be retried."


def clean_filename(value: str) -> str:
    """The name to show for an upload. Raises ValueError saying what to fix."""
    # Only the last part of a path: some tools send the whole path, such as C:\Users\asha\report.pdf
    name = value.replace("\\", "/").split("/")[-1].strip()
    if not name:
        raise ValueError("Give the file's name, such as report.pdf.")
    if len(name) > MAX_FILENAME_LENGTH:
        raise ValueError(f"Use a file name of at most {MAX_FILENAME_LENGTH} characters.")
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise ValueError("The file name has characters that aren't allowed. Rename the file and try again.")
    return name


def in_library_of(user: User) -> ColumnElement[bool]:
    """The documents in a user's library (DOC-03): their own, and the ones shared with them (SHR-01).

    A condition for a query's WHERE, so the database itself leaves out everything else (SEC-02).
    The share is looked up each time, so a revoked share stops counting at once (SHR-03). Chat search
    uses it too (CHT-02), so the library and search can never disagree.
    """
    shared_with_user = select(DocumentShare.document_id).where(DocumentShare.user_id == user.id)
    return or_(Document.owner_id == user.id, Document.id.in_(shared_with_user))


async def upload_document(
    db: AsyncSession, owner: User, *, filename: str, chunks: AsyncIterator[bytes], size_hint: int | None
) -> Document:
    """Saves an uploaded file, and creates its document (status Uploaded) and its processing job. Commits.

    DOC-01, DOC-02, PRC-01: the worker processes it in the background.
    """
    filename = clean_filename(filename)
    content_type = storage.content_type_for(filename)
    # The limit when the upload starts: a later change applies to new uploads only (SET-02)
    max_mb = await settings_service.get_max_upload_mb(db)
    # End the transaction before receiving the file. A slow upload then doesn't keep a database connection busy.
    await db.commit()

    storage_key, size = await storage.save_upload(chunks, content_type=content_type, max_mb=max_mb, size_hint=size_hint)
    try:
        document = Document(
            owner_id=owner.id,
            original_filename=filename,
            content_type=content_type,
            size_bytes=size,
            storage_key=storage_key,
            status="uploaded",
        )
        db.add(document)
        await db.flush()
        processing_service.enqueue(db, document.id)
        # Read back the values PostgreSQL filled in, and the owner
        await db.refresh(document)
        await db.commit()
    except BaseException:
        # No document, so no file either
        storage.delete_file_now(storage_key)
        raise
    return document


async def list_library(db: AsyncSession, user: User) -> list[Document]:
    """The user's library, newest first (DOC-03). Admins see all documents through list_all_documents."""
    query = select(Document).where(in_library_of(user)).order_by(Document.created_at.desc())
    return list(await db.scalars(query))


async def list_all_documents(db: AsyncSession) -> list[Document]:
    """Every user's documents, newest first (DOC-04). For Admins only: the router makes sure."""
    return list(await db.scalars(select(Document).order_by(Document.created_at.desc())))


async def get_document(db: AsyncSession, user: User, document_id: uuid.UUID) -> Document:
    """A document the user may see: one in their library, or any document for an Admin (SRS §4)."""
    query = select(Document).where(Document.id == document_id)
    if user.role != "admin":
        query = query.where(in_library_of(user))
    document = await db.scalar(query)
    if document is None:
        raise DocumentNotFoundError()
    return document


async def get_document_to_manage(db: AsyncSession, user: User, document_id: uuid.UUID) -> Document:
    """A document the user may change: delete, share or retry. Only its owner or an Admin may (SRS §4)."""
    document = await get_document(db, user, document_id)
    if document.owner_id != user.id and user.role != "admin":
        # Someone it's shared with can see it (SHR-02), so "not found" would be wrong here
        raise PermissionDeniedError("Only the document's owner or an Admin can do this.")
    return document


async def delete_document(db: AsyncSession, user: User, document_id: uuid.UUID) -> None:
    """Deletes a document and its file (DOC-05). Only its owner or an Admin may. Commits."""
    document = await get_document_to_manage(db, user, document_id)

    # The database first. Later tables (shares, chunks, jobs) go with it: their foreign keys use CASCADE.
    await db.execute(delete(Document).where(Document.id == document.id))
    await db.commit()
    # Then the file (docs/DATABASE.md §3). If that fails, the document is gone anyway; only an unused file remains.
    try:
        await storage.delete_file(document.storage_key)
    except OSError:
        logger.warning("Couldn't delete the file of document %s", document.id, exc_info=True)


async def retry_processing(db: AsyncSession, user: User, document_id: uuid.UUID) -> Document:
    """Queues a failed document to be processed again (PRC-08). Only its owner or an Admin may. Commits.

    The document goes back to Uploaded, and a new job, the next attempt, waits for the worker.
    """
    document = await get_document_to_manage(db, user, document_id)
    # Read the status again, locking the row until the commit: of two retries at the same moment, the
    # second waits, then finds the document Uploaded, instead of queuing a second job.
    status = await db.scalar(select(Document.status).where(Document.id == document.id).with_for_update())
    if status is None:  # deleted meanwhile
        raise DocumentNotFoundError()
    if status != "failed":
        raise DocumentNotFailedError()

    document.status = "uploaded"
    document.failure_reason = None
    await processing_service.enqueue_again(db, document.id)
    await db.commit()
    return document
