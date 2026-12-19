"""One record per law in a Lovtidend pack, with the origin line read, and the links it states."""

from __future__ import annotations

import hashlib
import html
import re
import tarfile
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import origin

SOURCE_URL = "https://api.lovdata.no/v1/publicData/get/{name}"
HEADER_BYTES = 60000  # the header of a law is at the top of its file
_FIELD = r'<dd class="{name}"[^>]*>(.*?)</dd>'
_FIELDS = {name: re.compile(_FIELD.format(name=name), re.DOTALL) for name in (
    "legacyID", "dokid", "refid", "title", "titleShort", "ministry", "dateOfPublication", "dateInForce",
    "miscInformation", "changesToDocuments")}
# One law file in the packs (LOV-2022-10-21-85) has FOR- in its header. The date and number are the law's.
_LEGACY_RE = re.compile(r"^(LOV|FOR)-(\d{4}-\d{2}-\d{2})(?:-(\d+))?$")
_LAW_REF_RE = re.compile(r"(?<![\w/])lov/(\d{4}-\d{2}-\d{2})(?:-(\d+))?(?!\d)")  # the field is a list of lov/2005-06-17-90
_TAG_RE = re.compile(r"<[^>]+>")


LINK_TYPE = "HAR_LOVVEDTAK"  # the law has this law decision: what Lovdata's line states


def link_id(law: str, publication: str) -> str:
    """``link:`` plus 20 hex characters of sha256(link type, law, publication), as the contract's other links."""
    digest = hashlib.sha256(f"{LINK_TYPE}\n{law}\n{publication}".encode()).hexdigest()
    return f"link:{digest[:20]}"


class PackError(RuntimeError):
    pass


def law_id(date: str, number: str | None) -> str:
    """The id the law graph gives the law: ``law:2026-06-19-58``, with ``-0`` for a law without a number."""
    return f"law:{date}-{int(number) if number else 0}"


def _text(markup: str | None) -> str | None:
    if markup is None:
        return None
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub("", markup))).strip() or None


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def laws_in(pack: Path) -> Iterator[tuple[str, int, str]]:
    """(file name, time Lovdata last wrote it, top of the file) for every law file in the pack."""
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile() and member.name.rsplit("/", 1)[-1].startswith("nl-") and member.name.endswith(".xml"):
                yield member.name, member.mtime, archive.extractfile(member).read(HEADER_BYTES).decode("utf-8", "replace")


def build(pack: Path, retrieved_at: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Records for one pack, and facts about the pack."""
    checksum = sha256_of(pack)
    records, newest, files = [], 0, 0
    for name, written, top in laws_in(pack):
        files += 1
        newest = max(newest, written)
        found = {field: pattern.search(top) for field, pattern in _FIELDS.items()}
        legacy = _LEGACY_RE.match(_text(found["legacyID"].group(1)) or "") if found["legacyID"] else None
        if legacy is None:
            raise PackError(f"{name} has no legacyID of the form LOV-YYYY-MM-DD-N")
        kind, date, number = legacy.groups()
        line = _text(found["miscInformation"].group(1)) if found["miscInformation"] else None
        changes = found["changesToDocuments"].group(1) if found["changesToDocuments"] else ""
        law = law_id(date, number)
        records.append({
            "type": "law_origin", "id": f"law_origin:{law.split(':', 1)[1]}", "law": law,
            "legacy_id": legacy.group(0), "header_says_regulation": kind == "FOR", "dokid": _text(found["dokid"].group(1)) if found["dokid"] else None,
            "title": _text(found["title"].group(1)) if found["title"] else None,
            "short_title": _text(found["titleShort"].group(1)) if found["titleShort"] else None,
            "ministry": _text(found["ministry"].group(1)) if found["ministry"] else None,
            "published": _text(found["dateOfPublication"].group(1)) if found["dateOfPublication"] else None,
            "date_in_force_raw": _text(found["dateInForce"].group(1)) if found["dateInForce"] else None,
            "changes_laws": sorted({law_id(date, number) for date, number in _LAW_REF_RE.findall(changes)}),
            "origin_text": line,
            **(origin.read(line) if line else {"citations": [], "law_decisions": [], "not_read": [],
                                              "handling_text": None, "proposed_by": None}),
            "provenance": {"source": "lovdata", "source_url": SOURCE_URL.format(name=pack.name), "pack": pack.name,
                           "pack_sha256": checksum, "file": name, "field": "miscInformation",
                           "licence": "NLOD 2.0", "attribution": "Kilde: Lovdata, Norsk Lovtidend",
                           "retrieved_at": retrieved_at},
        })
    facts = {"file": pack.name, "source_url": SOURCE_URL.format(name=pack.name), "sha256": checksum,
             "bytes": pack.stat().st_size, "law_files": files,
             "newest_law_file": datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if newest else None}
    return records, facts


def links(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Law to law decision, one link per decision the origin line names. Lovdata states the link; nothing is inferred."""
    out = []
    for record in records:
        for decision in record["law_decisions"]:
            if decision["stortinget_publication_id"] is None:
                continue
            target = f"storting:publication:{decision['stortinget_publication_id']}"
            out.append({
                "type": LINK_TYPE, "id": link_id(record["law"], target),
                "link_class": "asserted", "method": "source_asserted", "asserted_by": "lovdata",
                "from": record["law"], "to": target, "decision_kind": decision["kind"], "number": decision["number"],
                "session": decision["session"], "session_inherited": decision["session_inherited"],
                "evidence": record["origin_text"], "confidence": None, "review_status": None,
                "provenance": record["provenance"],
            })
    return out
