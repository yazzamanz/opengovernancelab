"""Committee hearings: which cases they were on, the programme, and who sent written input.

``horinger?sesjonid=`` lists the hearings of a session. A hearing is either oral (a programme with time slots)
or written (``skriftlig``), and Stortinget lists the two as separate hearings even when they are on the same
case. Input comes from two endpoints that are not interchangeable: ``horingsinnspill`` for an oral hearing and
``skriftligInnspill`` for a written one.

What is kept is participation in the formal channel: which organisation was on the programme, and which
organisation sent input, with the organisation written exactly as Stortinget writes it. Two spellings are two
strings; nothing is merged and no organisation number is added.

**Persons.** A programme line names the people who appear for an organisation. The line is kept as source text
on the hearing (``text_as_written``). No field, id, index or count is made per person, and the text of an input
is not stored.

**Who sent an input.** Stortinget's field for the sender is free text that the sender fills in, and many
senders are private persons who write their own name. The sender is therefore stored only on a positive sign
that it is an organisation: the same string is an organisation on a hearing programme of the session, or it
holds a word that only an organisation's name has. Every other input is kept without its sender and without
its title: ``sender_kind`` says ``anonymous`` or ``private_person`` where the source itself says so, and
``not_shown`` otherwise. An organisation the reader does not recognise is therefore not shown either.
"""

from __future__ import annotations

import re
from typing import Any

from . import api

# The JSON answer gives these as numbers. The names are the ones the XML answer gives for the same hearings
# (compared for session 2025-2026 on 2026-12-19). A number not listed here fails the run.
HEARING_STATUSES = {1: "publisert", 2: "avlyst"}
HEARING_TYPES = {1: "komite", 2: "kontroll"}
INPUT_ENDPOINTS = {False: ("horingsinnspill", "horingsinnspill_liste"), True: ("skriftligInnspill", "skriftlige_innspill_liste")}


NO_DATE = "/Date(-62135596800000)/"  # year 1: how Stortinget writes a date that is not set


def _when(value: str | None) -> str | None:
    """A date from Stortinget, or None for one that is not set."""
    return None if not value or value == NO_DATE else api.parse_date(value)


# Words that an organisation's name has and a person's name does not. A sender string with none of them, that is
# not on a hearing programme either, is not shown. The list errs towards not showing.
_ORGANISATION_RE = re.compile(
    r"(?:forening|forbund|organisasjon|kommune|fylkesting|universitet|h[øo]gskole|h[øo]yskole|institutt|senter|sentret|"
    r"stiftelse|direktorat|tilsyn|departement|selskap|nettverk|allianse|samskipnad|helseforetak|sykehus|sjukehus|museum|"
    r"bibliotek|akademi|næringsråd|ungdomsråd|eldreråd|kontrollutvalg|menighet|kirke\b|kyrkje\b|partiet\b|"
    r"\bparti\b|\bråd\b|\brådet\b|\blag\b|\blaget\b|\bklubb|\bunion\b|\bfond\b|\bfondet\b|\butvalg|\bnemnd|"
    r"\b(?:as|asa|sa|ba|da|ans|iks|kf|hf|rhf|sf|ab|ltd|inc|gmbh)\b|\bnorges\b|\bnorsk\b|\bnorske\b|\bnorge\b|"
    r"\bnorwegian\b|\bnorway\b|\bgruppen?\b|\baksjonen?\b|\bkomit[eé]|\bskole\b|\bskolen\b|\bbarnehage)",
    re.IGNORECASE)
_PRIVATE_RE = re.compile(r"\bprivat(?:person)?\b", re.IGNORECASE)
_ANONYMOUS_RE = re.compile(r"^\s*anonym(?:t|e)?\s*$", re.IGNORECASE)
SENDER_KINDS = ("organisation", "anonymous", "private_person", "not_shown")


def normalised(text: str | None) -> str:
    return re.sub(r"\s+", "", (text or "").lower())


def sender_kind(text: str | None, on_programmes: set[str]) -> str:
    """Whether the sender of an input may be shown. ``organisation`` only on a positive sign; see the module text."""
    text = text or ""
    if _ANONYMOUS_RE.match(text):
        return "anonymous"
    if _PRIVATE_RE.search(text):
        return "private_person"  # the source says so, also when a name stands next to it
    if normalised(text) and normalised(text) in on_programmes:
        return "organisation"
    # A person can write a name and a workplace ("…, lærer ved … skole"). A string with a comma or "ved" is
    # therefore not shown on the strength of a word alone.
    if _ORGANISATION_RE.search(text) and "," not in text and not re.search(r"\bved\b", text, re.IGNORECASE):
        return "organisation"
    return "not_shown"


def hearing_id(source_id: int) -> str:
    return f"storting:hearing:{source_id}"


def _address(value: str | None) -> str | None:
    if not value:
        return None
    return "https:" + value if value.startswith("//") else value


def programme_entries(programme: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The lines of an oral hearing's programme, in order.

    A line with a time slot and more than one part separated by ``;`` is an organisation followed by the people
    who appear for it; ``organisation_as_written`` is the first part. That first part can also be an item on
    the agenda ("SENTRALBANKSJEFENS REDEGJØRELSE"), which the reader does not tell apart. A line with one part
    is a heading, a round of questions, or an organisation written alone, and the reader does not decide which.
    """
    out = []
    for day in programme:
        for element in sorted(day.get("horingsprogram_element_liste") or [], key=lambda e: e.get("rekkefolge_nummer") or 0):
            text = element.get("tekst") or ""  # kept exactly, trailing spaces too
            parts = [part.strip() for part in text.split(";")]
            slot = (element.get("tidsangivelse") or "").strip() or None
            with_speakers = slot is not None and len(parts) > 1 and bool(parts[0])
            out.append({
                "day": _when(day.get("dato")), "order": element.get("rekkefolge_nummer"), "time": slot,
                "kind": "organisation_with_named_speakers" if with_speakers else "line",
                "organisation_as_written": parts[0] if with_speakers else None,
                "text_as_written": text,
            })
    return out


def inputs(rows: list[dict[str, Any]], source_hearing: int, on_programmes: set[str]) -> list[dict[str, Any]]:
    """Id and date of each input, and its sender and title only when the sender is an organisation.

    The text of an input is never kept. ``on_programmes`` holds the organisations on the hearing programmes of
    the session, without case and spaces.
    """
    out = []
    for row in sorted(rows, key=lambda r: r["id"]):
        kind = sender_kind(row.get("organisasjon"), on_programmes)
        shown = kind == "organisation"
        out.append({
            "id": f"storting:hearing_input:{row['id']}", "source_id": row["id"], "hearing": hearing_id(source_hearing),
            "date": row.get("dato"), "sender_kind": kind,
            "organisation_as_written": row.get("organisasjon") if shown else None,
            "title": row.get("tittel") if shown else None,
        })
    return out


def build_hearing(row: dict[str, Any], programme: list[dict[str, Any]], input_rows: list[dict[str, Any]], session: str,
                  provenance: dict[str, Any], on_programmes: set[str]) -> dict[str, Any]:
    written = bool(row.get("skriftlig"))
    cases = [{
        "case_id": f"storting:case:{case['sak_id']}", "title": case.get("sak_tittel"), "reference": case.get("sak_henvisning"),
        "publication_url": _address(case.get("sak_publikasjon")),
    } for case in row.get("horing_sak_info_liste") or []]
    entries = programme_entries(programme)
    return {
        "type": "storting_hearing", "id": hearing_id(row["id"]), "source_id": row["id"], "session": session,
        "written": written, "committee": {"id": (row.get("komite") or {}).get("id"), "name": (row.get("komite") or {}).get("navn")},
        "status_code": row.get("status"), "status": HEARING_STATUSES.get(row.get("status")),
        "hearing_type_code": row.get("type"), "hearing_type": HEARING_TYPES.get(row.get("type")),
        "state_as_written": row.get("horing_status"),
        "start": _when(row.get("start_dato")), "input_deadline": _when(row.get("innspillsfrist")),
        "request_deadline": _when(row.get("anmodningsfrist_dato_tid")),
        "sittings": [{"place": s.get("sted"), "time": _when(s.get("tidspunkt"))} for s in row.get("horingstidspunkt_liste") or []],
        "cases": cases, "case_ids": [case["case_id"] for case in cases],
        "programme": entries,
        "organisations_on_the_programme": [e["organisation_as_written"] for e in entries if e["organisation_as_written"]],
        "inputs": inputs(input_rows, row["id"], on_programmes),
        "provenance": provenance,
    }


def case_links(hearings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per hearing and case: a hearing on several cases gives one row for each."""
    return [{"hearing": hearing["id"], "case": case["case_id"], "written": hearing["written"], "session": hearing["session"],
             "committee": hearing["committee"]["id"], "state_as_written": hearing["state_as_written"]}
            for hearing in hearings for case in hearing["cases"]]
