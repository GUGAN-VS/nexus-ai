"""Documents (DOC-01 to DOC-05, PRC-08): /api/documents, and /api/admin/documents for Admins (DOC-04).

The access rules are in service.py. These routes only translate between HTTP and the service.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import AfterValidator

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth.dependencies import CurrentUser
from app.modules.documents import service
from app.modules.documents.schemas import DocumentDetails, DocumentList

router = APIRouter(prefix="/documents", tags=["documents"])
# Goes under /api/admin (app/main.py), where every route requires an Admin
admin_router = APIRouter(prefix="/documents", tags=["admin: documents"])

# The upload's request body is the file itself (ADR-014). The route reads it as a stream, so FastAPI can't
# describe it; this tells the API docs, which then offer a file picker.
FILE_AS_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}

# The file's name, checked with the service's rules: a name that breaks them gets a 422 under "filename"
Filename = Annotated[
    str, Query(description="The file's name, such as report.pdf"), AfterValidator(service.clean_filename)
]


@router.post("", status_code=201, responses=error_responses(400, 401, 403, 413, 415, 422), openapi_extra=FILE_AS_BODY)
async def upload_document(request: Request, filename: Filename, user: CurrentUser, db: DbSession) -> DocumentDetails:
    """Uploads a PDF or TXT file (DOC-01, DOC-02). Send the file as the request body, and its name in `filename`.

    Errors: 413 `file_too_large` (over the Admin's limit), 415 `unsupported_file_type` (not a PDF or a UTF-8
    text file, judged by its content), 400 `empty_file`.
    """
    # The size the client announced, if any. The file is still counted as it arrives.
    content_length = request.headers.get("content-length", "")
    size_hint = int(content_length) if content_length.isdigit() else None
    document = await service.upload_document(db, user, filename=filename, chunks=request.stream(), size_hint=size_hint)
    return DocumentDetails.model_validate(document)


@router.get("", responses=error_responses(401, 403))
async def list_documents(user: CurrentUser, db: DbSession) -> DocumentList:
    """The user's library, newest first: their own documents and the ones shared with them (DOC-03).
    Each document has its owner, so the frontend can split the list into My documents and Shared with me."""
    documents = await service.list_library(db, user)
    return DocumentList(items=[DocumentDetails.model_validate(document) for document in documents])


@router.get("/{document_id}", responses=error_responses(401, 403, 404))
async def read_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentDetails:
    """One document. Errors: 404 `document_not_found`, also for a document the user can't access (SEC-03)."""
    return DocumentDetails.model_validate(await service.get_document(db, user, document_id))


@router.delete("/{document_id}", status_code=204, responses=error_responses(401, 403, 404))
async def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Deletes a document and its file (DOC-05). Only its owner or an Admin can.

    Errors: 404 `document_not_found`.
    """
    await service.delete_document(db, user, document_id)


@router.post("/{document_id}/retry", responses=error_responses(401, 403, 404, 409))
async def retry_processing(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocumentDetails:
    """Processes a failed document again (PRC-08). Only its owner or an Admin can.

    Returns the document, now Uploaded: the worker takes it from there. Errors: 404 `document_not_found`,
    403 `permission_denied` for someone it's shared with, 409 `document_not_failed`.
    """
    return DocumentDetails.model_validate(await service.retry_processing(db, user, document_id))


@admin_router.get("", responses=error_responses(401, 403))
async def list_all_documents(db: DbSession) -> DocumentList:
    """Every user's documents, newest first (DOC-04)."""
    documents = await service.list_all_documents(db)
    return DocumentList(items=[DocumentDetails.model_validate(document) for document in documents])
