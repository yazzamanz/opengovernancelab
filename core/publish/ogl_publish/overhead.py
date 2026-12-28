"""How much of what the public sector spends is administration (issue #1088, the owner's wish of 27 December 2026).

Three things are kept apart:

- **What is spent, by kind**: SSB's own figures (table 14668), so sorted that the kinds add up to SSB's total and none is counted twice.
- **What the pay goes to**: SSB's wages and hours (09174), shared over the occupations by SSB's count and average pay (11418). Which
  group an occupation is in is a language model's draft (``occupation_group``), unreviewed and marked.
- **Administration in six services**: SSB's own full-time equivalents. Which of SSB's roles are counted is this project's choice.

The sum of administration is the size of a field to look in. It is never called a saving, and never set against the budget of another year.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

RECORD = "public_work"   # the type of SSB's records in the file of the state's services
KIND = "occupation_group"
SPENDING, OCCUPATION, SERVICE = "public_spending", "occupation_group", "service_administration"
ALL, STATE, LOCAL = "all", "state", "local"
SECTORS = {"C_OFF": ALL, "6100": STATE, "6500": LOCAL}
WAGE_SECTORS = {"nr24_": STATE, "nr25_": LOCAL}

# The groups of occupations, in the order the page has them: the title and whether the group is administration.
GROUPS: dict[str, tuple[str, bool]] = {
    "folk": ("Arbeid med mennesker og ansvar på stedet", False), "fag": ("Fagarbeid bak tjenesten", False), "drift": ("Praktisk drift", False), "ukjent": ("Ukjent yrke", False),
    "sak": ("Saksbehandling og rådgivning", True), "ledelse": ("Ledelse", True), "stotte": ("Kontor, økonomi, personal og IT", True),
}
UNKNOWN = "ukjent"
# The kinds of spending, and SSB's codes that make each. A code with minus is taken away: the pay of people who build for their own employer is
# pay and not investment. The wear of what is built (B3) is a cost of running in SSB's table and is taken away again under D, so the two go together.
KINDS: dict[str, tuple[str, ...]] = {
    "wages": ("B1", "W1"), "cash": ("B6",), "sent_on": ("B8", "B9"), "subsidies": ("B7",), "bought": ("B2",), "bought_in_kind": ("B5",), "interest": ("B4",), "invested": ("B3", "D", "-W1"),
}
TOTAL, TO_LOCAL = "E", "B812"
# The services: the name, SSB's code for all of the staff, and the variable the roles are in.
SERVICES: dict[str, tuple[str, str, str]] = {
    "child_welfare": ("Barnevernstjenesten i kommunene", "KOSsumstillinger0000", "ContentsCode"), "hospitals": ("Sykehus og annen spesialisthelsetjeneste", "TOT", "Yrke"),
    "upper_secondary": ("Videregående skole", "KOSarsvivgo0000", "ContentsCode"), "dental": ("Offentlig tannhelse", "TOT", "KOKyrkesgrupper0000"),
    "kindergartens": ("Kommunale barnehager", "00", "StillSvalbard"), "care": ("Kommunal omsorg", "TOT", "KOKyrker0000"),
}
# What a reader must know to read the share of one service right.
NOTES = {"child_welfare": "Rommer saksbehandlingen, og mye av den er samtaler med barn og familier.", "upper_secondary": "Bare ledere. SSB skiller ikke ut kontoret her."}


def mark(generated_by: Mapping[str, str], written_on: str) -> str:
    return f"Sortert av KI ({generated_by['model']} {generated_by['version']}, {written_on}). Ikke validert."


def page_of(table: str) -> str:
    return f"https://www.ssb.no/statbank/table/{table}"


def _newest(records: Iterable[Mapping[str, Any]]) -> str | None:
    """The newest year every one of the records has a figure for."""
    years = [{y for y, v in r["years"].items() if v is not None} for r in records]
    return max(set.intersection(*years), default=None) if years else None


def year_of(records: list[Mapping[str, Any]]) -> str | None:
    """The newest year SSB has all three tables for. An occupation may be without a figure, but not all of them together."""
    return _newest([r for r in records if r["line"] == "wages" or r["line"] == "spending" and r["cell"]["Art"] == TOTAL or r["line"] == "occupations" and r["cell"]["Yrke"] == "0-9"])


def spending_rows(records: list[Mapping[str, Any]], year: str) -> list[dict[str, Any]]:
    """Million kroner for the whole public sector, the state and the kommuner with the fylker. What one part gives another is in the parts and not in the whole."""
    figures = {(SECTORS[r["cell"]["Sektor"]], r["cell"]["Art"]): r["years"].get(year) for r in records if r["line"] == "spending"}
    hours = {WAGE_SECTORS[r["cell"]["NACE"]]: r["years"][year] for r in records if r["line"] == "wages" and r["cell"]["ContentsCode"] == "Timeverk"}
    if hours:
        hours[ALL] = round(sum(hours.values()), 1)
    data = next((r["provenance"]["source_url"] for r in records if r["line"] == "spending"), "")
    rows = []
    for who in (ALL, STATE, LOCAL):
        for kind, codes in {"total": (TOTAL,), **KINDS, "to_local": (TO_LOCAL,)}.items():
            parts = [(-1 if code.startswith("-") else 1, figures.get((who, code.lstrip("-")))) for code in codes]
            if None in [v for _, v in parts]:
                continue
            rows.append({"id": f"{who}:{kind}", "who": who, "kind": kind, "year": year, "million_kroner": sum(sign * v for sign, v in parts), "million_hours": hours.get(who) if kind == "wages" else None,
                         "codes": list(codes), "table": "14668", "url": page_of("14668"), "data_url": data})
    return rows


def occupation_rows(records: list[Mapping[str, Any]], drafts: Mapping[str, Mapping[str, Any]], year: str) -> list[dict[str, Any]]:
    """Every occupation with its part of the wages and hours of each sector: SSB gives the sum of both, and how many and their average pay by occupation.
    Where SSB gives no pay for an occupation, the average of the sector stands for it."""
    cells: dict[str, dict[tuple[str, str], Any]] = defaultdict(dict)
    titles = {}
    for r in records:
        if r["line"] == "occupations":
            cells[r["cell"]["Yrke"]][SECTORS[r["cell"]["Sektor"]], r["cell"]["MaaleMetode"]] = r["years"].get(year)
            titles[r["cell"]["Yrke"]] = r["labels"]["Yrke"]
    wages = {(WAGE_SECTORS[r["cell"]["NACE"]], r["cell"]["ContentsCode"]): r["years"][year] for r in records if r["line"] == "wages"}
    everyone = cells.pop("0-9", {})
    rows = {code: {"id": code, "title": titles[code], "group_id": drafts[code]["group_id"] if code in drafts else UNKNOWN} for code, cell in sorted(cells.items()) if any(cell.get((who, "11")) for who in (STATE, LOCAL))}
    for who in (STATE, LOCAL):
        people = {code: cells[code].get((who, "11")) or 0 for code in rows}
        pay = {code: n * (cells[code].get((who, "02")) or everyone[who, "02"]) for code, n in people.items()}
        for code, row in rows.items():
            row[f"{who}_full_time"] = people[code]
            row[f"{who}_million_kroner"] = round(wages[who, "LKostnader"] * pay[code] / sum(pay.values()), 3)
            row[f"{who}_million_hours"] = round(wages[who, "Timeverk"] * people[code] / sum(people.values()), 5)
    return list(rows.values())


def service_rows(records: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for name, (title, whole, variable) in SERVICES.items():
        of = [r for r in records if r["line"] == name]
        year = _newest([r for r in of if r["cell"][variable] == whole])
        every = [r for r in of if r["cell"][variable] == whole]
        parts = [r for r in of if r["cell"][variable] != whole and year and r["years"].get(year)]
        if not every or not year or not parts:
            continue
        rows.append({"id": name, "title": title, "year": year, "full_time": every[0]["years"][year], "administration": round(sum(r["years"][year] for r in parts), 1),
                     "counted": [r["labels"][variable].removesuffix(" (årsverk)").removesuffix(" (antall)") for r in parts], "note": NOTES.get(name), "table": every[0]["table"], "url": page_of(every[0]["table"]),
                     "data_url": every[0]["provenance"]["source_url"], "link_class": "curated", "review_status": "unreviewed"})
    return rows


def groups_of(rows: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, dict[str, float]]]:
    """The occupations added up: sector to group to kroner, hours and full-time equivalents."""
    found: dict[str, dict[str, dict[str, float]]] = {who: {g: {"million_kroner": 0.0, "million_hours": 0.0, "full_time": 0.0} for g in GROUPS} for who in (STATE, LOCAL)}
    for row in rows:
        for who in (STATE, LOCAL):
            for name, value in found[who][row["group_id"]].items():
                found[who][row["group_id"]][name] = value + row[f"{who}_{name}"]
    return {who: {g: {name: round(v, 1) for name, v in cell.items()} for g, cell in groups.items()} for who, groups in found.items()}


def of(db: sqlite3.Connection) -> dict[str, Any]:
    spending = [dict(r) for r in db.execute(f'SELECT * FROM "{SPENDING}" ORDER BY id')]
    occupations = [dict(r) for r in db.execute(f'SELECT * FROM "{OCCUPATION}" ORDER BY id')]
    services = [{**dict(r), "counted": json.loads(r["counted"])} for r in db.execute(f'SELECT * FROM "{SERVICE}" ORDER BY administration / full_time DESC, id')]
    kinds: dict[str, dict[str, Any]] = {}
    for r in spending:
        kinds.setdefault(r["who"], {})[r["kind"]] = r["million_kroner"]
    first = occupations[0]
    return {
        "year": spending[0]["year"], "million_kroner": kinds, "million_hours": {r["who"]: r["million_hours"] for r in spending if r["kind"] == "wages"},
        "groups": [{"id": g, "title": title, "administration": admin} for g, (title, admin) in GROUPS.items()], "work": groups_of(occupations),
        "occupations": [{k: r[k] for k in ("id", "title", "group_id")} | {"full_time": r["state_full_time"] + r["local_full_time"], "million_kroner": round(r["state_million_kroner"] + r["local_million_kroner"], 1)} for r in occupations],
        "mark": first["mark"], "generated_by": json.loads(first["generated_by"]), "written_on": first["written_on"], "review_status": first["review_status"],
        "services": [{k: r[k] for k in ("id", "title", "year", "full_time", "administration", "counted", "note", "table", "url")} for r in services],
        "tables": [{"table": t, "url": page_of(t), "of": what} for t, what in (("14668", "hva pengene går til"), ("09174", "lønn og timer"), ("11418", "yrker og lønn"))],
    }
