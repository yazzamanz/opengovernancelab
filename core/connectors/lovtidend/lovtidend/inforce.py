"""The decrees in Norsk Lovtidend avd. I that set a law in force (issue #283).

A law often says only that it takes effect "fra den tid Kongen bestemmer". The date then comes in a regulation of its
own, announced in Lovtidend: "Delt ikraftsetting av lov 18. desember 2026 nr. 91 om endringer i åndsverkloven mv.".
This module finds those regulations by their titles and gives one record for each, with the laws it is about and the
dates in its own field "I kraft fra".

**Which regulations.** The title must name the setting in force ("ikraftsetting", "ikrafttredelse", "ikraftsetjing")
and after it a law. A title that names the law without its date and number is left out and listed in the manifest. What stands before the word gives the kind:

- ``decree``: nothing, "Delt", "Delvis", or only "Vedtak om", "Forskrift om", "Meddelelse om";
- ``change``: a decree on an earlier decree ("Vedtak om endring i delt ikraftsetting av …", "Utsatt ikrafttredelse av …").

Any other beginning is not such a decree ("Delegering av Kongens myndighet til å vedta ikraftsetting av …",
"Forskrift om endring i diverse forskrifter som følge av ikrafttredelsen av …") and is not read.

**Which law.** A law counts only when the title names it *and* the regulation's own field "Hjemmel" does. The two
disagree in a few files, always by a mistake in one of them; FOR-2026-06-19-1143 names a law of 2024 in its title, was
withdrawn for it and announced again. Those are left out and listed in the manifest. So is a file whose text says it is
withdrawn ("utgår").

**Which dates.** Only a part of the field that begins with a date is read as one. "fra den tid LOV-2025-06-20-40 trer i
kraft" holds a law's number, not a date. A date after "med virkning fra" is a date of effect. Words the reader makes
nothing of are kept in ``conditions`` ("for Longyearbyen og Ny-Ålesund", "Kongen bestemmer").

**What a decree does not tell here.** Which sections it sets in force stands in its text and is not read. ``in_part`` is
true when the title says "Delt" or "Delvis" or names a section or chapter, or when there are conditions. When it is
false the title does not say that a part is meant; it does not follow that the whole law is.
"""

from __future__ import annotations

import re
import tarfile
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

from . import records

MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
_WORD = re.compile(r"ikraf?t+\s?(?:set+(?:n?ing|jing|elsen?)|tred?elsen?|tred(?:ing|en))(?:stidspunkt(?:et)?)?", re.IGNORECASE)
_LAW_IN_TITLE = re.compile(r"\blov\s+(?:av\s+)?(\d{1,2})\.?\s+([a-z]+)\.?\s+(\d{4})\s+nr\.?\s*(\d+)", re.IGNORECASE)
_OPENS_DECREE = re.compile(r"^(?:(?:meddelelse(?: fra [^,]+?)?|vedtak|forskrift) om\b\s*)?(?:delt|delvis)?$", re.IGNORECASE)
_OPENS_CHANGE = re.compile(r"\b(?:endring(?:er)?|endret|utsatt|utsettelse|opphevelse|fremskynding|korrigert)\b", re.IGNORECASE)
_NOT_ABOUT_A_DECREE = re.compile(r"\b(?:delegering|følge av|forskrifter|overgangsreg\w+|overgangsbest\w+)\b", re.IGNORECASE)
_PART = re.compile(r"\b(?:delt|delvis)\b", re.IGNORECASE)
_PLACE = re.compile(r"§|\bkapit(?:tel|let)\b|\bendring", re.IGNORECASE)
_AMENDED = re.compile(r"\bendr\w*\.?\s+(?:i|av|til|for)\s+$", re.IGNORECASE)
_A_LAW = re.compile(r"\s*(?:av|til|for)\s+lov\b", re.IGNORECASE)
_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})(?![-\d])\s*(?:kl\.\s*\d{1,2}[.:]\d{2})?\s*(.*)$")
_EFFECT = re.compile(r"^med virkning\b", re.IGNORECASE)
_WITHDRAWN = re.compile(r"\butgår\b", re.IGNORECASE)
_BASIS = re.compile(r'<dd class="basedOn"[^>]*>(.*?)</dd>', re.DOTALL)


def kind_of(title: str) -> tuple[str, bool] | None:
    """(``decree`` or ``change``, whether the title says a part is meant), or None when the title is not such a decree."""
    word = _WORD.search(title)
    if word is None:
        return None
    law = _LAW_IN_TITLE.search(title, word.end())
    if law is None and not _A_LAW.match(title, word.end()):
        return None
    opening = title[:word.start()].strip()
    in_part = bool(_PART.search(opening) or _PLACE.search(title[word.end():law.start()] if law else ""))
    if _OPENS_DECREE.match(opening):
        return ("change" if "tidspunkt" in word.group(0).lower() else "decree"), in_part
    if _OPENS_CHANGE.search(opening) and not _NOT_ABOUT_A_DECREE.search(opening):
        return "change", in_part
    return None


def laws_in_title(title: str) -> list[str]:
    """The laws a title names by date and number after the word for setting in force, in order.

    A law that another one amends is not one of them: "lov 20. desember 2002 nr. 99 om endringer i lov 26. mars 1999
    nr. 14" is about the law of 2002.
    """
    word = _WORD.search(title)
    found: list[str] = []
    for law in _LAW_IN_TITLE.finditer(title, word.end()) if word else ():
        day, month, year, number = law.groups()
        if month.lower() in MONTHS and not (found and _AMENDED.search(title, 0, law.start())):
            found.append(records.law_id(f"{year}-{MONTHS.index(month.lower()) + 1:02d}-{int(day):02d}", number))
    return list(dict.fromkeys(found))


def dates_of(raw: str | None) -> tuple[list[str], list[str]]:
    """The dates of entry into force in the field, and the words beside them that are not read."""
    dates, conditions = [], []
    for part in (p.strip() for p in (raw or "").split(",")):
        found = _DATED.match(part)
        rest = part
        if found:
            try:
                dates.append(date.fromisoformat(found.group(1)).isoformat())
                rest = found.group(2)
            except ValueError:
                pass
        if rest and not _EFFECT.match(rest):
            conditions.append(rest)
    return sorted(set(dates)), conditions


def regulations_in(pack: Path) -> Iterator[tuple[str, str]]:
    """(file name, top of the file) for every regulation file in the pack."""
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile() and member.name.rsplit("/", 1)[-1].startswith("sf-") and member.name.endswith(".xml"):
                yield member.name, archive.extractfile(member).read(records.HEADER_BYTES).decode("utf-8", "replace")


def build(pack: Path, retrieved_at: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Records for one pack, the decrees left out with the reason, and facts about the pack."""
    checksum = records.sha256_of(pack)
    found: list[dict[str, Any]] = []
    left_out: list[dict[str, Any]] = []
    files = 0

    def field(name: str, top: str) -> str | None:
        match = records._FIELDS[name].search(top)
        return records._text(match.group(1)) if match else None

    for name, top in regulations_in(pack):
        files += 1
        title = field("title", top) or ""
        kind = kind_of(title)
        if kind is None:
            continue
        legacy = records._LEGACY_RE.match(field("legacyID", top) or "")
        if legacy is None:
            raise records.PackError(f"{name} has no legacyID of the form FOR-YYYY-MM-DD-N")
        basis = _BASIS.search(top)
        stated = {records.law_id(day, number) for day, number in records._LAW_REF_RE.findall(basis.group(1))} if basis else set()
        named = laws_in_title(title)
        laws = [law for law in named if law in stated]
        reason = None
        if _WITHDRAWN.search(records._text(top.split("</header>", 1)[-1]) or ""):
            reason = "withdrawn"
        elif not laws:
            reason = "title_and_legal_basis_name_no_common_law" if named else "title_names_no_law_by_date_and_number"
        if reason:
            left_out.append({"file": name, "title": title, "reason": reason, "laws_in_title": named, "laws_in_legal_basis": sorted(stated)})
            continue
        raw = field("dateInForce", top)
        dates, conditions = dates_of(raw)
        number = records.law_id(legacy.group(2), legacy.group(3)).split(":", 1)[1]
        found.append({
            "type": "in_force_decree", "id": f"in_force_decree:{number}", "decree": f"forskrift:{number}", "legacy_id": legacy.group(0),
            "title": title, "kind": kind[0], "in_part": kind[1] or bool(conditions), "laws": laws, "published": field("dateOfPublication", top),
            "date_in_force_raw": raw, "dates": dates, "conditions": conditions,
            "provenance": {"source": "lovdata", "source_url": records.SOURCE_URL.format(name=pack.name), "pack": pack.name, "pack_sha256": checksum,
                           "file": name, "licence": "NLOD 2.0", "attribution": "Kilde: Lovdata, Norsk Lovtidend", "retrieved_at": retrieved_at},
        })
    return found, left_out, {"file": pack.name, "source_url": records.SOURCE_URL.format(name=pack.name), "sha256": checksum,
                             "bytes": pack.stat().st_size, "regulation_files": files}
