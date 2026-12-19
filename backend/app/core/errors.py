"""The API's error format (docs/API.md, ADR-013).

Every error response has the same JSON body:

    {"code": "document_not_found", "detail": "A sentence a person can act on."}

Validation errors (422) add one entry per invalid field:

    {"code": "validation_error", "detail": "...", "errors": [{"field": "email", "message": "..."}]}

Routes and services report a problem by raising an AppError subclass, e.g.
`raise NotFoundError("This document doesn't exist, or it isn't shared with you.", code="document_not_found")`.
The handlers below turn every exception into this format, including FastAPI's own errors.
"""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    """The body of every error response. Also shown in the API docs."""

    code: str
    detail: str
    errors: list[FieldError] | None = None


class AppError(Exception):
    """An error the API reports on purpose. Each subclass fixes the HTTP status and a default message."""

    status_code: int = 400
    code: str = "bad_request"
    detail: str = "The request couldn't be processed."

    def __init__(self, detail: str | None = None, *, code: str | None = None, headers: dict[str, str] | None = None):
        self.detail = detail or self.detail
        self.code = code or self.code
        self.headers = headers
        super().__init__(self.detail)


class NotAuthenticatedError(AppError):
    """401: no valid session. The user needs to sign in (again)."""

    status_code = 401
    code = "not_authenticated"
    detail = "Your session has ended. Sign in again to continue."


class PermissionDeniedError(AppError):
    """403: signed in, but not allowed. For documents, use NotFoundError instead (SEC-03)."""

    status_code = 403
    code = "permission_denied"
    detail = "You don't have permission to do this. If you need it, ask an Admin."


class NotFoundError(AppError):
    """404: doesn't exist, or the user may not know it exists (SEC-03)."""

    status_code = 404
    code = "not_found"
    detail = "This item doesn't exist, or you don't have access to it."


class ConflictError(AppError):
    """409: the request clashes with the current state, e.g. an email address that's already used."""

    status_code = 409
    code = "conflict"
    detail = "This clashes with something that already exists. Refresh the page and try again."


class FileTooLargeError(AppError):
    """413: an upload over the Admin's size limit (DOC-02, SET-01)."""

    status_code = 413
    code = "file_too_large"
    detail = "This file is over the upload limit. Upload a smaller file, or ask an Admin to raise the limit."


class UnsupportedFileTypeError(AppError):
    """415: an upload that isn't a PDF or TXT file, judged by its content (DOC-02)."""

    status_code = 415
    code = "unsupported_file_type"
    detail = "Only PDF and TXT files can be uploaded."


class TooManyAttemptsError(AppError):
    """429: too many attempts in a short time. Pass a Retry-After header with the seconds to wait."""

    status_code = 429
    code = "too_many_attempts"
    detail = "There were too many attempts. Wait a few minutes, then try again."


class ServiceUnavailableError(AppError):
    """503: something the API depends on isn't running or isn't answering, such as Ollama."""

    status_code = 503
    code = "service_unavailable"
    detail = "Part of the app isn't available right now. Try again in a minute; if it keeps happening, tell your Admin."


def error_responses(*status_codes: int) -> dict[int | str, dict]:
    """Documents a route's possible errors in the API docs: `@router.get(..., responses=error_responses(404))`."""
    return {status: {"model": ErrorResponse, "description": HTTPStatus(status).phrase} for status in status_codes}


def error_response(
    status_code: int,
    code: str,
    detail: str,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(code=code, detail=detail, errors=errors)
    return JSONResponse(body.model_dump(exclude_none=True), status_code=status_code, headers=headers)


async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.detail, headers=exc.headers)


# Messages for errors FastAPI raises itself, such as an address with no route
_HTTP_DETAILS = {
    404: "There's nothing at this address.",
    405: "This address doesn't accept this kind of request.",
}


async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    phrase = HTTPStatus(exc.status_code).phrase
    code = phrase.lower().replace(" ", "_").replace("-", "_")  # "Not Found" -> "not_found"
    detail = exc.detail if isinstance(exc.detail, str) and exc.detail != phrase else None
    return error_response(
        exc.status_code,
        code,
        detail or _HTTP_DETAILS.get(exc.status_code, f"{phrase}."),
        headers=exc.headers,
    )


_REQUEST_PARTS = {"body", "query", "path", "header", "cookie"}


def _field_error(error: dict) -> FieldError:
    if error["type"] == "json_invalid":
        return FieldError(field="body", message="The request body isn't valid JSON.")
    # loc is where the problem is, e.g. ("body", "email") or ("query", "limit"); keep only the field's path
    loc = [str(part) for part in error["loc"]]
    if loc and loc[0] in _REQUEST_PARTS:
        loc = loc[1:]
    # Pydantic puts "Value error, " in front of messages from our own validators
    message = error["msg"].removeprefix("Value error, ")
    return FieldError(field=".".join(loc) or "body", message=message)


async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Built from each error's location and message only. FastAPI's default response also sends back
    # "input", the value that was submitted, which for a sign-in form would include the password.
    return error_response(
        422,
        "validation_error",
        "Some of the information sent isn't valid. Check the fields listed and try again.",
        errors=[_field_error(error) for error in exc.errors()],
    )


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # The client gets a general message only: a traceback can reveal code, SQL or data.
    # No logging here: Starlette re-raises the exception after this handler, and Uvicorn logs the full traceback.
    return error_response(
        500,
        "internal_error",
        "Something went wrong on the server. Try again, and if it keeps happening, tell your Admin.",
    )


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
