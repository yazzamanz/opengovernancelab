"""The lines of a PDF in the order they were set, each with its place and its type (issue #574).

This is the only file that uses ``pypdf``. Kudos also gives a plain text of each document, but that text mixes the two
columns of a page where a heading stands between them, so a remark can come after the heading of another section. The PDF
holds the text in the order it was set, one column after the other.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from typing import Any


class NotRead(ValueError):
    """The file is not a PDF this reader can get text from."""


@dataclass(frozen=True)
class Line:
    page: int  # from 1
    x: float
    y: float  # from the foot of the page
    size: float
    font: str  # the font most of the line is set in
    text: str


# "Annet ledd" in italic and "første punktum" after it: a new word, while "ledd" and "ene" are one.
_WORD_ENDS = re.compile(r"\b(?:ledd|punktum)$")
_ENDING = re.compile(r"(?:et|ene|a|enes)\b")


def _joined(pieces: list[str]) -> str:
    """Pieces of one line. The space between two of them is a move of the pen in some files, and no character."""
    out = ""
    for piece in pieces:
        apart = piece[:1].isalnum() and (out.endswith("§") or (_WORD_ENDS.search(out) and not _ENDING.match(piece)))
        out += (" " if apart else "") + piece
    return out.replace("\u00a0", " ").strip(" \t\r\n")


def _opened(body: bytes) -> Any:
    """The file, when anyone may open it and take text out of it. The only password tried is the empty one, which is no password:
    a file that wants another, or whose own flags do not allow copying, is not read."""
    from pypdf import PasswordType, PdfReader
    from pypdf.constants import UserAccessPermissions

    reader = PdfReader(io.BytesIO(body))
    if reader.is_encrypted:
        if reader.decrypt("") == PasswordType.NOT_DECRYPTED:
            raise NotRead("the file has a password")
        allowed = reader.user_access_permissions
        if allowed is None or not allowed & UserAccessPermissions.EXTRACT:
            raise NotRead("the file does not allow copying of its text")
    return reader


def lines(body: bytes) -> list[Line]:
    from pypdf.errors import DependencyError, PyPdfError

    logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # it says of every old font that another package could read it better
    out: list[Line] = []
    try:
        for number, page in enumerate(_opened(body).pages, start=1):
            pieces: list[tuple[float, float, float, str, str]] = []

            def keep(text: str, _cm: Any, tm: list[float], font: Any, size: float, pieces: list[Any] = pieces) -> None:
                if text.strip():
                    name = str((font or {}).get("/BaseFont", "")).split("+")[-1].lstrip("/")
                    pieces.append((tm[4], tm[5], abs(tm[3] or tm[1]) * size, name, text))

            page.extract_text(visitor_text=keep)
            line: list[tuple[float, float, float, str, str]] = []
            for piece in [*pieces, None]:
                if line and (piece is None or abs(piece[1] - line[0][1]) > 2 or line[-1][4].endswith("\n")):
                    letters: dict[str, int] = {}
                    for _, _, _, font, text in line:
                        letters[font] = letters.get(font, 0) + len(text.strip())
                    if words := _joined([p[4] for p in line]):
                        out.append(Line(number, line[0][0], line[0][1], line[0][2], max(letters, key=lambda f: letters[f]), words))
                    line = []
                if piece is not None:
                    line.append(piece)
    except NotRead:
        raise
    except (PyPdfError, DependencyError, ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError) as error:
        raise NotRead(f"{type(error).__name__}: {error}") from error
    if not out:
        raise NotRead("the file has no text")
    return out
