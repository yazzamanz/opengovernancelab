"""Which of Kudos' documents are bills with law text in them, and what is kept of one.

Kudos' list has one line per document: its id, title, language, files, owner and address at the publisher. A bill with law
text is "Prop. 57 L (2022–2023)" or "Prop. 1 LS (2022–2023)", and before October 2009 "Ot.prp. nr. 41 (2008–2009)". A bill can
stand there more than once, in English or as a document without an address at the publisher. One is chosen: in Norwegian,
with an address, with most files. The first file is the bill; the others are corrections and annexes.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from . import people, remarks
from .pdf import lines

SITE = "https://kudos.dfo.no"
LIST = f"{SITE}/api/v0/documents/download/csv"
ATTRIBUTION = "Kilde: regjeringens lovproposisjoner, lest i Kudos (DFØ)."
KIND = "Proposisjon til Stortinget"
FIRST_SESSION = "1999"  # acts announced from 2001 on, whose bills are from this session on
NORWEGIAN = ("nb", "nn", "no")
# Raised when the reader finds something else in the same file. Bills read by an older one are read again, after those never read.
READER = 1
# Why a record has no remark, the first that holds. "No section headings" says what the reader found, not what the bill has.
NO_REMARKS = ("file_not_read", "headings_name_a_person", "section_headings_elsewhere", "no_section_headings")

_TITLE = re.compile(r"^\s*(Ot\.\s?prp\.|Prop\.?)\s*(?:nr\.?\s*)?(\d+)\s*(LS|L)?(?![A-Z])[^(]*\((\d{4})\s*[-–—]\s*(\d{2,4})\)")
_FILE = re.compile(rf"^{re.escape(SITE)}/dokument/[0-9a-f-]{{36}}/filer/[0-9a-f-]{{36}}\.pdf$")


def key_of(title: str) -> tuple[str, int, str, str] | None:
    """(series, number, letters, session) of a bill with law text; None for any other document, a supplement ("Prop. 1 LS Tillegg 1") too."""
    found = _TITLE.match(title)
    if not found or (found[1].startswith("P") and not found[3]) or "tillegg" in found[0].lower():
        return None
    start = int(found[4])
    return "ot_prp" if found[1].startswith("O") else "prop", int(found[2]), found[3] or "", f"{start}-{start + 1}"


def is_file(address: str) -> bool:
    return bool(_FILE.match(address))


def listed(text: str) -> list[dict[str, Any]]:
    """The bills of the list, each once, the newest session first."""
    found: dict[tuple[str, int, str], tuple[tuple[Any, ...], dict[str, Any]]] = {}
    csv.field_size_limit(10_000_000)
    for row in csv.DictReader(io.StringIO(text), delimiter=";"):
        key = key_of(row["title"]) if row["type"] == KIND else None
        files = [address for address in row["file_urls"].split("|") if is_file(address)]
        if key is None or key[3] < FIRST_SESSION or row["language"] not in NORWEGIAN or not files:
            continue
        series, number, letters, session = key
        rank = (bool(row["external_public_url"]), len(files), row["uuid"])
        bill = {
            "id": f"kudos:{row['uuid']}", "series": series, "number": number, "letters": letters, "session": session, "document_title": " ".join(row["title"].split()),
            "ministry": (row["owners"] or row["publishers"]).split("|")[0] or None, "published": row["publish_date"] or None, "language": row["language"],
            "page_url": f"{SITE}/dokument/{row['uuid']}", "document_url": files[0], "files": len(files), "publisher_url": row["external_public_url"] or None,
        }
        if (series, number, session) not in found or rank > found[series, number, session][0]:
            found[series, number, session] = (rank, bill)
    return sorted((bill for _, bill in found.values()), key=lambda b: (b["session"], b["series"] == "prop", b["number"]), reverse=True)


def _kept(found: Mapping[str, Any], document: str) -> dict[str, Any]:
    text = [p for p in found["text"] if not people.names_a_person(p, document=document)]
    return {"heading": found["heading"], "under": found["under"], "page": found["page"], "text": "\n\n".join(text), "paragraphs_left_out": len(found["text"]) - len(text)}


def why_empty(record: Mapping[str, Any]) -> str | None:
    """Why a record has no remark, one of ``NO_REMARKS``; None when it has one. A record of an earlier run that does not say is told from what it holds."""
    if record.get("left_out"):
        return NO_REMARKS[0]
    if record["passages"]:
        return None
    if record.get("headings_that_name_a_person"):
        return NO_REMARKS[1]
    return NO_REMARKS[2] if record.get("headings_elsewhere") else NO_REMARKS[3]


def marked(record: Mapping[str, Any]) -> dict[str, Any]:
    """The record, with ``no_remarks`` when it has none."""
    why = why_empty(record)
    return {**{k: v for k, v in record.items() if k != "no_remarks"}, **({"no_remarks": why} if why else {})}


def read(bill: Mapping[str, Any], body: bytes) -> dict[str, Any]:
    """The bill with the ministry's remarks to each section. Raises ``pdf.NotRead`` when the file gives no text."""
    page = lines(body)
    found = remarks.remarks(page)
    document = people.document_of(bill)
    kept = [_kept(r, document) for r in found if remarks.is_remark(r)]
    passages = [k for k in kept if not people.names_a_person(k["heading"], document=document)]
    return marked({**bill, "read_by": READER, "pages": page[-1].page, "proposed": remarks.proposed(page), "passages": passages, "headings_that_name_a_person": len(kept) - len(passages),
                   "headings_elsewhere": len(found) - len(kept), "file_sha256": hashlib.sha256(body).hexdigest()})


def cleaned(record: Mapping[str, Any]) -> dict[str, Any]:
    """A record of an earlier run by today's rule for names, so that a stricter rule takes effect in the next run and not when the file is read again."""
    passages, document = [], people.document_of(record)
    for old in record["passages"]:
        kept = _kept({**old, "text": old["text"].split("\n\n") if old["text"] else []}, document)
        passages.append({**kept, "paragraphs_left_out": kept["paragraphs_left_out"] + old["paragraphs_left_out"]})
    named = [p for p in passages if people.names_a_person(p["heading"], document=document)]
    return marked({**record, "passages": [p for p in passages if p not in named]} | ({"headings_that_name_a_person": record["headings_that_name_a_person"] + len(named)} if named else {}))


def same(old: Mapping[str, Any], bill: Mapping[str, Any]) -> bool:
    """Whether a record read before is of the same file."""
    return old["document_url"] == bill["document_url"]


def without_remarks(records: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    """How many records have no remark, by why."""
    return dict(sorted(Counter(why for r in records if (why := why_empty(r))).items()))


def counted(records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(records)
    whole = [r for r in records if not r.get("left_out")]
    passages = [p for r in whole for p in r["passages"]]
    return {"read": len(whole), "with_remarks": sum(bool(r["passages"]) for r in whole), "remarks": len(passages), "remarks_without_text": sum(not p["text"] for p in passages),
            "paragraphs_left_out": sum(p["paragraphs_left_out"] for p in passages), "headings_that_name_a_person": sum(r["headings_that_name_a_person"] for r in whole),
            "without_remarks": without_remarks(records)}
