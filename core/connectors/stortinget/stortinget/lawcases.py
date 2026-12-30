"""Law cases in full: the documents of a case, the dated events of its handling, and its votes.

``saker`` lists the cases of a session. ``sak?sakid=`` gives one case with what the list leaves out:

* ``publikasjon_referanse_liste``: the proposition, the committee's recommendation, the law decision and the
  minutes, each with the id Stortinget gives it (``inns-202526-372l``, ``vedtak-202526-072``). The proposition
  has no id at Stortinget; its address is the government's resolver, ``…/id/PRP202520260042000DDDEPIS``.
* ``saksgang``: steps with events, each event a code and a date.
* ``komite``: the committee that handles the case, its id and name. The case also names the committee's rapporteur
  (``saksordfoerer_liste``), a person; that is not read.

Stortinget does not document the event codes. They are kept as they are, with the name Stortinget gives the
step they belong to, and no meaning is added here.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from . import api

# The JSON answer gives the kind of a publication reference as a number. The names are the ones the XML answer
# gives for the same references (compared on 2026-12-19). A number not listed here fails the run.
PUBLICATION_TYPES: dict[int, str] = {1: "regjering", 2: "dok8", 4: "dokumentserie", 6: "innstilling", 8: "lovvedtak",
                                     9: "lovanmerkning",
                                     10: "referat"}
# "Lovvedtak 72 (2025-2026)", and a range such as "Lovvedtak 91-96 (2024-2025)", in a case's ``henvisning``.
_REFERENCE_RE = re.compile(
    r"(?P<kind>Lovvedtak|Lovanmerkning|Besl\.\s*O\.)\s*(?:nr\.?\s*)?(?P<first>\d+)(?:\s*[–−-]\s*(?P<last>\d+))?"
    r"\s*\((?P<start>\d{4})\s*[–−-]\s*(?P<end>\d{4})\)")
_REFERENCE_PREFIX = {"lovvedtak": "vedtak", "lovanmerkning": "anmerk", "besl": "beso"}
_PROPOSITION_RE = re.compile(r"/id/(PRP\d{12}\w*)$")
_NO_DATE = "01.01.0001"
LAW_DECISION_PREFIXES = ("vedtak-", "beso-")  # one chamber from October 2009; Besl. O. before


def publication_id(export_id: str) -> str:
    return f"storting:publication:{export_id}"


def proposition_id(address: str | None) -> str | None:
    """``regjeringen:document:PRP…`` from the resolver address Stortinget gives for a proposition, else None."""
    found = _PROPOSITION_RE.search(address or "")
    return f"regjeringen:document:{found.group(1)}" if found else None


def in_reference(text: str | None) -> dict[str, list[str]]:
    """Law decisions and law remarks named in ``henvisning``, as publication ids. A range gives one id per number.

    This is what the text says. Whether Stortinget has published such a document is not asked here.
    """
    found: dict[str, list[str]] = {"law_decisions": [], "law_remarks": [], "not_read": []}
    for match in _REFERENCE_RE.finditer(text or ""):
        start, end = int(match["start"]), int(match["end"])
        first, last = int(match["first"]), int(match["last"] or match["first"])
        if end != start + 1 or last < first or last - first > 200:
            found["not_read"].append(match.group(0))  # years that are not one session, or a range that cannot be one
            continue
        prefix = _REFERENCE_PREFIX[match["kind"].lower().split(".")[0]]
        slot = found["law_remarks"] if prefix == "anmerk" else found["law_decisions"]
        for number in range(first, last + 1):
            slot.append(publication_id(f"{prefix}-{start}{str(end)[2:]}-{number:03d}"))
    return {"law_decisions": sorted(set(found["law_decisions"])), "law_remarks": sorted(set(found["law_remarks"])),
            "not_read": found["not_read"]}


def _event_date(value: str | None) -> str | None:
    """``2026-06-04`` from ``04.06.2026 00:00:00``. Stortinget writes year 1 for an event without a date."""
    if not value or value.startswith(_NO_DATE):
        return None
    return datetime.strptime(value[:10], "%d.%m.%Y").date().isoformat()


def _address(value: str | None) -> str | None:
    if not value:
        return None
    return "https:" + value if value.startswith("//") else value


def build_case(case: dict[str, Any], votes: list[dict[str, Any]], session: str, provenance: dict[str, Any]) -> dict[str, Any]:
    publications = []
    for item in case.get("publikasjon_referanse_liste") or []:
        export_id = item.get("eksport_id")
        publications.append({
            "publication_id": publication_id(export_id) if export_id else None,
            "proposition_id": proposition_id(item.get("lenke_url")),
            "type_code": item.get("type"), "type_name": PUBLICATION_TYPES.get(item.get("type")),
            "subtype": item.get("undertype"), "text": item.get("lenke_tekst"),
            "url": _address(item.get("lenke_url")),
        })
    handling = case.get("saksgang") or {}
    events = []
    for step in handling.get("saksgang_steg_liste") or []:
        for event in step.get("saksgang_hendelse_liste") or []:
            events.append({
                "step_number": step.get("steg_nummer"), "step_code": step.get("id"), "step_name": step.get("navn"),
                "step_not_relevant": bool(step.get("uaktuell")), "code": event.get("id"),
                "date": _event_date(event.get("dato")), "order": event.get("sorterings_nummer"),
                "reference": event.get("publikasjonsReferanse"),
            })
    events.sort(key=lambda e: (e["order"] if e["order"] is not None else 0, e["date"] or ""))
    ids = [p["publication_id"] for p in publications if p["publication_id"]]
    named = in_reference(case.get("henvisning"))
    committee = case.get("komite") or {}
    return {
        "type": "storting_law_case", "id": f"storting:case:{case['id']}", "source_id": case["id"], "session": session,
        "case_type_code": case.get("type"), "case_type": api.CASE_TYPES.get(case.get("type")),
        "case_session": (case.get("sak_sesjon") or None), "case_number": case.get("sak_nummer"),
        "title": case.get("tittel"), "reference": case.get("henvisning"), "finished": case.get("ferdigbehandlet"),
        "short_decision": case.get("kortvedtak"),
        # None when Stortinget names no committee for the case
        "committee": {"id": committee.get("id"), "name": committee.get("navn")} if committee.get("navn") else None,
        "procedure": {"code": handling.get("id"), "name": handling.get("navn")},
        "publications": publications,
        "proposition_ids": sorted({p["proposition_id"] for p in publications if p["proposition_id"]}),
        "law_decision_ids": sorted({i for i in ids if i.split(":", 2)[2].startswith(LAW_DECISION_PREFIXES)}),
        "law_remark_ids": sorted({i for i in ids if i.split(":", 2)[2].startswith("anmerk-")}),
        "law_decision_ids_in_reference": named["law_decisions"], "law_remark_ids_in_reference": named["law_remarks"],
        "reference_parts_not_read": named["not_read"],
        "events": events,
        "votes": [{
            "id": f"storting:vote:{vote['votering_id']}", "time": api.parse_date(vote.get("votering_tid")),
            "topic": vote.get("votering_tema"), "adopted": vote.get("vedtatt"), "for": vote.get("antall_for"),
            "against": vote.get("antall_mot"), "absent": vote.get("antall_ikke_tilstede"),
            "alternative_to": (f"storting:vote:{vote['alternativ_votering_id']}"
                               if (vote.get("alternativ_votering_id") or -1) > 0 else None),
        } for vote in sorted(votes, key=lambda v: v["votering_id"])],
        "provenance": provenance,
    }


def build_publications(rows: list[dict[str, Any]], asked_for: str, session: str, provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """One record per publication in a list such as ``publikasjoner?publikasjontype=lovvedtak``."""
    return [{
        "type": "storting_publication", "id": publication_id(row["id"]), "source_id": row["id"], "session": session,
        "publication_type": asked_for, "type_code": row.get("type"), "title": row.get("tittel"),
        "available": api.parse_date(row.get("tilgjengelig_dato")), "formats": row.get("publikasjonformat_liste") or [],
        "provenance": provenance,
    } for row in sorted(rows, key=lambda r: r["id"])]
