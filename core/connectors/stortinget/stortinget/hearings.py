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
"""

from __future__ import annotations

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


def hearing_id(source_id: int) -> str:
    return f"storting:hearing:{source_id}"


def _address(value: str | None) -> str | None:
    if not value:
        return None
    return "https:" + value if value.startswith("//") else value


def programme_entries(programme: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The lines of an oral hearing's programme, in order.

    A line with a time slot and more than one part separated by ``;`` is an organisation followed by the people
    who appear for it; ``organisation_as_written`` is the first part. A line with one part is a heading, a
    round of questions, or an organisation written alone, and the reader does not decide which.
    """
    out = []
    for day in programme:
        for element in sorted(day.get("horingsprogram_element_liste") or [], key=lambda e: e.get("rekkefolge_nummer") or 0):
            text = (element.get("tekst") or "").strip()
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


def inputs(rows: list[dict[str, Any]], source_hearing: int) -> list[dict[str, Any]]:
    """Id, date, organisation and title of each input. The text of an input is not kept."""
    return [{
        "id": f"storting:hearing_input:{row['id']}", "source_id": row["id"], "hearing": hearing_id(source_hearing),
        "date": row.get("dato"), "organisation_as_written": row.get("organisasjon"), "title": row.get("tittel"),
    } for row in sorted(rows, key=lambda r: r["id"])]


def build_hearing(row: dict[str, Any], programme: list[dict[str, Any]], input_rows: list[dict[str, Any]], session: str,
                  provenance: dict[str, Any]) -> dict[str, Any]:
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
        "inputs": inputs(input_rows, row["id"]),
        "provenance": provenance,
    }


def case_links(hearings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per hearing and case: a hearing on several cases gives one row for each."""
    return [{"hearing": hearing["id"], "case": case["case_id"], "written": hearing["written"], "session": hearing["session"],
             "committee": hearing["committee"]["id"], "state_as_written": hearing["state_as_written"]}
            for hearing in hearings for case in hearing["cases"]]
