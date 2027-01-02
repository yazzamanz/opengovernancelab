"""User groups per kommune and their link to service areas (issue #41).

Three things, kept apart:

* **Groups** are age bands, defined in ``data/population_groups.csv``.
* **``GJELDER_GRUPPE`` links** say which group is the user base of which
  service area. They are curated by the builder, not stated by a source and
  not reviewed. Each carries the section of the law that sets up the service
  and, where the law or a regulation states an age, the section that states it.
* **Kommune profiles** count each group in SSB's registered and projected
  population. A count is the number of residents in the age band. It is not
  the number of people who use the service.
"""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from importlib import resources
from typing import Any, Iterable, Mapping, Sequence

from ..ids.builders import region_id
from ..ids.resolve_legal_ref import resolve_legal_ref
from ..links.asserted import PackSectionIndex, SectionIndex

LINK_TYPE = "GJELDER_GRUPPE"
LINK_CLASS = "curated"
METHOD = "curated_age_rule"
METHOD_NO_AGE_RULE = "curated_planning_group"  # the law sets no age; the group is a planning choice
BASES = ("age_in_law", "age_from_grade", "not_age_limited")
LEVELS = ("kommune", "fylkeskommune")
PROFILE_TYPE = "kommune_user_groups"
MILESTONES = ("2030", "2040", "2050")
MAIN_ALTERNATIVE = "MMMM"


@dataclass(frozen=True)
class Group:
    id: str
    age_from: int
    age_to: int | None  # None: no upper limit
    partition: bool  # the partition groups cover every age exactly once
    label_nb: str

    def covers(self, age: int) -> bool:
        return age >= self.age_from and (self.age_to is None or age <= self.age_to)


def _rows(name: str) -> list[dict[str, str]]:
    with resources.files(__package__).joinpath("data", name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_groups() -> list[Group]:
    groups = [
        Group(r["id"], int(r["age_from"]), int(r["age_to"]) if r["age_to"] else None, r["partition"] == "yes", r["label_nb"])
        for r in _rows("population_groups.csv")
    ]
    if len({g.id for g in groups}) != len(groups):
        raise ValueError("population_groups.csv has a group id twice")
    return groups


def load_service_areas() -> list[dict[str, str]]:
    return _rows("service_areas.csv")


def age_of(code: str) -> int:
    """SSB age code to years: ``007`` is 7, ``105+`` is 105 (and older)."""
    return int(code.rstrip("+"))


def link_id(service_area_id: str, group_id: str) -> str:
    digest = hashlib.sha256(f"{LINK_TYPE}\n{service_area_id}\n{group_id}".encode()).hexdigest()
    return f"link:{digest[:20]}"


def _legal(ref_text: str, index: SectionIndex | None, laws) -> dict[str, Any]:
    """A reference from the curated file, resolved to law-graph ids as far as the inputs allow. An index of the whole pack says which laws are in force (issue #1589)."""
    names = None
    if laws is None and isinstance(index, PackSectionIndex):
        laws, names = index.laws(), index.names()
    ref = resolve_legal_ref(ref_text, laws, names)
    out = {
        "ref": ref_text,
        "document": ref["law_graph_id"],
        "eli": ref["eli"],
        "section_number": ref["section_number"],
        "section": None,
        "status": "unresolved",
    }
    if ref["kind"] == "forskrift":
        out["status"] = "regulation_not_checked_against_pack"
    elif ref["kind"] == "lov":
        out["status"] = "current" if ref["in_current_laws"] else "not_in_current_pack"
        if index is not None and ref["in_current_laws"] and ref["section_number"]:
            found = (index.sections(ref["lov_id"]) or {}).get(ref["section_number"].lower(), [])
            if len(found) == 1:
                out["section"] = found[0]
            else:
                out["status"] = "section_not_found_in_law_graph"
        elif index is None and ref["section_number"]:
            out["status"] += ";section_not_looked_up"
    return out


def group_links(
    areas: Iterable[Mapping[str, str]] | None = None,
    groups: Sequence[Group] | None = None,
    index: SectionIndex | None = None,
    laws: Mapping[str, str | None] | None = None,
) -> list[dict[str, Any]]:
    """One ``GJELDER_GRUPPE`` record per row of the curated service-area file."""
    known = {g.id for g in (groups if groups is not None else load_groups())}
    records = []
    for area in areas if areas is not None else load_service_areas():
        if area["group_id"] not in known:
            raise ValueError(f"{area['id']}: unknown group {area['group_id']}")
        if area["basis"] not in BASES:
            raise ValueError(f"{area['id']}: unknown basis {area['basis']}")
        if area["level"] not in LEVELS:
            raise ValueError(f"{area['id']}: unknown level {area['level']}")
        if (area["basis"] == "not_age_limited") != (not area["age_rule_source"]):
            raise ValueError(f"{area['id']}: an age rule source is given exactly when the basis is an age rule")
        if area.get("no_cost_line_reason") and area["basis"] != "not_age_limited":
            raise ValueError(f"{area['id']}: only a planning group (not_age_limited) can state why no cost line uses it")
        records.append(
            {
                "id": link_id(area["id"], area["group_id"]),
                "type": LINK_TYPE,
                "link_class": LINK_CLASS,
                "method": METHOD_NO_AGE_RULE if area["basis"] == "not_age_limited" else METHOD,
                "confidence": None,
                "review_status": "unreviewed",
                "from": area["id"],
                "service_area_label": area["label_nb"],
                "level": area["level"],
                "to": area["group_id"],
                "basis": area["basis"],
                "legal_basis": _legal(area["legal_basis"], index, laws),
                "age_rule_source": _legal(area["age_rule_source"], index, laws) if area["age_rule_source"] else None,
                "evidence": area["evidence"],
                # Why the section is not one the area's service types are read from; empty when it is one (issue #225).
                "outside_service_types": area.get("outside_service_types") or None,
                # why no line of cost is set against this planning group, in the project's own words; None when one is
                "no_cost_line_reason": area.get("no_cost_line_reason") or None,
            }
        )
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("service_areas.csv links the same service area and group twice")
    return records


def count(values: Sequence[int | None], age_codes: Sequence[str], group: Group) -> int | None:
    """Residents in the group. None when a needed age has no value."""
    picked = [v for v, code in zip(values, age_codes) if group.covers(age_of(code))]
    return None if any(v is None for v in picked) else sum(picked)


def _change(now: int | None, then: int | None) -> float | None:
    if not now or then is None:
        return None
    return round(100 * (then - now) / now, 1)


STATBANK_PAGE = "https://www.ssb.no/statbank/table/{number}"  # the table as a person reads it


def source_details(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Per SSB table behind the records: a page a reader can open, when it was fetched and when SSB last changed it."""
    found: dict[str, dict[str, Any]] = {}
    for record in records:
        table = record.get("table") if record else None
        if not table or table in found:
            continue
        found[table] = {"table": table, "link": STATBANK_PAGE.format(number=table.rsplit(":", 1)[-1]),
                        "retrieved_at": (record.get("provenance") or {}).get("retrieved_at"),
                        "table_updated": record.get("table_updated")}
    return [found[table] for table in sorted(found)]


def kommune_profiles(
    population: Iterable[Mapping[str, Any]],
    links: Sequence[Mapping[str, Any]],
    groups: Sequence[Group] | None = None,
    milestones: Sequence[str] = MILESTONES,
) -> list[dict[str, Any]]:
    """One record per kommune from the connector's ``population_by_age`` records.

    ``change_pct`` compares the main alternative with the registered count.
    """
    groups = list(groups if groups is not None else load_groups())
    areas: dict[str, list[dict[str, Any]]] = {}
    for link in links:
        areas.setdefault(link["to"], []).append(
            {"service_area": link["from"], "label": link["service_area_label"], "level": link["level"],
             "basis": link["basis"], "link_id": link["id"],
             "legal_basis": link["legal_basis"]["section"] or link["legal_basis"]["document"]}
        )
    by_region: dict[str, dict[str, Any]] = {}
    for record in population:
        slot = by_region.setdefault(record["region_code"], {"registered": None, "projected": {}, "any": record})
        if record["series"] == "registered":
            slot["registered"] = record
        else:
            slot["projected"][record["alternative"]] = record

    profiles = []
    for code in sorted(by_region):
        slot = by_region[code]
        first, registered = slot["any"], slot["registered"]
        year = next(iter(registered["years"])) if registered else None
        out_groups = []
        for group in groups:
            now = count(registered["years"][year], registered["age_codes"], group) if registered else None
            projected = {
                alternative: {m: count(r["years"][m], r["age_codes"], group) for m in milestones if m in r["years"]}
                for alternative, r in sorted(slot["projected"].items())
            }
            main = projected.get(MAIN_ALTERNATIVE, {})
            out_groups.append(
                {
                    "group_id": group.id,
                    "label": group.label_nb,
                    "partition": group.partition,
                    "registered": now,
                    "projected": projected,
                    "change_pct": {m: _change(now, main.get(m)) for m in milestones if m in main},
                    # a fresh dict per kommune: later steps add kommune-specific figures to it
                    "service_areas": [dict(a) for a in sorted(areas.get(group.id, []), key=lambda a: a["service_area"])],
                }
            )
        total = sum(v for v in registered["years"][year] if v is not None) if registered else None
        profiles.append(
            {
                "type": PROFILE_TYPE,
                "id": f"profile:{code}",
                "region_id": region_id(first["region_klass"], code, first["region_valid_from"]),
                "region_code": code,
                "region_name": first["region_name"],
                "registered_year": year,
                "registered_total": total,
                "counts_are": "residents_in_age_band",
                "groups": out_groups,
                "sources": sorted({r["table"] for r in [registered, *slot["projected"].values()] if r}),
                "source_details": source_details([registered, *slot["projected"].values()]),
            }
        )
    return profiles


def base_year_difference(population: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Compare the registered year with the same year in the main projection, cell by cell."""
    registered, projected = {}, {}
    for record in population:
        if record["series"] == "registered":
            registered[record["region_code"]] = record
        elif record["alternative"] == MAIN_ALTERNATIVE:
            projected[record["region_code"]] = record
    cells = differing = absolute = 0
    kommuner = set()
    for code, record in registered.items():
        year = next(iter(record["years"]))
        other = projected.get(code, {}).get("years", {}).get(year)
        if other is None:
            continue
        for a, b in zip(record["years"][year], other):
            cells += 1
            if a != b:
                differing += 1
                absolute += abs((a or 0) - (b or 0))
                kommuner.add(code)
    return {"cells_compared": cells, "cells_differing": differing, "persons_absolute_difference": absolute,
            "kommuner_with_a_difference": len(kommuner)}


def summarise(profiles: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    partition_ok = sum(
        1 for p in profiles
        if p["registered_total"] == sum(g["registered"] or 0 for g in p["groups"] if g["partition"])
    )
    national: dict[str, dict[str, Any]] = {}
    for p in profiles:
        for g in p["groups"]:
            slot = national.setdefault(g["group_id"], {"registered": 0, "projected_main": {}})
            slot["registered"] += g["registered"] or 0
            for m, v in g["projected"].get(MAIN_ALTERNATIVE, {}).items():
                slot["projected_main"][m] = slot["projected_main"].get(m, 0) + (v or 0)
    return {
        "kommuner": len(profiles),
        "groups": len(profiles[0]["groups"]) if profiles else 0,
        "kommuner_where_partition_sums_to_total": partition_ok,
        "links": len(links),
        "service_areas": len({l["from"] for l in links}),
        "links_by_basis": {b: sum(1 for l in links if l["basis"] == b) for b in BASES},
        "legal_basis_resolved_to_section": sum(1 for l in links if l["legal_basis"]["section"]),
        "sum_of_kommuner": national,
    }
