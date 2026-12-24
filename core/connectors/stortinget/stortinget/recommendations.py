"""The committees' recommendations on laws (Innst. … L, before 2009 Innst. O. nr. …): the paragraphs that name a section (issue #151).

A recommendation sums up what the ministry proposed in the proposition, chapter by chapter, and says what the committee
and its factions think of it. Stortinget's open data gives the whole document as XML. Two layouts are in use: the one
from about 2009 has ``Kapittel``/``Tittel``/``A``, the older ``kapittel``/``tit``/``a``.

**Kept are the paragraphs with a "§", word for word, each with the headings it stands under.** The text of the law that
is proposed or adopted, and the proposals to vote over, are left out: they are the law's words and not a reason for them.
Members of Stortinget are named only where the paragraph itself names them; no field holds a name.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from typing import Any

from lxml import etree

LISTED = re.compile(r"^Innst\.?\s*(?:(?P<old>O)\.?\s*nr\.?\s*(?P<old_number>\d+)|(?P<number>\d+)\s*L)\s*\((?P<session>\d{4}\s*[-–]\s*\d{4})\)", re.IGNORECASE)
_LAW_TEXT = {"vedtak", "vedtakl", "vedtaktillov", "endring", "paragraf", "omloven", "lovkap", "lovdel", "forslag", "forslagtillov", "tilraading", "tilrading", "innhold", "lov", "lovtekst",
             "sluttseksjon", "vedlegg", "fotnote", "note", "table", "tabell"}
_HEADINGS = {"tittel", "tit"}
_PARAGRAPHS = {"a", "pkt"}
_LAW_HEADING = re.compile(r"^(?:komiteens?|komitéens?)\s+til(?:råding|raading)|^vedtak\b|^forslag(?:et)?\s+(?:fra|til\s+lov|\d)|^vedlegg\b", re.IGNORECASE)
_NEW_WORDING = re.compile(r"\bskal\s+(?:lyde|lyda|oppheves|opphevast)\b|^(?:ny(?:tt)?|nåværende|noverande)\s+(?:§|kapittel)", re.IGNORECASE)


class NotRead(ValueError):
    """The answer is not a recommendation in one of the two layouts."""


def listed(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """The number and session of a recommendation on a law in Stortinget's list of publications; None for any other."""
    found = LISTED.match(" ".join((row.get("tittel") or "").split()))
    if not found:
        return None
    return {"publication_id": row["id"], "kind": "innst_o" if found["old"] else "innst", "number": int(found["old_number"] or found["number"]),
            "session": re.sub(r"\s*[-–]\s*", "-", found["session"])}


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
