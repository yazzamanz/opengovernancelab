"""What a proposition to Stortinget says about the consultations behind it.

A proposition on regjeringen.no is one page per chapter. Three addresses are asked for, and no others:

* the resolver, ``https://www.regjeringen.no/id/PRP…``, which Stortinget's own data links to
* the proposition's page under ``/no/dokumenter/``
* one chapter of it, ``…/id3096609/?ch=2``

Only the paragraphs that say a proposal was sent on consultation are kept, each with the dates as written. The
rest of the text is read and left. A paragraph of this kind names ministries and bodies, not private persons.

``statements`` reads a sending only where a full date stands beside it ("sendte 9. oktober 2024 på høring").
"I 2021 ble høringsinstansene invitert" has no full date and is not read. A sentence that says a proposal has
*not* been on consultation is counted, not read as a sending.
"""

from __future__ import annotations

import html
import re
from datetime import date
from typing import Any

HOST = "https://www.regjeringen.no"
MAX_CHAPTERS = 99
_RESOLVER_RE = re.compile(r"^https://www\.regjeringen\.no/id/PRP[0-9A-Z]{6,40}$")
_PAGE_RE = re.compile(r"^https://www\.regjeringen\.no/no/dokumenter/[^?#]*/id(\d+)/$")
_CHAPTER_RE = re.compile(r"^https://www\.regjeringen\.no/no/dokumenter/[^?#]*/id(\d+)/\?ch=([1-9]\d?)$")
_CHAPTER_LINK_RE = re.compile(r'href="(/no/dokumenter/[^"?#]*/id\d+/)\?ch=(\d{1,2})["&#]')

MONTHS = {name: number for number, name in enumerate(
    ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"), 1)}
_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})\.\s*(" + "|".join(MONTHS) + r")\s+(\d{4})(?!\s*nr\b)", re.IGNORECASE)
_ON_CONSULTATION = r"p[åa]\s+(?:\w+\s+){0,2}h[øo]y?ring\b"
# "sendte … på høring", "på høring … ble sendt", and "høringsnotat 28. juni 2024".
_IN_SENTENCE = r"(?:[^.;]|(?<=\d)\.)"  # any character of the same sentence; the full stop of "9. oktober" does not end it
_SENDING_RE = re.compile(
    r"\bsend\w*\b" + _IN_SENTENCE + r"{0,220}?" + _ON_CONSULTATION + r"|" + _ON_CONSULTATION + _IN_SENTENCE + r"{0,60}?\bsend\w*\b"
    r"|h[øo]y?rings(?:notat|brev)\w*\s+(?:av\s+|fr[åa]\s+|datert\s+)?(?=\d{1,2}\.\s*[a-z]+\s+\d{4})", re.IGNORECASE)
_DEADLINE_RE = re.compile(r"frist\w*\b[^.;]{0,60}?$", re.IGNORECASE)
_NOT_CONSULTED_RE = re.compile(r"\bikk[je]e?\s+(?:vore|vært|v[oe]rt[en]?\s+sendt|sendt)\s+p[åa]\s+(?:\w+\s+)?h[øo]y?ring", re.IGNORECASE)
_FUTURE_RE = re.compile(r"\b(?:vil|skal|tar sikte p[åa]|tek sikte p[åa]|b[øo]r)\b[^.;]{0,80}$", re.IGNORECASE)
WINDOW = 260  # characters of a paragraph read on each side of the words that state a sending


class NotAllowed(ValueError):
    pass


def allowed(address: str) -> str:
    """The address, when it is one of the three shapes this reader may ask for. Otherwise ``NotAllowed``."""
    if _RESOLVER_RE.match(address) or _PAGE_RE.match(address) or _CHAPTER_RE.match(address):
        return address
    raise NotAllowed(f"not an address this reader may request: {address}")


def resolver_address(proposition_id: str) -> str:
    return allowed(f"{HOST}/id/{proposition_id.rsplit(':', 1)[-1]}")


def chapter_address(page_address: str, chapter: int) -> str:
    return allowed(f"{page_address}?ch={chapter}")


def page_and_chapters(markup: str) -> tuple[str, int] | None:
    """The proposition's own address and its number of chapters, from the chapter links of any of its pages."""
    found = _CHAPTER_LINK_RE.findall(markup)
    if not found:
        return None
    paths = {path for path, _ in found}
    if len(paths) != 1:
        return None
    return HOST + paths.pop(), min(max(int(chapter) for _, chapter in found), MAX_CHAPTERS)


def paragraphs(markup: str) -> list[str]:
    """The paragraphs and headings of one chapter page, as text. Empty when the page has no chapter text."""
    start = markup.find("data-longdoc-content ")
    if start < 0:
        start = markup.find("data-longdoc-content>")
    if start < 0:
        return []
    body = markup[markup.find(">", start) + 1:]
    end = body.find("longdoc-paging")
    body = body[:body.rfind("<", 0, end)] if end > 0 else body
    body = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S | re.I)
    body = re.sub(r"</(?:p|h[1-6]|li|td|th|div)>", "\n", body, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return [p for p in (re.sub(r"\s+", " ", part).strip() for part in text.split("\n")) if p]


def _iso(match: re.Match) -> str | None:
    try:
        return date(int(match.group(3)), MONTHS[match.group(2).lower()], int(match.group(1))).isoformat()
    except ValueError:
        return None


def _is_deadline(text: str, start: int) -> bool:
    return bool(_DEADLINE_RE.search(text[max(0, start - 70):start]))


def statements(chapter_paragraphs: list[str]) -> dict[str, Any]:
    """Every sending on consultation a chapter states with a full date, and how often it says "not consulted".

    One statement per sending date in a paragraph. ``deadline`` is the date that follows the word "frist" in the
    same paragraph, or in the paragraph right after when that one opens with the deadline.
    """
    found: list[dict[str, Any]] = []
    not_consulted = 0
    for number, paragraph in enumerate(chapter_paragraphs):
        not_consulted += len(_NOT_CONSULTED_RE.findall(paragraph))
        seen: set[str] = set()
        for sending in _SENDING_RE.finditer(paragraph):
            if _FUTURE_RE.search(paragraph[max(0, sending.start() - 90):sending.start() + 5]):
                continue
            lo, hi = max(0, sending.start() - WINDOW), min(len(paragraph), sending.end() + WINDOW)
            dates = [(m, _iso(m)) for m in _DATE_RE.finditer(paragraph, lo, hi)]
            dates = [(m, iso) for m, iso in dates if iso]
            sent = [(m, iso) for m, iso in dates if not _is_deadline(paragraph, m.start())]
            if not sent:
                continue
            # the sending date is the one nearest the words that state the sending
            middle = (sending.start() + sending.end()) // 2
            match, iso = min(sent, key=lambda pair: abs((pair[0].start() + pair[0].end()) // 2 - middle))
            if iso in seen:
                continue
            seen.add(iso)
            deadline = next((d for m, d in dates if m.start() > match.start() and _is_deadline(paragraph, m.start())), None)
            if deadline is None and number + 1 < len(chapter_paragraphs):
                following = chapter_paragraphs[number + 1]
                opening = _DATE_RE.search(following[:120])
                if opening and _is_deadline(following, opening.start()):
                    deadline = _iso(opening)
            found.append({
                "sent_as_written": iso,
                "deadline_as_written": deadline if deadline and deadline >= iso else None,
                "passage": paragraph[max(0, match.start() - 200):match.end() + 260],
                "paragraph_number": number,
            })
    return {"statements": found, "not_consulted_sentences": not_consulted}
