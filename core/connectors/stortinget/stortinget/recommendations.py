"""The committees' recommendations on laws (Innst. … L, before 2009 Innst. O. nr. …): the paragraphs that name a section (issue #151).

A recommendation sums up what the ministry proposed in the proposition, chapter by chapter, and says what the committee
and its factions think of it. Stortinget's open data gives the whole document as XML. Two layouts are in use: the one
from about 2009 has ``Kapittel``/``Tittel``/``A``, the older ``kapittel``/``tit``/``a``.

**Kept are the paragraphs with a "§", word for word, each with the headings it stands under.** The text of the law that
is proposed or adopted, and the proposals to vote over, are left out: they are the law's words and not a reason for them.
No field holds a name. **A paragraph that seems to name a private person, or stands under a heading that does, is left out and
counted**, by the same rule as for the government's bills (``kudos.people``; AGENTS.md, rule 3): the stored copy is a public file.
Members of Stortinget may be named, as Stortinget's own text names them. A paragraph that names no one but those on its list of
representatives for the four years the session is in is kept and says so (``names_members_only``), and the build lets it through.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from typing import Any, NamedTuple

from kudos import people
from lxml import etree

LISTED = re.compile(r"^Innst\.?\s*(?:(?P<old>O)\.?\s*nr\.?\s*(?P<old_number>\d+)|(?P<number>\d+)\s*L)\s*\((?P<session>\d{4}\s*[-–]\s*\d{4})\)", re.IGNORECASE)
# From 2009-2010 to 2015-2016 the list leaves the letter out ("Innst. 302 (2012-2013)"); the list of cases has it.
_WITHOUT_LETTER = re.compile(r"^Innst\.?\s*(?P<number>\d+)\s*\((?P<session>\d{4}\s*[-–]\s*\d{4})\)")
_ON_A_LAW = re.compile(r"\bInnst\.?\s*(\d+)\s*L\s*\((\d{4})\s*[-–]\s*(\d{4})\)")
_LAW_TEXT = {"vedtak", "vedtakl", "vedtaktillov", "endring", "paragraf", "omloven", "lovkap", "lovdel", "forslag", "forslagtillov", "tilraading", "tilrading", "innhold", "lov", "lovtekst",
             "sluttseksjon", "vedlegg", "fotnote", "note", "table", "tabell"}
_HEADINGS = {"tittel", "tit"}
_PARAGRAPHS = {"a", "pkt"}
_LAW_HEADING = re.compile(r"^(?:komiteens?|komitéens?)\s+til(?:råding|raading)|^vedtak\b|^forslag(?:et)?\s+(?:fra|til\s+lov|\d)|^vedlegg\b", re.IGNORECASE)
_NEW_WORDING = re.compile(r"\bskal\s+(?:lyde|lyda|oppheves|opphevast)\b|^(?:ny(?:tt)?|nåværende|noverande)\s+(?:§|kapittel)", re.IGNORECASE)


class NotRead(ValueError):
    """The answer is not a recommendation in one of the two layouts."""


def on_laws(cases: Iterable[Mapping[str, Any]]) -> set[tuple[int, str]]:
    """The number and session of each recommendation on a law that Stortinget's list of cases refers to."""
    return {(int(number), f"{start}-{end}") for case in cases for number, start, end in _ON_A_LAW.findall(case.get("henvisning") or "")}


def without_letter(row: Mapping[str, Any]) -> bool:
    """The list does not say whether this recommendation is on a law."""
    return bool(_WITHOUT_LETTER.match(" ".join((row.get("tittel") or "").split())))


def listed(row: Mapping[str, Any], laws: Collection[tuple[int, str]] = ()) -> dict[str, Any] | None:
    """The number and session of a recommendation on a law in Stortinget's list of publications; None for any other. One the
    list gives without its letter is on a law when it is in ``laws``."""
    title = " ".join((row.get("tittel") or "").split())
    if found := LISTED.match(title):
        kind, number = ("innst_o", found["old_number"]) if found["old"] else ("innst", found["number"])
    elif found := _WITHOUT_LETTER.match(title):
        kind, number = "innst", found["number"]
    else:
        return None
    session = re.sub(r"\s*[-–]\s*", "-", found["session"])
    if found.re is _WITHOUT_LETTER and (int(number), session) not in laws:
        return None
    return {"publication_id": row["id"], "kind": kind, "number": int(number), "session": session}


def address(publication_id: str, kind: str, session: str) -> str:
    """The recommendation's page at stortinget.no, for a person to open. Both shapes were opened on 22 December 2026."""
    where = "Odelstinget" if kind == "innst_o" else "Stortinget"
    return f"https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Innstillinger/{where}/{session}/{publication_id.lower()}/"


def _words(element: Any) -> str:
    return " ".join("".join(element.itertext()).replace("\u00ad", "").split())


def _walk(element: Any, headings: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], str]]:
    own = headings
    for child in element:
        if not isinstance(child.tag, str):
            continue
        tag = child.tag.lower()
        if tag in _HEADINGS:
            own = (*headings, _words(child))
        elif tag in _LAW_TEXT or (own and _LAW_HEADING.match(own[-1])):
            continue
        elif tag in _PARAGRAPHS:
            yield own, _words(child)
        else:
            yield from _walk(child, own)


def passages(body: bytes) -> list[dict[str, Any]]:
    """The paragraphs that name a section, in order, each once. Inside a proposal ("skal lyde:") the law's own words are left out."""
    try:
        root = etree.fromstring(body, etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False))
    except etree.XMLSyntaxError as error:
        raise NotRead(str(error)) from error
    if root.tag.lower() != "innstilling":
        raise NotRead(f"the answer is a {root.tag}")
    out, seen, quoted = [], set(), False
    for headings, text in _walk(root, ()):
        if text.startswith("«") and "»" not in text:
            quoted = True  # a proposal in the text, from "«I" to the closing mark
        inside, quoted = quoted, quoted and "»" not in text
        if inside or "§" not in text or text.startswith("§") or _NEW_WORDING.search(text) or len(text) < 40 or text in seen:
            continue
        seen.add(text)
        out.append({"heading": " › ".join(h for h in headings[-2:] if h) or None, "anchor": None, "text": text})
    return out


class Members(NamedTuple):
    """The names on Stortinget's list of representatives for one period. They are only compared with, and never written anywhere."""

    elected: re.Pattern[str]
    with_deputies: re.Pattern[str]


# "medlemmene fra Arbeiderpartiet, …", "Medlemene i komiteen frå …": who sits in the committee, and there a deputy is a member.
_COMMITTEE = re.compile(r"\bmedlem\w* (?:\w+ ){0,3}?fr[aå]\b", re.IGNORECASE)


def period(session: str) -> str:
    """The four years Stortinget is elected for that a session is in: 2024-2025 is in 2021-2025."""
    year = int(session[:4])
    start = year - (year - 1) % 4
    return f"{start}-{start + 4}"


def members(rows: Iterable[Mapping[str, Any]]) -> Members:
    names = {" ".join(f"{r['fornavn']} {r['etternavn']}".split()): r["vara_representant"] for r in sorted(rows, key=lambda r: not r["vara_representant"])}
    elected = [name for name, deputy in names.items() if not deputy]
    if not elected:
        raise NotRead("the list of representatives has no elected member")
    return Members(*(re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, sorted(some, key=len, reverse=True)))})(?!\w)") for some in (elected, names)))


def cleaned(record: Mapping[str, Any], members_of: Callable[[str], Members]) -> dict[str, Any]:
    """A record, new or of an earlier run, without the paragraphs that by today's rule name a private person, and with
    ``names_members_only`` on those that name members of Stortinget. ``members_of`` gives the members of a period, and is asked only when a paragraph names someone."""
    kept, document = [], people.document_of(record)
    for passage in record["passages"]:
        passage = {k: v for k, v in passage.items() if k != "names_members_only"}
        if named := [text for text in (passage["text"], passage["heading"] or "") if people.names_a_person(text, document=document)]:
            sitting = members_of(period(record["session"]))
            if any(people.names_a_person(text, sitting.with_deputies if _COMMITTEE.search(text) else sitting.elected, document) for text in named):
                continue
            passage["names_members_only"] = True
        kept.append(passage)
    return {**record, "passages": kept, "passages_that_name_a_person": record.get("passages_that_name_a_person", 0) + len(record["passages"]) - len(kept)}
