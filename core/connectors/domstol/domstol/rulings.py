"""What one page about a decision of Høyesterett says, without the people in it.

The page has the court's own title, one line with the kind of decision, the date and the number, the parties and their
counsel, the court's summary, and most often a line "Rettsområde" that ends in the sections the case was about, one with
the key paragraphs, and one with the judges.

**No person is read.** Kept are the title, the kind, the date, the number, the summary, "Rettsområde" and
"Nøkkelavsnitt". The lines with the parties, their counsel and the judges are dropped here and are in no record or count.
A paragraph of the summary that holds what looks like a person's full name is dropped too, and counted (``looks_like_a_person``).

**From 1 November 2021 only.** From that day the court removes the names of private persons from every decision before
it is published. Older civil cases can hold them, so older decisions are not read.
"""

from __future__ import annotations

import html
import re
from typing import Any

SITE = "https://www.domstol.no"
SITEMAP = f"{SITE}/sitemap.xml"
FIRST_DAY = "2021-11-01"
ISSUER = "Høyesterett"
ATTRIBUTION = "Kilde: Høyesterett, domstol.no"

_PAGE = re.compile(rf"^{re.escape(SITE)}/no/hoyesterett/avgjorelser/(?:avgjorelser-)?(20\d\d)/([^/?#]+)/[^/?#]+/$")
_ENTRY = re.compile(r"<url>\s*<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]*)</lastmod>)?")
_MONTHS = {m: n for n, m in enumerate("januar februar mars april mai juni juli august september oktober november desember".split(), start=1)}
_NUMBER = re.compile(r"\bHR-(\d{4})-(\d+)-([A-Z]+)\b")
_DATE = re.compile(rf"\b(\d{{1,2}})\.?\s+({'|'.join(_MONTHS)})\s+(\d{{4}})", re.IGNORECASE)
_KIND = re.compile(r"\b(dom|kjennelse|orskurd|beslutning|avgjerd)\b", re.IGNORECASE)
_BLOCK = re.compile(r"</?(?:p|h[1-6]|div|li|br|ul|ol|table|tr|td)\b[^>]*>", re.IGNORECASE)
_AREA = re.compile(r"^(?:rettsområde|rettsområder|nøkkelord)\s*:\s*", re.IGNORECASE)
_KEY = re.compile(r"^nøkkelavsnitt\s*:\s*", re.IGNORECASE)
_JUDGES = re.compile(r"^domm[ae]r[ae]?r?\s*:", re.IGNORECASE)
_READ_ON = re.compile(r"^les (?:avgjørelsen|avgjerda|avgjersla|dommen|kjennelsen|hele)", re.IGNORECASE)
_COUNSEL = re.compile(r"\((?:[^()]*\s)?(?:advokat|stats?advokat|førstestatsadvokat|regjeringsadvokat|riksadvokat|assisterende|partshjelp\w*|prosessfullmektig|konstituert|kst)\b|"
                      r"\((?:regjeringsadvokaten|kommuneadvokaten)|\w(?:advokat|fullmektig)\w*:?\s+[A-ZÆØÅ]", re.IGNORECASE)
_PARTIES = re.compile(r"^(?:(?:[IVX]+\.?\s*)?(?:[A-ZÆØÅ]\b[,\s]*)+(?:mot|og)\s|[IVX]+\.?$|sak(?:en)?\s+nr\b|påtalemyndigheten\s+mot\b|.{1,200}\smot\s+(?:[A-ZÆØÅ]\b|påtalemyndigh))", re.IGNORECASE)
# Two or three words with a capital in the middle of a sentence. Bodies, places and laws have them too, so words that say so are let through.
_NAMES = re.compile(r"(?<![.!?:–\"«] )(?<!^)\b([A-ZÆØÅ][a-zæøåéü]+(?:[ -][A-ZÆØÅ][a-zæøåéü]+){1,3})\b")
_JUDGE = re.compile(r"\b(?:[Hh]øyesteretts|[Hh]øgsteretts|[Ll]ag|[Tt]ingretts)?(?:[Dd]omm[ae]r(?:ne|en|ane)?|[Jj]ustitiarius)\s+[A-ZÆØÅ][a-zæøå]+")
_BODY = re.compile(r"(?:rett|retten|kommune|departement\w*|direktorat\w*|nemnd\w*|stat|staten|konvensjon\w*|domstol\w*|fylke\w*|bank|gruppen|norge|norway|norsk\w*|forbund\w*|selskap\w*|"
                   r"lov|loven|grunnloven|høyesterett\w*|høgsterett\w*|lagmannsrett\w*|tingrett\w*|lagting|energi|eiendom\w*|kraft|vind\w*|park\w*|utvikling|holding|invest|group|international|"
                   r"rederi\w*|forsikring\w*|bygg|entreprenør\w*|europa\w*|europeiske|union\w*|forente|nord\w*|sør\w*|øst\w*|vest\w*|oslo|bergen|trondheim|stavanger|new|san|den|det|de)", re.IGNORECASE)


class LayoutChanged(ValueError):
    """The page does not look as the pages did when this reader was written."""


def addresses(sitemap: str) -> list[tuple[str, str]]:
    """(address, the day the site says it last changed) for each decision's page of 2021 or later, the newest year first,
    and the decisions of a full bench before those of the appeals committee, which seldom name a section."""
    found = {}
    for address, changed in _ENTRY.findall(sitemap):
        page = _PAGE.match(html.unescape(address))
        if page and page[1] >= FIRST_DAY[:4]:
            found[page[0]] = (page[1], page[2], (changed or "")[:10])
    return [(a, found[a][2]) for a in sorted(found, key=lambda a: (-int(found[a][0]), "utvalg" in found[a][1], a))]


def is_page(address: str) -> bool:
    """Whether an address is the page of one decision, in the shapes the sitemap has."""
    return bool(_PAGE.match(address))


def _lines(page: str) -> list[str]:
    main = re.search(r"<main\b.*?</main>", page, re.DOTALL)
    if not main:
        raise LayoutChanged("no <main> on the page")
    body = re.sub(r"<(script|style)\b.*?</\1>", "", main[0], flags=re.DOTALL)
    parts = (" ".join(html.unescape(re.sub(r"<[^>]+>", "", part)).split()) for part in _BLOCK.split(body))
    return [part for part in parts if part]


def looks_like_a_person(text: str) -> bool:
    """Whether a paragraph holds two or more capitalised words in a row that nothing says is a body, a place or a law, or names a judge."""
    return bool(_JUDGE.search(text)) or any(not any(_BODY.fullmatch(w) for w in re.split(r"[ -]", found[1])) for found in _NAMES.finditer(text))


def read_page(address: str, page: str) -> dict[str, Any] | None:
    """The record of one decision; None when it is older than ``FIRST_DAY``. The lines about people are not in it."""
    lines = _lines(page)
    at = next((n for n, line in enumerate(lines) if _NUMBER.search(line) and _DATE.search(line)), None)
    if at is None or at == 0:
        raise LayoutChanged(f"{address}: no line with the decision's number and date under a title")
    head, title = lines[at], lines[at - 1]
    number, date, kind = _NUMBER.search(head), _DATE.search(head), _KIND.search(head)
    day = f"{date[3]}-{_MONTHS[date[2].lower()]:02d}-{int(date[1]):02d}"  # type: ignore[index]
    if day < FIRST_DAY:
        return None
    summary, area, key, dropped = [], None, None, 0
    for line in lines[at + 1:]:
        if _AREA.match(line):
            area = area or _AREA.sub("", line)
        elif _KEY.match(line):
            key = key or _KEY.sub("", line).rstrip(".")
        elif _JUDGES.match(line) or _READ_ON.match(line) or _COUNSEL.search(line) or _PARTIES.match(line):
            continue
        elif len(line) < 40 or not line.endswith((".", "»", "?", ")", ":")):
            continue  # a part number, a link, a party without counsel
        elif looks_like_a_person(line):
            dropped += 1
        else:
            summary.append(line)
    if looks_like_a_person(title):
        title, dropped = f"Avgjørelse {number[0]}", dropped + 1  # type: ignore[index]
    return {
        "id": f"domstol:{number[0]}", "document_url": address, "page_url": address, "document_title": title, "page_title": title,  # type: ignore[index]
        "number": number[0], "kind": kind[1].capitalize() if kind else None, "published": day, "last_changed": day, "publisher_status": None,  # type: ignore[index]
        "area": area, "key_paragraphs": key, "summary": summary, "paragraphs_dropped": dropped,
        "passages": [{"heading": where, "anchor": None, "text": text} for where, texts in (("title", [title]), ("area", [area] if area else []), ("summary", summary))
                     for text in texts if "§" in text],
    }
