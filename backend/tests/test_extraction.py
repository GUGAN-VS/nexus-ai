"""Text extraction and cleaning (app/modules/processing/extraction.py): PRC-03, PRC-04, PRC-07, ADR-009.

These tests need no database: they read files from pytest's temporary folder.
"""

import io
from collections.abc import Callable
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from app.modules.processing import extraction
from app.modules.processing.errors import ProcessingError
from app.modules.processing.extraction import Page, clean_text, extract_pages

MakePdf = Callable[[list[str]], bytes]


def save(folder: Path, content: bytes) -> Path:
    path = folder / "document"
    path.write_bytes(content)
    return path


def encrypt(pdf: bytes, user_password: str) -> bytes:
    """The PDF, encrypted. An empty user password opens it without asking, like many "protected" PDFs."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    writer.encrypt(user_password=user_password, owner_password="the owner's password", algorithm="AES-256")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def test_a_pdf_keeps_its_page_numbers(tmp_path: Path, make_pdf: MakePdf) -> None:
    pdf = make_pdf(["First page.\nIts second line.", "", "Third page."])

    pages = extract_pages(save(tmp_path, pdf), "application/pdf")

    # The empty second page is left out, and the third keeps its number
    assert pages == [Page(1, "First page.\nIts second line."), Page(3, "Third page.")]


def test_a_pdf_without_text_fails_with_the_prc07_message(tmp_path: Path, make_pdf: MakePdf) -> None:
    path = save(tmp_path, make_pdf(["", "   "]))

    with pytest.raises(ProcessingError) as raised:
        extract_pages(path, "application/pdf")
    assert str(raised.value) == "Scanned or image-only PDFs are not supported yet."


def test_a_damaged_pdf_fails_and_keeps_the_cause(tmp_path: Path) -> None:
    path = save(tmp_path, b"%PDF-1.7\n% Only the start of a PDF\n")

    with pytest.raises(ProcessingError) as raised:
        extract_pages(path, "application/pdf")
    assert str(raised.value) == extraction.DAMAGED
    # The error pypdf raised, which the worker keeps with the job
    assert raised.value.__cause__ is not None


def test_a_pdf_that_needs_a_password_fails(tmp_path: Path, make_pdf: MakePdf) -> None:
    path = save(tmp_path, encrypt(make_pdf(["Secret."]), user_password="open sesame"))

    with pytest.raises(ProcessingError) as raised:
        extract_pages(path, "application/pdf")
    assert str(raised.value) == extraction.PASSWORD_PROTECTED


def test_a_pdf_encrypted_without_a_password_is_read(tmp_path: Path, make_pdf: MakePdf) -> None:
    path = save(tmp_path, encrypt(make_pdf(["Not so secret."]), user_password=""))

    assert extract_pages(path, "application/pdf") == [Page(1, "Not so secret.")]


def test_a_text_file_is_one_page_without_a_number(tmp_path: Path) -> None:
    # Saved by Notepad: a byte order mark at the start, and Windows line breaks
    text = "\ufeffFirst  line.\r\nSecond\tline.  \r\n\r\n\r\n\r\nAfter the gap."
    path = save(tmp_path, text.encode())

    assert extract_pages(path, "text/plain") == [Page(None, "First line.\nSecond line.\n\nAfter the gap.")]


def test_a_text_file_with_only_whitespace_fails(tmp_path: Path) -> None:
    path = save(tmp_path, b"  \r\n\t\n\n")

    with pytest.raises(ProcessingError) as raised:
        extract_pages(path, "text/plain")
    assert str(raised.value) == extraction.BLANK_TEXT_FILE


@pytest.mark.parametrize(
    ("text", "cleaned"),
    [
        pytest.param("one\r\ntwo\rthree", "one\ntwo\nthree", id="line breaks"),
        pytest.param("page one\fpage two", "page one\npage two", id="form feed"),
        pytest.param("  lots   of\t\tspace  ", "lots of space", id="spaces and tabs"),
        pytest.param("one\n\n\n\n\ntwo", "one\n\ntwo", id="blank lines"),
        pytest.param("one\n   \n \t \ntwo", "one\n\ntwo", id="lines of spaces"),
        pytest.param("\n\n  text  \n\n", "text", id="ends"),
        pytest.param("\ufb01nd the \ufb02ow", "find the flow", id="ligatures"),
        pytest.param("non\u00a0breaking", "non breaking", id="non-breaking space"),
        pytest.param("soft\u00adhyphen, zero\u200bwidth", "softhyphen, zerowidth", id="invisible"),
        pytest.param("bell\u0007 rings", "bell rings", id="control character"),
        pytest.param("well-\nknown", "well-\nknown", id="hyphen kept"),
    ],
)
def test_clean_text(text: str, cleaned: str) -> None:
    assert clean_text(text) == cleaned
