"""Actual users next to the residents in a group, and an estimate of users ahead (issue #43).

A **measure** names the cells of an SSB KOSTRA table that count the users of
a service area in a group (``data/service_area_measures.csv``). ``add_users``
puts three things on each kommune profile, per measure:

* ``users``: SSB's count, or None with SSB's mark when SSB gives no figure;
* ``per_100_residents``: users divided by the residents in the group;
* ``estimate``: that rate times the projected residents. It is this
  project's arithmetic, not an SSB figure, and it assumes the rate stays as
  it is today.

Users of the three care service groups overlap (one person can have home
services and a day activity), so measures are never added together.
"""

from __future__ import annotations

from itertools import product
from statistics import median
from typing import Any, Iterable, Mapping, Sequence

from . import MAIN_ALTERNATIVE, _rows, load_groups, load_service_areas, source_details

ESTIMATE_METHOD = "constant_rate"
RATE_NOTE = ("Users are counted in the kommune where the service is (the barnehage, the school), residents in the "
             "kommune where they live, and the two are counted on different dates. Users per 100 residents can "
             "therefore be above 100, and the estimate carries that forward.")


def load_measures() -> list[dict[str, Any]]:
    """The curated measures, with ``cells``: the cell keys whose values are added."""
    pairs = {(a["id"], a["group_id"]) for a in load_service_areas()}
    measures = []
    for row in _rows("service_area_measures.csv"):
        if (row["service_area"], row["group_id"]) not in pairs:
            raise ValueError(f"{row['id']}: no GJELDER_GRUPPE link for {row['service_area']} and {row['group_id']}")
        parts = sorted(part.split("=", 1) for part in row["selection"].split(";"))
        options = [[(name, code) for code in codes.split("|")] for name, codes in parts]
        row["cells"] = [";".join(f"{name}={code}" for name, code in combo) for combo in product(*options)]
        measures.append(row)
    if len({m["id"] for m in measures}) != len(measures):
        raise ValueError("service_area_measures.csv has a measure id twice")
    return measures


def _cell(observation: Mapping[str, Any]) -> tuple[str, str, str]:
    key = ";".join(f"{name}={code}" for name, code in sorted(observation["dimensions"].items()))
    return observation["table"], observation["contents_code"], key


def measure_values(
    observations: Iterable[Mapping[str, Any]], measures: Sequence[Mapping[str, Any]]
) -> dict[tuple[str, str], dict[str, Any]]:
    """(kommune code, measure id) to year, users and SSB's marks. Users is None when any needed cell has no figure."""
    by_cell: dict[tuple[str, tuple[str, str, str]], Mapping[str, Any]] = {}
    for observation in observations:
        by_cell[(observation["region_code"], _cell(observation))] = observation
    regions = sorted({region for region, _ in by_cell})
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for measure in measures:
        table = f"ssb:table:{measure['table']}"
        for region in regions:
            found = [by_cell.get((region, (table, measure["contents_code"], cell))) for cell in measure["cells"]]
            if any(f is None for f in found):
                continue  # the connector did not fetch this cell for this kommune
            years = {year for f in found for year in f["years"]}
            if len(years) != 1:
                raise ValueError(f"{measure['id']}: expected one year, got {sorted(years)}")
            (year,) = years
            values = [f["years"][year] for f in found]
            marks = sorted({f["status"][year] for f in found if year in f.get("status", {})})
            out[(region, measure["id"])] = {
                "year": year,
                "users": None if any(v is None for v in values) else sum(values),
                "marks": marks,
            }
    return out


def add_users(
    profiles: Sequence[dict[str, Any]],
    observations: Iterable[Mapping[str, Any]],
    measures: Sequence[Mapping[str, Any]] | None = None,
) -> Sequence[dict[str, Any]]:
    """Add ``measures`` to every service area on every profile. The profiles are changed in place and returned."""
    measures = list(measures if measures is not None else load_measures())
    observations = list(observations)
    values = measure_values(observations, measures)
    tables = {detail["table"]: detail for detail in source_details(observations)}
    for profile in profiles:
        used: set[str] = set()
        for group in profile["groups"]:
            residents = group["registered"]
            main = group["projected"].get(MAIN_ALTERNATIVE, {})
            for area in group["service_areas"]:
                area["measures"] = []
                for measure in measures:
                    if (measure["service_area"], measure["group_id"]) != (area["service_area"], group["group_id"]):
                        continue
                    got = values.get((profile["region_code"], measure["id"]))
                    if got is None:
                        continue
                    users = got["users"]
                    rate = users / residents if users is not None and residents else None
                    used.add(f"ssb:table:{measure['table']}")
                    area["measures"].append({
                        "measure_id": measure["id"],
                        "label": measure["label_nb"],
                        "table": f"ssb:table:{measure['table']}",
                        "contents_code": measure["contents_code"],
                        "cells": measure["cells"],
                        "year": got["year"],
                        "users": users,
                        "marks": got["marks"],
                        "residents_year": profile["registered_year"],
                        "per_100_residents": None if rate is None else round(100 * rate, 1),
                        "more_users_than_residents": None if rate is None else round(100 * rate, 1) > 100,
                        "estimate": None if rate is None else {
                            "method": ESTIMATE_METHOD,
                            "alternative": MAIN_ALTERNATIVE,
                            "is_ssb_figure": False,
                            "users": {year: (None if persons is None else round(rate * persons))
                                      for year, persons in main.items()},
                        },
                    })
        details = {d["table"]: d for d in profile.get("source_details", [])}
        details.update({table: tables[table] for table in used if table in tables})
        profile["source_details"] = [details[table] for table in sorted(details)]
    return profiles


def summarise_users(profiles: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Per measure: coverage, the sum over kommuner and the spread of the rate."""
    collected: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        for group in profile["groups"]:
            for area in group["service_areas"]:
                for m in area.get("measures", []):
                    slot = collected.setdefault(m["measure_id"], {"year": m["year"], "kommuner": 0, "with_figure": 0,
                                                                  "users": 0, "residents": 0, "rates": [], "estimate": {}})
                    slot["kommuner"] += 1
                    if m["users"] is None:
                        continue
                    slot["with_figure"] += 1
                    slot["users"] += m["users"]
                    slot["residents"] += group["registered"] or 0
                    if m["per_100_residents"] is not None:
                        slot["rates"].append(m["per_100_residents"])
                    for year, users in (m["estimate"] or {"users": {}})["users"].items():
                        slot["estimate"][year] = slot["estimate"].get(year, 0) + (users or 0)
    out = {}
    for measure_id, slot in collected.items():
        rates = slot.pop("rates")
        out[measure_id] = {
            "year": slot["year"],
            "kommuner": slot["kommuner"],
            "kommuner_with_figure": slot["with_figure"],
            "users_sum_of_kommuner": slot["users"],
            "per_100_residents_overall": round(100 * slot["users"] / slot["residents"], 1) if slot["residents"] else None,
            "per_100_residents_min_median_max": [min(rates), median(rates), max(rates)] if rates else None,
            "kommuner_over_100": sum(1 for r in rates if r > 100),
            "estimate_sum_of_kommuner": dict(sorted(slot["estimate"].items())),
        }
    return out
