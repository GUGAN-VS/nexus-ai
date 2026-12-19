"""Uploaded files on disk (ADR-006): receiving, checking and deleting them.

Each file is stored in UPLOAD_DIR (app/core/config.py) under a UUID the server generates (SEC-04), so a
file's own name never becomes a path on the server. The database keeps that UUID as documents.storage_key.
"""

import codecs
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import anyio

from app.core.config import get_settings
from app.core.errors import AppError, FileTooLargeError, UnsupportedFileTypeError
from app.modules.documents.models import ContentType

# The file types Nexus AI accepts, by the end of the file's name (DOC-01)
CONTENT_TYPES: dict[str, ContentType] = {".pdf": "application/pdf", ".txt": "text/plain"}
# Every PDF file starts with these bytes
PDF_SIGNATURE = b"%PDF-"


class EmptyFileError(AppError):
    code = "empty_file"
    detail = "This file is empty. Choose a file that has some text in it."


def path_for(storage_key: str) -> Path:
    return get_settings().upload_dir / storage_key


def content_type_for(filename: str) -> ContentType:
    """The type the file's name claims. Raises UnsupportedFileTypeError unless it ends in .pdf or .txt."""
    content_type = CONTENT_TYPES.get(Path(filename).suffix.lower())
    if content_type is None:
        raise UnsupportedFileTypeError()
    return content_type


class _PdfCheck:
    """A PDF must start with the PDF signature, whatever its name says (DOC-02)."""

    def __init__(self) -> None:
        self._start = b""

    def feed(self, chunk: bytes) -> None:
        if len(self._start) < len(PDF_SIGNATURE):
            self._start += chunk[: len(PDF_SIGNATURE) - len(self._start)]
            if len(self._start) == len(PDF_SIGNATURE):
                self.finish()

    def finish(self) -> None:
        if self._start != PDF_SIGNATURE:
            raise UnsupportedFileTypeError(
                "This file isn't a valid PDF, although its name ends in .pdf. Save it as a PDF again and upload it."
            )


class _TextCheck:
    """A text file must be UTF-8 (ADR-009) and have no NUL characters, which only binary files contain."""

    def __init__(self) -> None:
        # An incremental decoder takes the file piece by piece. A character split across two pieces is fine:
        # the decoder keeps the first part until the rest arrives.
        self._decoder = codecs.getincrementaldecoder("utf-8")()

    def feed(self, chunk: bytes, final: bool = False) -> None:
        try:
            text = self._decoder.decode(chunk, final)
        except UnicodeDecodeError:
            raise UnsupportedFileTypeError(
                "This text file isn't saved as UTF-8. Save it again with UTF-8 encoding, then upload it."
            ) from None
        if "\x00" in text:
            raise UnsupportedFileTypeError("This file isn't plain text, although its name ends in .txt.")

    def finish(self) -> None:
        # final=True: a character still waiting for its last bytes is an error now
        self.feed(b"", final=True)


async def save_upload(
    chunks: AsyncIterator[bytes], *, content_type: ContentType, max_mb: int, size_hint: int | None
) -> tuple[str, int]:
    """Writes an uploaded file to disk as it arrives, checking it on the way (DOC-02). Returns its key and size.

    The checks run while the file arrives, so a file that's too large or of the wrong type is refused as soon
    as that's clear. Nothing is kept from a refused file. `size_hint` is the size the client announced.
    """
    max_bytes = max_mb * 1024 * 1024
    too_large = FileTooLargeError(
        f"This file is over the {max_mb} MB upload limit. Upload a smaller file, or ask an Admin to raise the limit."
    )
    # Refuse at once if the client already said how big the file is
    if size_hint is not None and size_hint > max_bytes:
        raise too_large

    storage_key = str(uuid.uuid4())
    path = path_for(storage_key)
    check = _PdfCheck() if content_type == "application/pdf" else _TextCheck()
    size = 0
    await anyio.Path(path.parent).mkdir(parents=True, exist_ok=True)
    try:
        # anyio runs each file operation in a thread, so the server keeps serving other requests meanwhile
        async with await anyio.open_file(path, "wb") as file:
            async for chunk in chunks:
                # Counted here too: a client can send a file without announcing its size, or lie about it
                size += len(chunk)
                if size > max_bytes:
                    raise too_large
                check.feed(chunk)
                await file.write(chunk)
        if size == 0:
            raise EmptyFileError()
        check.finish()
    except BaseException:
        # Also when the client disconnects halfway. A plain (not async) delete still works while cancelling.
        delete_file_now(storage_key)
        raise
    return storage_key, size


def delete_file_now(storage_key: str) -> None:
    path_for(storage_key).unlink(missing_ok=True)


async def delete_file(storage_key: str) -> None:
    await anyio.Path(path_for(storage_key)).unlink(missing_ok=True)
