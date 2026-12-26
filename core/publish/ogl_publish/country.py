"""The whole country on one page: the rules that fall on kommuner and the economy of all of them, added up from the build's own rows.

Riksrevisjonen (Dok. 3:15 (2025-2026), ch. 5.7 and 5.8) found that nobody holds an overview of what the state asks of kommuner, and
that no mechanism weighs the whole. This module does not weigh it. It adds up what the build already has, so that a member of
Stortinget can go from the country to one ministry, one law or one kommune and see the rows behind each sum.

Two rules hold for every figure:

- **A sum says what it is a sum of.** A section with a possible duty is counted once however many readers found it. A document with
  two ministries is counted under both, so the ministries do not add up to the total. Residents and costs are added over the
  kommuner that have a figure, and how many they are stands beside the sum.
- **Nothing is scored.** No threshold says that a kommune does well or badly. The one line drawn is zero for the net operating result,
  where the sign itself is the fact. The groups of size are this project's own division and are in the order of size.

Everything is a plain function of rows, so that the API (from the database) and the build (from its tables, for the figures an AI
summary may name) get the same answer.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from statistics import median
from typing import Any

CODE = "EAK"   # SSB's own code for all kommuner together
Rows = Callable[[str], list[Mapping[str, Any]] | None]
TABLES = ("document", "duty_candidate", "more_duty", "reporting_duty", "circular_requirement", "kor_duty", "section_change",
          "kommune_key_figure", "kommune_population", "service_area_cost", "service_area_cost_kommune", "service_area_forecast_kommune",
          "service_type", "service_type_basis", "kostra_function", "kommune_function_spending",
          "robek_register", "robek_kommune")
RULE_COUNTS = ("laws", "regulations", "duty_sections_law", "duty_sections_regulation", "reporting_sections", "circular_requirements", "circular_beyond_law")
NEEDS = {"duty_sections_law": "duty_candidate", "duty_sections_regulation": "duty_candidate",
         "reporting_sections": "reporting_duty", "circular_requirements": "circular_requirement", "circular_beyond_law": "circular_requirement"}
BEYOND_LAW = ("sharper", "circular")   # the law says less than the circular, or the two models did not find it in the laws they looked in
SIZES = ((0, "under 3 000"), (3_000, "3 000 til 9 999"), (10_000, "10 000 til 19 999"), (20_000, "20 000 til 49 999"), (50_000, "50 000 og flere"))
REQUIRES = ("duty", "right", "responsibility")   # the roles of a section that say the kommune has to have the service; not "may", "procedure" or "purpose"
PENSION = ("170", "171", "172", "173")   # KOSTRA functions that only settle pension costs between years; they are no service and are partly below zero
ALTERNATIVES = ("LLML", "MMMM", "HHMH")
WHOLE, WORKING, OLDEST = "group:age:all", "group:age:19-66", "group:age:80+"


def rows_of(db: sqlite3.Connection) -> Rows:
    """The rows of a served build. None for a table the build does not have, which is not the same as an empty one."""
    has = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def rows(name: str) -> list[Mapping[str, Any]] | None:
        if name not in has:
            return None
        cursor = db.execute(f'SELECT * FROM "{name}"')   # noqa: S608  (the names are TABLES)
        names = [c[0] for c in cursor.description]
        found = [dict(zip(names, r)) for r in cursor]
        for r in found:
            if isinstance(r.get("ministries"), str):
                r["ministries"] = json.loads(r["ministries"])
        return found
    return rows


def rules_of(rows: Rows) -> dict[str, Any]:
    """What each ministry's laws and regulations hold that falls on kommuner, and the same for the whole. A count the build cannot make is None."""
    documents = {d["id"]: d for d in rows("document") or []}
    held = {column for column, table in NEEDS.items() if rows(table) is not None}
    marks: dict[str, set[tuple[str, str]]] = defaultdict(set)   # column -> {(document, what is counted once)}
    for name in ("duty_candidate", "more_duty"):
        for r in rows(name) or []:
            kind = documents[r["document_id"]]["kind"]
            marks["duty_sections_law" if kind == "law" else "duty_sections_regulation"].add((r["document_id"], r["section_id"]))
    for r in rows("reporting_duty") or []:
        marks["reporting_sections"].add((r["document_id"], r["section_id"]))
    for r in rows("circular_requirement") or []:
        marks["circular_requirements"].add((r["section_document_id"], r["id"]))
        if r["stands_in"] in BEYOND_LAW:
            marks["circular_beyond_law"].add((r["section_document_id"], r["id"]))
    first = {(r["document_id"], r["section_id"]) for r in rows("duty_candidate") or []}
    by_document: dict[str, Counter[str]] = defaultdict(Counter)
    for column, found in marks.items():
        for document, _ in found:
            by_document[document][column] += 1

    def empty() -> dict[str, Any]:
        return {c: 0 if c in held or c not in NEEDS else None for c in RULE_COUNTS}

    total, ministries = empty(), {}
    for key, d in documents.items():
        found = Counter(by_document.get(key, {}))
        found["laws" if d["kind"] == "law" else "regulations"] = 1
        for row in (total, *(ministries.setdefault(m, empty()) for m in d["ministries"] or [])):
            for column, n in found.items():
                row[column] += n
    # Only a ministry with something that falls on kommuner has a row; the others are said as a number.
    shown = [{"ministry": m, **r} for m, r in ministries.items() if any(r[c] for c in NEEDS)]
    shown.sort(key=lambda r: (-((r["duty_sections_law"] or 0) + (r["duty_sections_regulation"] or 0)), r["ministry"]))
    with_duty = [k for k, c in by_document.items() if c["duty_sections_law"] or c["duty_sections_regulation"]]
    laws = sorted(({"document_id": k, "title": documents[k]["title"], "short_title": documents[k]["short_title"], "duty_sections": by_document[k]["duty_sections_law"]}
                   for k in with_duty if documents[k]["kind"] == "law"), key=lambda r: (-r["duty_sections"], r["document_id"]))
    kor = rows("kor_duty")
    return {"total": total, "ministries": shown, "ministries_without": len(ministries) - len(shown), "laws_with_duties": len(laws),
            "found_later": sum((r["document_id"], r["section_id"]) not in first for r in rows("more_duty") or []),   # the sections /v1/ministries does not count
            "regulations_with_duties": sum(documents[k]["kind"] != "law" for k in with_duty), "top_laws": laws[:10],
            "registered_reporting_duties": None if kor is None else len(kor), "circulars": circulars_of(rows), "changes": changes_of(rows, {s for _, s in marks["duty_sections_law"]})}


def circulars_of(rows: Rows) -> list[dict[str, Any]] | None:
    """Each circular or guide that was read: how many requirements it puts on the kommune, and how many of them the two models found the law does not say as sharply, or at all."""
    found = rows("circular_requirement")
    if found is None:
        return None
    out: dict[str, dict[str, Any]] = {}
    laws: dict[str, Counter[str]] = {}
    for r in found:
        row = out.setdefault(r["circular_id"], {**{f: r[f] for f in ("circular_id", "circular_title", "circular_number", "issuer", "edition", "edition_is", "publisher_url")},
                                                "document_id": None, "requirements": 0, "law": 0, "sharper": 0, "circular": 0, "elsewhere": 0, "models_differ": 0, "law_changed": 0})
        row["requirements"] += 1
        row[r["stands_in"]] += 1
        row["law_changed"] += r["law_today"] == "changed"
        laws.setdefault(r["circular_id"], Counter())[r["section_document_id"]] += 1
    names = {d["id"]: d["short_title"] or d["title"] for d in rows("document")}
    for of, row in out.items():
        row["document_id"] = laws[of].most_common(1)[0][0]
        # a circular can be about several laws, and its requirements stand on the page of each
        row["laws"] = [{"document_id": law, "title": names[law], "requirements": n} for law, n in sorted(laws[of].items(), key=lambda p: (-p[1], p[0]))]
    return [out[k] for k in sorted(out)]


def changes_of(rows: Rows, sections: set[str]) -> list[dict[str, Any]] | None:
    """Per year: how many of today's sections of law with a possible duty an act of that year changed, by Lovdata's notes, and how many acts it took.

    Read from the notes under the sections that stand today. A section that was repealed is gone with its note, so the years before are
    counted too low, and the more so the older they are.
    """
    changes = rows("section_change")
    if changes is None:
        return None
    acts, touched = defaultdict(set), defaultdict(set)
    for r in changes:
        if r["section_id"] in sections and r["role"] == "amending_act" and r["act_date"]:
            acts[r["act_date"][:4]].add(r["act_id"])
            touched[r["act_date"][:4]].add(r["section_id"])
    return [{"year": y, "sections": len(touched[y]), "acts": len(acts[y])} for y in sorted(touched)]


def size_of(residents: int) -> int:
    return max(i for i, (least, _) in enumerate(SIZES) if residents >= least)


def economy_of(rows: Rows) -> dict[str, Any] | None:
    """Every kommune's key figures and residents, the country beside them, and the sums over the kommuner. None in a build without SSB's figures."""
    figures, population = rows("kommune_key_figure"), rows("kommune_population")
    if not figures or not population:
        return None
    people: dict[str, dict[tuple[str, str, str], int]] = defaultdict(dict)
    names: dict[str, str] = {}
    for r in population:
        people[r["region_code"]][(r["group_id"], r["series"], r["year"])] = r["residents"]
        names[r["region_code"]] = r["region_name"]
    now = max(r["year"] for r in population if r["series"] == "registered")
    years = sorted({r["year"] for r in population if r["series"] == "MMMM"})
    by_figure: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    country: dict[tuple[str, str], float | None] = {}
    for r in figures:
        country[(r["figure"], r["year"])] = r["country"]
        if r["value"] is not None:
            by_figure[(r["figure"], r["year"])][r["region_code"]] = r["value"]
    latest = max(y for f, y in by_figure if f == "net_operating_result")
    key_figures = []
    for (figure, year), values in sorted(by_figure.items()):
        key_figures.append({"figure": figure, "year": year, "country": country[(figure, year)], "kommuner": len(values), "median": round(median(values.values()), 1),
                            "below_zero": sum(v < 0 for v in values.values())})
    kommuner = []
    for code, found in sorted(people.items()):
        whole = found.get((WHOLE, "registered", now))
        if whole is None:
            continue
        kommuner.append({"region_code": code, "region_name": names[code], "size": size_of(whole), "residents": whole,
                         **{f: by_figure.get((f, latest), {}).get(code) for f in ("net_operating_result", "free_reserve", "net_loan_debt", "uncovered_overspending", "net_interest")},
                         "whole_2040": found.get((WHOLE, "MMMM", "2040")), "working_now": found.get((WORKING, "registered", now)), "working_2040": found.get((WORKING, "MMMM", "2040")),
                         "oldest_now": found.get((OLDEST, "registered", now)), "oldest_2040": found.get((OLDEST, "MMMM", "2040"))})
    sizes = []
    for i, (_, words) in enumerate(SIZES):
        mine = [k for k in kommuner if k["size"] == i]
        with_result = [k for k in mine if k["net_operating_result"] is not None]
        both = lambda k, g: k[f"{g}_now"] is not None and k[f"{g}_2040"] is not None  # noqa: E731
        sizes.append({"size": i, "label": words, "kommuner": len(mine), "residents": sum(k["residents"] for k in mine), "with_result": len(with_result),
                      "below_zero": sum(k["net_operating_result"] < 0 for k in with_result),
                      "fewer_working": sum(k["working_2040"] < k["working_now"] for k in mine if both(k, "working")),
                      **{f"{f}_median": (round(median(v), 1) if (v := [k[f] for k in mine if k[f] is not None]) else None) for f in ("net_operating_result", "free_reserve", "net_loan_debt")}})
    sums: dict[tuple[str, str, str], int] = Counter()
    have: dict[tuple[str, str, str], int] = Counter()
    for found in people.values():
        for key, n in found.items():
            sums[key] += n
            have[key] += 1
    residents = [{"group_id": g, "series": s, "year": y, "residents": n, "kommuner": have[(g, s, y)]} for (g, s, y), n in sorted(sums.items())]
    return {"year": latest, "now": now, "years": years, "key_figures": key_figures, "kommuner": kommuner, "sizes": sizes, "residents": residents, "lines": lines_of(rows)}


def _listed(value: str | list[str]) -> list[str]:
    """A list from the build, or from the served file, where it is written as JSON."""
    return json.loads(value) if isinstance(value, str) else list(value)


def lines_of(rows: Rows) -> list[dict[str, Any]]:
    """Each line of cost for the whole country, and what it comes to if every kommune spends as much per resident in the age group as today."""
    costs = {r["id"]: r for r in rows("service_area_cost") or []}
    change: dict[tuple[str, str, str], int] = Counter()
    carried: dict[str, set[str]] = defaultdict(set)
    for r in rows("service_area_forecast_kommune") or []:
        if r["net_change"] is not None:
            change[(r["cost_id"], r["alternative"], r["year"])] += r["net_change"]
            carried[r["cost_id"]].add(r["region_code"])
    net: dict[str, int] = Counter()
    for r in rows("service_area_cost_kommune") or []:
        if r["region_code"] in carried[r["cost_id"]]:
            net[r["cost_id"]] += r["net"]
    return [{"cost_id": c, "service_area_id": costs[c]["service_area_id"], "label": costs[c]["label"], "group_id": costs[c]["group_id"], "functions": _listed(costs[c]["functions"]), "residents_year": costs[c]["residents_year"], "year": costs[c]["year"], "net": net[c], "kommuner": len(carried[c]),
             "ahead": [{"alternative": a, "year": y, "net_change": n} for (line, a, y), n in sorted(change.items()) if line == c]}
            for c in sorted(costs) if carried[c]]


def _list(value: Any) -> list[Any]:
    return json.loads(value) if isinstance(value, str) else value or []


def _in_order(number: str) -> list[tuple[int, str]]:
    """§ 11-4 before § 11-13: the numbers in a section's number by their size, each with the letter after it."""
    return [(int(n), letter) for n, letter in re.findall(r"(\d+)\s*([a-zæøå]*)", number)]


def services_of(rows: Rows) -> dict[str, Any] | None:
    """What the kommuner spend on the services the law says they must have: section -> service -> KOSTRA function -> each kommune -> the country.

    - **A function is counted once**, however many services and sections lead to it, so the amounts add up.
    - **It is the whole function's cost**, never a section's, and not what the rules cause: the law requires the service
      and does not set what it is to cost.
    - **The ties are drafts.** A model wrote which sections a service rests on, with what role, and which functions pay for it.
    - **What is not tied is shown**, function by function. It can be required by law too; the project has not tied it.
    None in a build without the services, SSB's functions or the spending per kommune.
    """
    services, basis, functions, spending = (rows(t) for t in ("service_type", "service_type_basis", "kostra_function", "kommune_function_spending"))
    if not services or not basis or not functions or not spending:
        return None
    documents = {d["id"]: d for d in rows("document") or []}
    listed = {r["section_id"] for name in ("duty_candidate", "more_duty") for r in rows(name) or []}
    required = defaultdict(list)
    for r in basis:
        if r["section_id"] and r["document_id"] in documents and r["role"] in REQUIRES:
            required[r["service_type_id"]].append(r)
    amounts = {f: Counter() for f in ("net", "gross")}
    for r in spending:
        for f, sums in amounts.items():
            sums[r["function"]] += r[f] or 0
    tied: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for s in services:
        if s["level"] != "fylkeskommune" and s["id"] in required:
            for code in _list(s["kostra_functions"]):
                tied[code].append(s)
    out, by_ministry, sections = [], defaultdict(set), set()
    for f in functions:
        code = f["code"]
        if f["kind"] != "function" or code not in amounts["gross"] or code in PENSION:
            continue
        laws: dict[str, dict[str, Any]] = {}
        for s in tied[code]:
            for r in required[s["id"]]:
                d = documents[r["document_id"]]
                law = laws.setdefault(d["id"], {"document_id": d["id"], "title": d["title"], "short_title": d["short_title"], "sections": {}})
                law["sections"][r["section_id"]] = r["ref"].split("§")[-1].strip()
                sections.add(r["section_id"])
                for m in _list(d["ministries"]):
                    by_ministry[m].add(code)
        out.append({"code": code, "label": f["label"], "net": amounts["net"][code], "gross": amounts["gross"][code], "required": bool(laws),
                    "services": [{"id": s["id"], "label": s["label"]} for s in sorted(tied[code], key=lambda s: s["label"])],
                    "laws": [{**law, "sections": [{"section_id": i, "number": n} for i, n in sorted(law["sections"].items(), key=lambda p: (_in_order(p[1]), p[0]))]} for _, law in sorted(laws.items())]})
    out.sort(key=lambda r: (-r["gross"], r["code"]))
    held = {r["code"] for r in out if r["required"]}
    # Who tied them, each pair of model and day once: the page says it beside every sum that rests on the ties.
    ties = {(json.dumps(s["generated_by"] if isinstance(s["generated_by"], Mapping) else json.loads(s["generated_by"]), sort_keys=True, ensure_ascii=False), s["drafted"]) for code in held for s in tied[code]}

    def add(kept: Callable[[str], bool]) -> dict[str, int]:
        return {f: sum(n for code, n in sums.items() if kept(code)) for f, sums in amounts.items()}

    kommuner: dict[str, Counter[str]] = defaultdict(Counter)
    for r in spending:
        if r["function"] not in PENSION:
            for f in amounts:
                kommuner[r["region_code"]][f"all_{f}"] += r[f] or 0
                kommuner[r["region_code"]][f] += (r[f] or 0) if r["function"] in held else 0
    ministries = [{"ministry": m, "functions": len(codes), **{f: sum(amounts[f][c] for c in codes) for f in amounts}} for m, codes in by_ministry.items()]
    return {"year": max(r["year"] for r in spending), "kommuner_with_figures": len(kommuner), "required": add(lambda c: c in held), "all": add(lambda c: c not in PENSION), "pension": add(lambda c: c in PENSION),
            "ssb_all": {f: sum(r[f"{f}_operating_expenditure"] or 0 for r in functions if r["kind"] == "function" and r["code"] not in PENSION) for f in amounts},   # SSB's own sums for the country, to hold the kommuner's against
            "services": len({s["id"] for code in held for s in tied[code]}), "sections": len(sections), "sections_listed": len(sections & listed),
            "ties_by": [{"generated_by": json.loads(made), "drafted": day} for made, day in sorted(ties, key=lambda t: (t[1] or "", t[0]))], "review_status": "unreviewed",
            "functions": out, "ministries": sorted(ministries, key=lambda r: (-r["gross"], r["ministry"])),
            "kommuner": [{"region_code": code, **{f: k[f] for f in ("net", "gross", "all_net", "all_gross")}} for code, k in sorted(kommuner.items())]}


def robek_of(rows: Rows) -> dict[str, Any] | None:
    """The state's register of kommuner whose budget and loans it controls (ROBEK): the edition that was read, and the kommuner in it, by number."""
    register, kommuner = rows("robek_register"), rows("robek_kommune")
    if not register or kommuner is None:
        return None
    return {**{k: v for k, v in register[0].items() if k != "id"}, "kommuner": sorted(r["region_code"] for r in kommuner)}


def country_of(rows: Rows) -> dict[str, Any]:
    kept: dict[str, Any] = {}

    def once(name: str) -> Any:   # each table is read once, however many counts are made of it
        if name not in kept:
            kept[name] = rows(name)
        return kept[name]
    return {"rules": rules_of(once), "economy": economy_of(once), "services": services_of(once), "robek": robek_of(once)}
