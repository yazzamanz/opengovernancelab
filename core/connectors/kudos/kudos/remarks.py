"""What a bill says of each section it proposes: the text under a heading such as "Til § 3-8" (issue #574).

A bill (Prop. L, before October 2009 Ot.prp.) has near its end a chapter where the ministry explains the proposal section by
section. Its headings are set in another typeface than the text, in every bill from 2000 on that was looked at, and that is
how they are told from a sentence that only starts with the same words. **Kept is each such heading, the headings it stands
under, and the text down to the next heading, word for word.** Of the proposed law itself, which follows after "tilrår", only
the number and title of its sections are kept (``proposed``): they show when Stortinget gave a section another number.

A heading with no text of its own is kept with an empty list, so that nobody takes the text of the next one for it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from .pdf import Line

_RUNNING_HEAD = re.compile(r"\b(?:Ot\.\s?prp\.|Prop\.)\s*(?:nr\.\s*)?\d+")
_NUMBERED = re.compile(r"^\d{1,2}(?:\.\d{1,2})*\.?\s+\S")
# "Til § 4", "Til ny § 7 a", "Til lovens § 3", "Merknad til § 2", "Ad §§ 3 og 4", "Til kapittel 2 § 3", and "§ 3-8 Skolemiljø" alone.
SECTION_HEADING = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})*\.?\s+)?(?:(?:Til|Ad|(?:Merknad(?:er|ar)?|Kommentar(?:er|ar)?)\s+til)\s+(?:[^\s§.]+\s+){0,6}|(?:Til|Ad)(?=§))?§§?\s*\d", re.IGNORECASE)
# A new chapter or another law, set in italic or bold of the text's own typeface: "Til kapittel 3", "Til nr. 22 (endringer i ligningsloven)", "9. Lov 17. juli 1925 nr. 11
# om Svalbard". The text under it is not about the section before. "Til første ledd" and "Til bokstav b" are parts of a section, and are not here.
_ANOTHER_PART = re.compile(r"^(?:Til\s+(?:nr\b|kap|del\b|endring|lov\b|ikraft|overgang|[IVX]+\b)|Kap(?:ittel|\.)\s|Del\s+[\dIVX]|\d+\.?\s+(?:I\s+)?[A-ZÆØÅ].*lov|Lov\s+(?:av\s+)?\d|Endring(?:er|ar|ene|ane)?\s+(?:i|av)\b"
                           r"|(?:\d+(?:\.\d+)*\s+)?Merknad(?:er|ar)?\s+til\b|Ikraft|Overgangs)")
_THE_END = re.compile(r"^(?:t\s?i\s?l\s?r\s?å\s?r|t\s?i\s?l\s?r\s?å\s?d\s?e\s?r|tilrår)\s*:?$", re.IGNORECASE)
_SIGNED = re.compile(r"^(?:[\w,-]+ ){0,9}\w*departementet$|^Statsministerens kontor$", re.IGNORECASE)
_PROPOSAL = re.compile(r"^(?:Forslag|Framlegg)(?:\s+til\s+(?:lov|vedtak|endring).*)?$", re.IGNORECASE)
_SECTION_TITLE = re.compile(r"^§\s*(\d+(?:[-–]\d+)*(?:\s?[a-z](?![\w.)]))?)\.?\s+(\(?[A-ZÆØÅ].*|\([a-zæøå].*)$")
_CHANGES = re.compile(r"\bskal\s+(?:lyde|lyda|oppheves)|\b(?:ledd|punktum|bokstav)\b|\boppheves\b|\bblir\b", re.IGNORECASE)  # "§ 4 første ledd skal lyde:" changes a section and has no title
# The chapter where the ministry explains the proposal section by section. A section quoted in another chapter, of the law as it
# was or of what a body heard answered, is no remark to it.
_REMARKS = re.compile(r"\b(?:merknad|kommentar|særmerknad)", re.IGNORECASE)
_BILL = re.compile(r"\blov(?:utkast|forslag|framlegg|endring)|\bendring", re.IGNORECASE)
_NOT_REMARKS = re.compile(r"\b(?:høring|høyring)|\b(?:gjeldende|gjeldande)\s+(?:rett|lov)", re.IGNORECASE)
_LETTERED_HYPHEN = re.compile(r"(?:\b[A-ZÆØÅ0-9]{1,}|\b\w)-$")
_JOINS = re.compile(r"^(?:og|eller|samt|til|/)\b")


@dataclass
class _Block:
    heading: bool
    rank: tuple[float, int]
    text: str
    page: int
    paragraphs: list[str] = field(default_factory=list)


def _family(font: str) -> str:
    """"DepCenturyOldStyle-Regular" and "UniCenturyOldStyle,Italic" are one typeface, in two issues of it."""
    return re.sub(r"^(?:Dep|Uni|Sam)(?=[A-Z])", "", re.split(r"[-,]", font)[0]) or font


def add(text: str, more: str) -> str:
    """One line after another, with a word that was cut at the end of the line made whole."""
    if text.endswith("\u00ad"):
        return text[:-1] + more
    if text.endswith("-") and more[:1].islower() and not _JOINS.match(more) and not _LETTERED_HYPHEN.search(text):
        return text[:-1] + more
    return text + ("" if text.endswith("-") and not _JOINS.match(more) else " ") + more


def _body(lines: Sequence[Line]) -> tuple[str, float]:
    letters: Counter[tuple[str, float]] = Counter()
    for line in lines:
        letters[_family(line.font), round(line.size)] += len(line.text)
    return letters.most_common(1)[0][0]


def _without_heads(lines: Iterable[Line], size: float) -> list[Line]:
    """The lines without the running head, the page's number and the notes at the foot of the page."""
    kept: list[Line] = []
    pages: dict[int, list[Line]] = {}
    for line in lines:
        pages.setdefault(line.page, []).append(line)
    for page in pages.values():
        top = max(line.y for line in page)
        head = next((line.y for line in page if line.y > top - 45 and _RUNNING_HEAD.search(line.text)), None)
        for line in page:
            small = SECTION_HEADING.match(line.text) and not line.text.startswith("§")  # a scanned bill has headings in small letters
            if head is not None and (line.y > head - 3 or (line.y > head - 50 and line.size < size - 0.4 and not small)):
                continue
            if line.size < size - (2.3 if small else 1.4):
                continue
            before = kept[-1] if kept else None
            if before and before.page == line.page and abs(before.y - line.y) < 1.5 and 0 < line.x - before.x and _family(before.font) == _family(line.font):
                kept[-1] = Line(before.page, before.x, before.y, before.size, before.font, before.text + " " + line.text)  # a note's number stood between
            else:
                kept.append(line)
    return kept


def _blocks(lines: Sequence[Line]) -> list[_Block]:
    family, size = _body(lines)
    lines = _without_heads(lines, size)
    lefts: dict[int, Counter[int]] = {}
    for line in lines:
        lefts.setdefault(line.page, Counter())[round(line.x)] += 1
    out: list[_Block] = []
    before: Line | None = None
    part: Line | None = None  # the last line of such a heading as _ANOTHER_PART knows
    for line in lines:
        other = _family(line.font) != family
        section = bool(SECTION_HEADING.match(line.text)) and line.font != "" and (other or "Italic" in line.font or "Bold" in line.font or "Oblique" in line.font)
        heading = section or (other and any(c.isalpha() for c in line.text) and (line.size > size - 0.5))
        rank = (round(line.size), int("Bold" in line.font or "-Bd" in line.font or "Semibold" in line.font))
        last = out[-1] if out else None
        near = before is not None and before.page == line.page and 0 <= before.y - line.y < 1.7 * line.size
        styled = not heading and any(style in line.font for style in ("Italic", "Bold", "Oblique"))
        if part is not None and last is not None and styled and near and part.font == line.font:
            last.text = add(last.text, line.text)
            before = part = line
            continue
        part = None
        if styled and not near and _ANOTHER_PART.match(line.text):
            sections = [b.rank[0] for b in out if b.heading and SECTION_HEADING.match(b.text)]
            out.append(_Block(True, (max(sections[-1] if sections else 0, round(line.size)) + 0.5, 0), line.text, line.page))  # over the sections, whatever size those are set in
            before = part = line
            continue
        if heading:
            goes_on = (last is not None and last.heading and not last.paragraphs and last.rank == rank and near and before is not None and before.font == line.font
                       and not _NUMBERED.match(line.text) and not re.match(r"(?:Til|Ad)\s", line.text) and not (section and last.text.endswith(".")))
            if goes_on and last is not None:
                last.text = add(last.text, line.text)
            else:
                out.append(_Block(True, rank, line.text, line.page))
        else:
            if last is None:
                last = _Block(False, (0, 0), "", line.page)
                out.append(last)
            left = min((x for x, n in lefts[line.page].items() if n > 2 and line.x - 40 < x <= line.x + 1), default=line.x)
            indented = line.x - left > 6
            if not last.paragraphs or (indented and not (near and before is not None and before.x - left > 6 and abs(before.x - line.x) < 3)) or (
                    before is not None and before.page == line.page and before.y - line.y > 1.7 * line.size):
                last.paragraphs.append(line.text)
            else:
                last.paragraphs[-1] = add(last.paragraphs[-1], line.text)
        before = line
    return out


def _end(lines: Sequence[Line]) -> int:
    return next((n for n, line in enumerate(lines) if _THE_END.match(line.text)), len(lines))


def proposed(lines: Sequence[Line]) -> list[list[str]]:
    """[number, title] of the sections in the proposed text, in order. A title that goes on over two lines is given as far as the first."""
    found = (_SECTION_TITLE.match(line.text) for line in lines[_end(lines):])
    return [[re.sub(r"\s+", "", m[1]).replace("–", "-"), m[2].strip(" .")] for m in found if m and not _CHANGES.search(m[2])]


def remarks(lines: Sequence[Line]) -> list[dict[str, Any]]:
    """Each heading that names a section, in order: ``heading``, ``under`` (the headings above it, the outermost first), ``page`` and ``text``."""
    ends = _end(lines)
    blocks = _blocks(lines[:ends]) if ends else []
    out: list[dict[str, Any]] = []
    above: list[_Block] = []
    for block in blocks:
        if not block.heading:
            continue
        if _PROPOSAL.match(block.text) and block.rank[0] >= 14:
            break
        while above and (above[-1].rank <= block.rank):
            above.pop()
        if SECTION_HEADING.match(block.text):
            out.append({"heading": re.sub(r"(?<=\w)§", " §", block.text), "under": [b.text for b in above], "page": block.page, "text": [p.replace("\u00ad", "") for p in block.paragraphs]})
        above.append(block)
    if out and out[-1]["text"]:  # the ministry signs right before "tilrår"
        last = out[-1]["text"]
        said, stop, name = last[-1].rpartition(". ")
        if _SIGNED.match(name):
            last[-1:] = [said + "."] if stop else []
    return out


def is_remark(found: dict[str, Any]) -> bool:
    """Whether a heading stands where the ministry explains its proposal."""
    above = " / ".join(found["under"])
    if _NOT_REMARKS.search(above):
        return False
    return bool(_REMARKS.search(above) or _REMARKS.match(found["heading"]) or (found["heading"].startswith("Til ") and _BILL.search(above)))
