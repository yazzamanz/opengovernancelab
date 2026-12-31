"""The groups of people and of organisations that laws and services are about, said where a law or service is shown in Utforsk.

``GROUPS`` is this project's short list. Broad groups are chosen so that a reader can take them in at once; a person or an
organisation is often in several. The state's own bodies are not among them, because almost every law gives them a task.

A tie says that a law or a service concerns a group, and in which way:

- ``regulated``: the law puts a duty or a limit on the group.
- ``receives``: the law or the service gives the group a right, a service or money.

A service is ``regulated`` for the group it checks or has report to the kommune, such as inspection of solariums.

A language model read which, before the build, as lines of kind ``group_tie`` in the files given with ``--model-drafts``. Each
rests on words in one section of the law, or in what our list of services says about who gets the service, and the build looks
those words up. **What the check cannot see**: whether the words mean what the model took them to mean, and what the law says
elsewhere. A law without a tie is not a law that concerns nobody: ``laws_read`` says how many have one.

How many there are in a group is a count the build already has from SSB, or the kommuner in it. A group with none has no count.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Mapping
from typing import Any

from .modeltext import REVIEW_STATUS, closed_up

KIND = "group_tie"
REGULATED, RECEIVES = ROLES = ("regulated", "receives")
FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "about", "group_id", "role", "section_id", "quote"}
PEOPLE, ORGANISATIONS = "people", "organisations"
LINE, KOMMUNER = "ministry_line", "kommuner"


def _group(key: str, of: str, name: str, short: str, *counts: str) -> dict[str, Any]:
    return {"id": key, "of": of, "name": name, "short": short, "counts": counts}


# No count larger than the group is used: those aged 67 or more are not those with a pension, and those aged 19 to 44 are not those called up.
# ``counts`` are ids in ``ministry.LINES``: the figures a ministry's own page shows, so one figure has one source in the portal.
GROUPS: tuple[dict[str, Any], ...] = (
    _group("everyone", PEOPLE, "Alle innbyggere", "Alle", "innbyggere"),
    _group("children", PEOPLE, "Barn, unge og foreldre", "Barn", "barnetrygd"),
    _group("pupils", PEOPLE, "Elever og studenter", "Elever", "grunnskole", "studenter"),
    _group("patients", PEOPLE, "Pasienter og folk som trenger omsorg", "Pasienter", "sykehus"),
    _group("benefits", PEOPLE, "Folk med pensjon, stønad eller erstatning", "Stønad", "ufoeretrygd", "aap"),
    _group("employees", PEOPLE, "Arbeidstakere", "Ansatte"),
    _group("consumers", PEOPLE, "Forbrukere, kunder og reisende", "Forbrukere"),
    _group("property", PEOPLE, "Eiere, leiere og naboer", "Eiere"),
    _group("taxpayers", PEOPLE, "Skattytere og andre som skylder staten penger", "Skattytere", "skattepliktige"),
    _group("immigrants", PEOPLE, "Innvandrere og flyktninger", "Innvandrere"),
    _group("justice", PEOPLE, "Siktede, dømte, ofre og vitner", "Straffesaker"),
    _group("conscripts", PEOPLE, "Vernepliktige og militære", "Vernepliktige"),
    _group("businesses", ORGANISATIONS, "Bedrifter og næringsdrivende", "Bedrifter", "bedrifter"),
    _group("kommuner", ORGANISATIONS, "Kommuner og fylkeskommuner", "Kommuner", KOMMUNER),
    _group("employers", ORGANISATIONS, "Arbeidsgivere", "Arbeidsgivere"),
    _group("finance", ORGANISATIONS, "Banker, forsikring og pensjonskasser", "Finans"),
    _group("health", ORGANISATIONS, "Sykehus, helsepersonell og veterinærer", "Helse"),
    _group("schools", ORGANISATIONS, "Skoler, barnehager og universiteter", "Skoler"),
    _group("transport", ORGANISATIONS, "Rederier, transportører og førere", "Transport"),
    _group("energy", ORGANISATIONS, "Energi- og petroleumsselskaper", "Energi"),
    _group("primary", ORGANISATIONS, "Jordbruk, skogbruk, reindrift, jakt og fiske", "Jord og fiske", "jordbruksbedrifter"),
    _group("associations", ORGANISATIONS, "Foreninger, stiftelser, partier og trossamfunn", "Foreninger"),
)
IDS = {g["id"] for g in GROUPS}


def mark(generated_by: Mapping[str, str], written_on: str) -> str:
    """The words that stand beside a tie wherever it is shown."""
    return f"Lest av KI ({generated_by['model']} {generated_by['version']}, {written_on}). Ikke validert."


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def check(tie: Mapping[str, Any], laws: Mapping[str, Any], sections: Mapping[str, Mapping[str, Any]], recipients: Mapping[str, str | None]) -> list[str]:
    """Why a tie may not be shown; nothing when it may. The words it rests on have to stand where it says."""
    if set(tie) != FIELDS or not isinstance(tie["quote"], str) or not tie["quote"].strip():
        return ["tie_not_read"]
    reasons = []
    if tie["group_id"] not in IDS:
        reasons.append("group_not_known")
    if tie["role"] not in ROLES:
        reasons.append("role_not_known")
    if tie["about"] in recipients:
        if tie["section_id"] is not None:
            reasons.append("a_service_has_no_section")
        if closed_up(tie["quote"]) not in closed_up(recipients[tie["about"]] or ""):
            reasons.append("words_not_there")
    elif tie["about"] in laws:
        section = sections.get(tie["section_id"])
        if section is None or section["document_id"] != tie["about"]:
            reasons.append("section_not_in_the_law")
        elif section["status"] == "repealed":
            reasons.append("section_repealed")
        elif closed_up(tie["quote"]) not in closed_up(section["text"]):
            reasons.append("words_not_there")
    else:
        reasons.append("not_in_build")
    return reasons


def marked(row: Mapping[str, Any]) -> bool:
    return bool(row["generated_by"].get("model") and row["generated_by"].get("version") and row["review_status"] == REVIEW_STATUS and row["mark"] == mark(row["generated_by"], row["written_on"]))


def tables(has: Any) -> tuple[str, ...]:
    return tuple(t for t in (KIND, "section", LINE, "kommune_population") if has(t)) if has(KIND) else ()


def _counts(db: sqlite3.Connection, has: Any) -> dict[str, dict[str, Any]]:
    found = {}
    if has(LINE):
        for r in db.execute('SELECT id, title, value, unit, year, url FROM "ministry_line"'):
            found[r["id"]] = {"what": r["title"], "value": round(r["value"]), "unit": r["unit"], "year": r["year"], "url": r["url"]}
    if has("kommune_population"):
        for r in db.execute("SELECT COUNT(DISTINCT region_code) AS n, MAX(year) AS year FROM \"kommune_population\" WHERE series = 'registered'"):
            if r["n"]:
                found[KOMMUNER] = {"what": "Kommuner", "value": r["n"], "unit": "kommuner", "year": r["year"], "url": "https://www.ssb.no/statbank/table/07459"}
    return found


def of(db: sqlite3.Connection, at: Mapping[str, int], has: Any) -> dict[str, Any] | None:
    """``list``, the groups with their counts, and ``ties``: group, node, role (0 regulated, 1 receives), section id, number and words. ``at`` is each node's place."""
    if not has(KIND):
        return None
    counts = _counts(db, has)
    place = {g["id"]: i for i, g in enumerate(GROUPS)}
    rows = [r for r in db.execute(f'SELECT t.*, s.number FROM "{KIND}" t LEFT JOIN "section" s ON s.id = t.section_id ORDER BY t.id') if r["about"] in at]
    if not rows:
        return None
    ties = sorted([place[r["group_id"]], at[r["about"]], ROLES.index(r["role"]), r["section_id"], r["number"], r["quote"]] for r in rows)
    return {"list": [{k: g[k] for k in ("id", "of", "name", "short")} | {"counts": [counts[c] for c in g["counts"] if c in counts]} for g in GROUPS], "ties": ties,
            "laws_read": len({r["about"] for r in rows if r["section_id"]}), "marks": sorted({r["mark"] for r in rows}), "review_status": REVIEW_STATUS,
            "generated_by": [json.loads(m) for m in sorted({r["generated_by"] for r in rows})]}
