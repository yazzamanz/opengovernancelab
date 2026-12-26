"""Norsk Lovtidend avd. II: the local regulations, one record each, with its legal basis as Lovdata's header gives it.

Avd. II holds the regulations a kommune, a fylkeskommune or a regional state body makes under a law: renovasjon,
vann og avløp, feiing, parkering, politivedtekter, hjortevilt and the like. Lovdata's open packs
``lovtidend-avd2-2001-2025.tar.bz2`` and ``lovtidend-avd2-2026.tar.bz2`` hold one file per regulation, each with a
header of fields (``<dd class="...">``):

- ``legacyID`` ``FOR-2026-01-08-17`` and ``dokid`` ``LTII/forskrift/2026-01-08-17``;
- ``appliesTo`` ("Gjelder for"), the area: ``Lillesand kommune, Agder``;
- ``basedOn`` ("Hjemmel"), a list of links: ``lov/1981-03-13-6/§26``, ``forskrift/2004-06-01-931/§12-6``;
- ``miscInformation``, the line on who made it: ``Hjemmel: Fastsatt av Lillesand bystyre 11. februar 2026 med
  hjemmel i lov ...``.

Only what the header says is kept. **Who made it** is the words after "Fastsatt av" (or "Fastsett av", "Vedtatt av")
up to the date, as written; where several bodies share one date, all of them are kept. A regulation made "ved
kgl.res." has none. **The level** is ``kommune`` or
``fylkeskommune`` only when those words hold the name of one of their bodies (kommunestyre, bystyre, fylkesting and
the like, see ``LEVEL``); anything else, a directorate or a Statsforvalter, is left empty, and so is a line that
names a body of the state first. **The kommune** is the
name in "Gjelder for" when that names exactly one kommune and the level is ``kommune``. The pack gives no kommune
number, and none is made here.
"""

from __future__ import annotations

import html
import re
import tarfile
from collections.abc import Iterator
from typing import Any

from .records import HEADER_BYTES, SOURCE_URL, PackError, sha256_of

_FIELD = re.compile(r'<dd class="([A-Za-z0-9-]+)"[^>]*>(.*?)</dd>', re.DOTALL)
_ITEM = re.compile(r"<li>(.*?)</li>", re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_LEGACY = re.compile(r"^FOR-(\d{4}-\d{2}-\d{2})-(\d+)$")
_MONTHS = "januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember"
# "Hjemmel: Fastsatt av Lillesand bystyre 11. februar 2026 med hjemmel i ..."; the word "Hjemmel:" is missing in
# older files, and some write "Hjemmel :" or "Hjemmel Fastsatt".
_ISSUER = re.compile(
    rf"^(?:(?:Hjemmel|Heimel)\s*:?\s*)?(?:Fastsatt|Fastsett|Vedtatt|Vedteke|Vedtekne)\s+av\s+(?P<who>.+?),?\s+"
    rf"(?:den\s+)?\d{{1,2}}\.\s*(?:{_MONTHS})\s+\d{{4}}", re.IGNORECASE)
_WITH_BASIS = re.compile(r"\s+med\s+(?:hjemmel|heimel)\b.*$", re.IGNORECASE | re.DOTALL)  # "… fylkeskommune med heimel i forskrift 3. mai …"
_PREFIX = re.compile(r"^(?:Hjemmel|Heimel)\s*:?\s*", re.IGNORECASE)
# The words that name a body of a fylkeskommune or of a kommune. A fylkeskommune is tried first: "Vestland
# fylkeskommune" holds the word kommune too. "Fylkesmannen" and "Statsforvalteren" are the state's and match neither.
LEVEL = (
    ("fylkeskommune", re.compile(r"fylkes(?:ting|kommune|utval|råd)", re.IGNORECASE)),
    ("kommune", re.compile(r"kommunestyre|bystyre|(?:herad|herred)s?styre|kommune|\bherad\b|formannskap|byråd|bydelsutval",
                           re.IGNORECASE)),
)
# "Lillesand kommune, Agder" or "Kvam herad, Vestland": one kommune, and the county as the file writes it.
_ONE_KOMMUNE = re.compile(r"^(?P<name>[^,]+?) (?:kommune|herad), (?P<county>[^,]+?)\.?$")
# A link in the list of legal bases: lov/1981-03-13-6/§26, forskrift/2004-06-01-931, lov/1993-06-11-101/§9-1a.
_BASIS = re.compile(r"^(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?:/§(?P<section>[^/\s]+))?$")


def _text(markup: str | None) -> str | None:
    if markup is None:
        return None
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", markup))).strip() or None


def issuer(line: str | None) -> str | None:
    """The body the line says made the regulation, as written; None for "ved kgl.res." and anything else."""
    found = _ISSUER.match(line or "")
    return _WITH_BASIS.sub("", found.group("who")).strip(" ,") if found else None


# A body of the state. Where one is named before any body of a kommune or fylkeskommune, the regulation is not counted to them.
_STATE = re.compile(r"fylkesmann|statsforvalt|direktorat|departement|\bstatens\b|mattilsynet|kystverket", re.IGNORECASE)


def level(who: str | None) -> str | None:
    """``fylkeskommune`` or ``kommune`` when the words name one of their bodies; None otherwise.

    None too when a body of the state is named before the first such body: "Statsforvalteren i Innlandet i samråd med
    Viken fylkeskommune" was not made by the fylkeskommune alone, if at all.
    """
    found = {name: match.start() for name, pattern in LEVEL if (match := pattern.search(who or ""))}
    state = _STATE.search(who or "")
    if not found or (state and state.start() < min(found.values())):
        return None
    return next(iter(found))  # LEVEL's order: a fylkeskommune first


def basis(href: str) -> dict[str, Any]:
    """One link of the list of legal bases: the document it names, in the law graph's id, and the section number.

    ``document`` is ``law:{date}-{number}`` or ``forskrift:{date}-{number}``, with ``-0`` for one without a number,
    as the graph names them; ``section_number`` is the number after ``§`` as written (``26``, ``12-6``), which the
    build looks up among the sections of that document. A link of another shape (a chapter, an EU act, text) keeps
    ``read: false`` and names nothing.
    """
    found = _BASIS.match(href)
    if not found:
        return {"href": href, "read": False, "document": None, "section_number": None}
    lov_id = f"{found['date']}-{int(found['number']) if found['number'] else 0}"
    document = f"{'law' if found['kind'] == 'lov' else 'forskrift'}:{lov_id}"
    return {"href": href, "read": True, "document": document, "section_number": found["section"]}


def files_in(pack: Any) -> Iterator[tuple[str, str]]:
    """(file name, top of the file) for every regulation file in the pack."""
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile() and member.name.rsplit("/", 1)[-1].startswith("lf-") and member.name.endswith(".xml"):
                yield member.name, archive.extractfile(member).read(HEADER_BYTES).decode("utf-8", "replace")


def read(name: str, top: str) -> dict[str, Any]:
    """One record from the header of one file. Raises PackError when the file has no id of the form FOR-…-N."""
    header = top[: top.find("</header>")] if "</header>" in top else top
    fields: dict[str, str] = {}
    for field, value in _FIELD.findall(header):
        fields.setdefault(field, value)
    legacy = _LEGACY.match(_text(fields.get("legacyID")) or "")
    if legacy is None:
        raise PackError(f"{name} has no legacyID of the form FOR-YYYY-MM-DD-N")
    date, number = legacy.group(1), int(legacy.group(2))
    line = _text(fields.get("miscInformation"))
    who = issuer(line)
    applies_to = _text(fields.get("appliesTo"))
    one = _ONE_KOMMUNE.match(applies_to or "")
    kind = level(who)
    hrefs = [_text(item) for item in _ITEM.findall(fields.get("basedOn") or "")]
    changes = [_text(item) for item in _ITEM.findall(fields.get("changesToDocuments") or "")]
    return {
        "type": "local_regulation", "id": f"forskrift:{date}-{number}", "legacy_id": legacy.group(0),
        "dokid": _text(fields.get("dokid")), "date": date,
        "title": _text(fields.get("title")), "short_title": _text(fields.get("titleShort")),
        "published": _text(fields.get("dateOfPublication")), "date_in_force_raw": _text(fields.get("dateInForce")),
        "applies_to": applies_to, "issued_by": who, "issuer_level": kind,
        "kommune_name": one.group("name") if one and kind == "kommune" else None,
        "kommune_county": one.group("county") if one and kind == "kommune" else None,
        "legal_basis_text": (_PREFIX.sub("", line).strip() or None) if line else None,
        "legal_basis": [basis(href) for href in hrefs if href],
        "changes_documents": [c for c in changes if c],
    }


def build(pack: Any, retrieved_at: str, licence: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Records for one pack, and facts about the pack."""
    checksum = sha256_of(pack)
    rows = []
    for name, top in files_in(pack):
        record = read(name, top)
        record["provenance"] = {"source": "lovdata", "source_url": SOURCE_URL.format(name=pack.name), "pack": pack.name,
                                "pack_sha256": checksum, "file": name, "licence": licence["claimed"],
                                "attribution": licence["attribution"], "retrieved_at": retrieved_at}
        rows.append(record)
    facts = {"file": pack.name, "source_url": SOURCE_URL.format(name=pack.name), "sha256": checksum,
             "bytes": pack.stat().st_size, "regulation_files": len(rows)}
    return rows, facts
