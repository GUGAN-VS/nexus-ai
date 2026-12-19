"""Text extraction and cleaning (PRC-03, PRC-04, PRC-07, ADR-009): the first step of processing a document.

A PDF is read page by page with pypdf, so every page keeps its number for citations (CHT-05). A TXT file
is one page without a number. The upload already checked that a TXT file is UTF-8 (DOC-02, ADR-014).
"""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError

from app.modules.processing.errors import ProcessingError

# The reasons the owner sees (PRC-08). NO_TEXT is the exact wording PRC-07 asks for.
NO_TEXT = "Scanned or image-only PDFs are not supported yet."
PASSWORD_PROTECTED = "This PDF is password-protected. Save a copy without the password and upload that."
DAMAGED = "This PDF can't be read, it may be damaged. Save it as a PDF again and upload it."
BLANK_TEXT_FILE = "This file has no text in it, only spaces and blank lines. Choose a file that has some text in it."

# A run of spaces, tabs and other whitespace inside one line
_SPACES = re.compile(r"\s+")
# Two or more blank lines in a row
_BLANK_LINES = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class Page:
    """The cleaned text of one page. `number` counts from 1, and is None for a TXT file, which has no pages."""

    number: int | None
    text: str


def extract_pages(path: Path, content_type: str) -> list[Page]:
    """The document's pages, cleaned. Pages without text are left out. content_type is the document's.

    Raises ProcessingError if there's no text at all, or the file can't be read.
    """
    if content_type == "application/pdf":
        pages = [Page(number, clean_text(text)) for number, text in _read_pdf(path)]
    else:
        # utf-8-sig drops the byte order mark that some editors, like Notepad, put at the start
        pages = [Page(None, clean_text(path.read_text(encoding="utf-8-sig")))]

    pages = [page for page in pages if page.text]
    if not pages:
        raise ProcessingError(NO_TEXT if content_type == "application/pdf" else BLANK_TEXT_FILE)
    return pages


def _read_pdf(path: Path) -> list[tuple[int, str]]:
    """Each page's number and raw text."""
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            # Many PDFs are encrypted only to restrict printing or copying, with an empty password to
            # open them. decrypt("") opens those. It returns 0 (NOT_DECRYPTED) when a real password is needed.
            if not reader.decrypt(""):
                raise ProcessingError(PASSWORD_PROTECTED)
        return [(number, page.extract_text()) for number, page in enumerate(reader.pages, start=1)]
    except ProcessingError:
        raise
    except FileNotDecryptedError as error:
        raise ProcessingError(PASSWORD_PROTECTED) from error
    except Exception as error:
        # pypdf raises many kinds of errors on a damaged file, not only its own PdfReadError. Only
        # pypdf runs in this block, so any error here means it couldn't read the file.
        raise ProcessingError(DAMAGED) from error


def clean_text(text: str) -> str:
    """Tidies extracted text (PRC-04) without changing its words.

    - Unicode NFKC normalization turns look-alike characters into their plain forms: the ligature "ﬁ"
      becomes "fi", a non-breaking space a normal space, full-width letters normal letters.
    - Every kind of line break (Windows' \\r\\n, old Macs' \\r, form feeds between pages) becomes \\n.
    - Invisible characters are removed: control characters, soft hyphens, zero-width spaces.
    - In each line, runs of spaces and tabs become one space, and spaces at either end go.
    - Two or more blank lines in a row become one.

    Hyphens at the end of a line stay: "well-" + "known" is "well-known", not "wellknown".
    """
    text = unicodedata.normalize("NFKC", text)
    lines = []
    # splitlines() splits at every kind of line break, not only \n
    for line in text.splitlines():
        line = "".join(character for character in line if not _is_invisible(character))
        lines.append(_SPACES.sub(" ", line).strip())
    return _BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


def _is_invisible(character: str) -> bool:
    """Control (Cc) and format (Cf) characters, except whitespace such as tabs, which becomes a space."""
    return unicodedata.category(character) in ("Cc", "Cf") and not character.isspace()
