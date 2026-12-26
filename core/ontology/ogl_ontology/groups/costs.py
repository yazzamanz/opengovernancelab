"""What a service area costs the kommune, split into production and transfers (issue #13, first part).

For each **cost line** (one or more KOSTRA functions, ``data/service_area_costs.csv``)
and each kommune, from the connector's accounts records:

* ``gross``: gross operating expenditure;
* ``own_production``: what the kommune produces itself;
* ``purchased_production``: purchases that replace the kommune's own
  production (private barnehager are paid this way);
* ``transfers``: money paid out, of which ``transfers_to_others`` goes to
  others than public bodies and the kommune's own enterprises;
* ``user_fees``, ``operating_income`` and ``net``: what users pay, all income
  on the functions, and what is left for the kommune to finance.

The parts are SSB's own aggregates. They do not add up exactly to ``gross``;
the difference is kept in ``not_in_the_split`` and is not explained here.

``financing`` says what the kommune as a whole lives on. The general grant
and tax (free income) are not earmarked, so no part of them belongs to a
service. ``net_share_of_kommune_net_pct`` therefore says how much of the
kommune's net operating expenditure a line takes, and nothing about which
income paid for it.

``key_figures`` are SSB's own figures for the kommune's economy over up to five
years, each beside the figure for the whole country. ``population`` is the
kommune's residents today and in SSB's projection, whole and per age group.
Neither is worked out here, apart from adding ages together.

``buildings`` is, per year, what the kommune spent on maintenance per square metre of
the buildings it owns, the same for the country without Oslo, and the square metres it
owns. All three are SSB's own figures.

``functions`` is the kommune's net and gross expenditure on every KOSTRA function,
carried along as SSB gives it. A function without a figure is not there.

``production`` is what it costs to run each service, apart from what is paid
out, against how much is delivered: ``ogl_ontology.groups.production``.

Amounts are in 1000 kroner, as SSB publishes them. Per resident and per user
are in kroner. These are accounts for one year, not budgets.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from ..ids.builders import region_id
from . import _rows, load_service_areas, production, source_details

RECORD_TYPE = "kommune_service_costs"
ACCOUNTS_TABLE = "ssb:table:12367"
FINANCING_TABLE = "ssb:table:12364"
FUNCTION_SPENDING = "kommune_function_spending"   # the connector's record with a kommune's net and gross expenditure on every function
TOPIC_FIGURES = "kommune_topic_figures"   # the connector's record with SSB's key figures for the topics a member of a kommunestyre asks about
KEY_FIGURES_TABLE = "ssb:table:12143"
KEY_FIGURES = {  # name -> code in table 12143, in per cent of gross operating income
    "net_operating_result": "AGD23", "free_reserve": "56", "net_loan_debt": "KG31",
    "uncovered_overspending": "5900", "net_interest": "AGD97",
}
BUILDINGS = {"ssb:table:12051": "maintenance_per_m2", "ssb:table:11906": "owned_m2"}  # table -> the field its figure is kept in
WHOLE = "group:age:all"
# The groups shown for a kommune as a whole. Children under one year are in the whole and have no row of their own.
SHOWN_GROUPS = ("group:age:1-5", "group:age:6-15", "group:age:16-18", "group:age:19-66", "group:age:67-79", "group:age:80+")
PARTS = {  # field -> KOSTRA art code in table 12367
    "gross": "AGD10", "own_production": "AGD4", "purchased_production": "AGD51", "transfers": "AG34",
    "transfers_to_others": "A470", "user_fees": "A600", "operating_income": "AGD14", "net": "AGD2",
}
FINANCING = {  # field -> code in table 12364
    "free_income": "AG11", "general_grant": "A800", "tax": "AG12", "other_state_transfers": "A810",
    "property_tax": "AG10", "gross_operating_income": "AGD13", "gross_operating_expenditure": "AGD9",
    "net_operating_expenditure": "AGD1",
}


def load_cost_lines() -> list[dict[str, Any]]:
    areas = {(a["id"], a["group_id"]) for a in load_service_areas()}
    lines = []
    for row in _rows("service_area_costs.csv"):
        if row["service_area"] not in {area for area, _ in areas}:
            raise ValueError(f"{row['id']}: unknown service area {row['service_area']}")
        if row["per_resident_group"] and (row["service_area"], row["per_resident_group"]) not in areas:
            raise ValueError(f"{row['id']}: no GJELDER_GRUPPE link to {row['per_resident_group']}")
        row["functions"] = row["functions"].split("|")
        row["users_cell"] = ";".join(sorted(row["users_selection"].split(";"))) if row["users_selection"] else None
        lines.append(row)
    if len({l["id"] for l in lines}) != len(lines):
        raise ValueError("service_area_costs.csv has a cost line id twice")
    functions = [f for l in lines for f in l["functions"]]
    if len(set(functions)) != len(functions):
        raise ValueError("service_area_costs.csv counts a KOSTRA function in two cost lines")
    return lines


def _year_value(record: Mapping[str, Any]) -> tuple[str, Any]:
    ((year, value),) = record["years"].items()
    return year, value


def _pct(part: float | None, whole: float | None) -> float | None:
    return round(100 * part / whole, 1) if part is not None and whole else None


def _kroner(thousands: float | None, count: float | None) -> int | None:
    return round(1000 * thousands / count) if thousands is not None and count else None


def population_of(profile: Mapping[str, Any]) -> dict[str, Any]:
    """The kommune's residents, whole and per group, today and projected. The whole is the sum of the groups that cover every age once."""
    parts = [g for g in profile["groups"] if g["partition"]]
    whole: dict[str, dict[str, Any]] = {}
    for alternative in sorted({a for g in parts for a in g.get("projected") or {}}):
        years = sorted({y for g in parts for y in g["projected"].get(alternative, {})})
        for year in years:
            values = [g["projected"].get(alternative, {}).get(year) for g in parts]
            whole.setdefault(alternative, {})[year] = None if any(v is None for v in values) else sum(values)
    by_id = {g["group_id"]: g for g in profile["groups"]}
    return {"year": profile["registered_year"], "groups": [
        {"group_id": WHOLE, "registered": profile["registered_total"], "projected": whole},
        *({"group_id": g, "registered": by_id[g]["registered"], "projected": by_id[g].get("projected") or {}} for g in SHOWN_GROUPS if g in by_id)]}


def kommune_costs(
    accounts: Iterable[Mapping[str, Any]],
    profiles: Sequence[Mapping[str, Any]] = (),
    user_observations: Iterable[Mapping[str, Any]] = (),
    lines: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """One record per kommune. ``profiles`` gives residents per group, ``user_observations`` SSB's user counts."""
    lines = list(lines if lines is not None else load_cost_lines())
    accounts, user_observations = list(accounts), list(user_observations)
    topics = {r["region_code"]: {"figures": r["figures"], "country": r["country"], "tables_updated": r["tables_updated"], "retrieved_at": r["provenance"]["retrieved_at"]} for r in accounts if r.get("type") == TOPIC_FIGURES}
    accounts = [r for r in accounts if r.get("type") != TOPIC_FIGURES]
    produced = {r["region_code"]: r for r in accounts if r.get("type") == production.RECORD_TYPE}   # one record per kommune, not one per cell
    accounts = [r for r in accounts if r.get("type") != production.RECORD_TYPE]
    services = production.load_services() if produced else []
    tables = {d["table"]: d for d in source_details([*accounts, *user_observations])}
    amounts: dict[str, dict[tuple[str, str], Any]] = {}
    financing: dict[str, dict[str, Any]] = {}
    regions: dict[str, Mapping[str, Any]] = {}
    years: set[str] = set()
    key_figures: dict[str, dict[str, Any]] = {}
    buildings: dict[str, dict[str, dict[str, Any]]] = {}
    functions: dict[str, dict[str, Any]] = {}
    for record in accounts:
        code = record["region_code"]
        regions.setdefault(code, record)
        if record.get("type") == FUNCTION_SPENDING:
            years.add(record["year"])
            functions[code] = record["functions"]
            continue
        if record["table"] == KEY_FIGURES_TABLE:   # several years, so apart from the accounts of the latest one
            key_figures.setdefault(code, {})[record["dimensions"]["KOKartkap0000"]] = record
            continue
        if record["table"] in BUILDINGS:   # several years here too
            for at, figure in record["years"].items():
                buildings.setdefault(code, {}).setdefault(at, {})[BUILDINGS[record["table"]]] = figure
            for at, figure in (record.get("country_years") or {}).items():
                buildings.setdefault(code, {}).setdefault(at, {})["maintenance_per_m2_without_oslo"] = figure
            continue
        year, value = _year_value(record)
        years.add(year)
        if record["table"] == ACCOUNTS_TABLE:
            dims = record["dimensions"]
            amounts.setdefault(code, {})[(dims["KOKfunksjon0000"], dims["KOKart0000"])] = value
        elif record["table"] == FINANCING_TABLE:
            financing.setdefault(code, {})[record["dimensions"]["KOKartkap0000"]] = value
    if len(years) > 1:
        raise ValueError(f"accounts records are from more than one year: {sorted(years)}")
    populations = {p["region_code"]: population_of(p) for p in profiles}
    residents = {(p["region_code"], g["group_id"]): g["registered"] for p in profiles for g in p["groups"]}
    residents_year = {p["region_code"]: p["registered_year"] for p in profiles}
    # SSB's own projection of the age group, per alternative and year, carried along as SSB gives it.
    projected = {(p["region_code"], g["group_id"]): g.get("projected") or {} for p in profiles for g in p["groups"]}
    users: dict[tuple[str, str, str, str], tuple[str, Any]] = {}
    for record in user_observations:
        cell = ";".join(f"{name}={value}" for name, value in sorted(record["dimensions"].items()))
        users[(record["region_code"], record["table"], record["contents_code"], cell)] = _year_value(record)

    users_of: dict[str, list[Mapping[str, Any]]] = {}
    for record in user_observations if produced else ():
        users_of.setdefault(record["region_code"], []).append(record)
    if any(r["year"] != year for r in produced.values() for year in years):
        raise ValueError("the production records are from another year than the accounts")

    out = []
    for code in sorted(regions):
        first = regions[code]
        money = {field: financing.get(code, {}).get(art) for field, art in FINANCING.items()}
        total_net = money["net_operating_expenditure"]
        out_lines = []
        for line in lines:
            parts: dict[str, Any] = {}
            missing = []
            for field, art in PARTS.items():
                values = [amounts.get(code, {}).get((function, art)) for function in line["functions"]]
                if field == "gross":
                    missing = [f for f, v in zip(line["functions"], values) if v is None]
                parts[field] = None if all(v is None for v in values) else sum(v or 0 for v in values)
            split = [parts["own_production"], parts["purchased_production"], parts["transfers"]]
            entry = {
                "id": line["id"],
                "service_area": line["service_area"],
                "label": line["label_nb"],
                "functions": [f"kostra:funksjon:{f}" for f in line["functions"]],
                "functions_without_figure": missing,
                **parts,
                "not_in_the_split": None if parts["gross"] is None or None in split else parts["gross"] - sum(split),
                "transfers_share_of_gross_pct": _pct(parts["transfers"], parts["gross"]),
                "purchased_share_of_gross_pct": _pct(parts["purchased_production"], parts["gross"]),
                "net_share_of_kommune_net_pct": _pct(parts["net"], total_net),
                "per_resident": None,
                "per_user": None,
            }
            group = line["per_resident_group"]
            if group and (code, group) in residents:
                count = residents[(code, group)]
                entry["per_resident"] = {"group_id": group, "residents": count, "residents_year": residents_year[code],
                                         "net_kroner": _kroner(parts["net"], count),
                                         "projected_residents": projected.get((code, group)) or {}}
            if line["users_cell"]:
                found = users.get((code, f"ssb:table:{line['users_table']}", line["users_contents"], line["users_cell"]))
                if found is not None:
                    users_year, count = found
                    entry["per_user"] = {"label": line["users_label_nb"], "table": f"ssb:table:{line['users_table']}",
                                         "users": count, "users_year": users_year,
                                         "net_kroner": _kroner(parts["net"], count),
                                         "gross_kroner": _kroner(parts["gross"], count)}
            out_lines.append(entry)
        covered = [l["net"] for l in out_lines if l["net"] is not None]
        out.append({
            "type": RECORD_TYPE,
            "id": f"costs:{code}",
            "region_id": region_id(first["region_klass"], code, first["region_valid_from"]),
            "region_code": code,
            "region_name": first["region_name"],
            "year": next(iter(years)) if years else None,
            "unit": "1000 NOK",
            "accounts": "kommunekonsern, operating accounts (not budget)",
            "financing": money,
            "general_grant_share_of_free_income_pct": _pct(money["general_grant"], money["free_income"]),
            "free_income_is_not_earmarked": True,
            "key_figures": [
                {"figure": name, "years": {year: {"value": value, "country": (found.get("country_years") or {}).get(year)} for year, value in sorted(found["years"].items())}}
                for name, art in KEY_FIGURES.items() if (found := key_figures.get(code, {}).get(art))],
            "buildings": dict(sorted(buildings.get(code, {}).items())),
            "population": populations.get(code),
            "functions": functions.get(code, {}),
            **({"topics": topics[code]} if code in topics else {}),   # accounts kept from before the connector read them have none
            "production": production.lines(produced[code], users_of.get(code, ()), next((g["registered"] for g in (populations.get(code) or {"groups": []})["groups"] if g["group_id"] == WHOLE), None),
                                           services) if code in produced else [],
            "lines": out_lines,
            "lines_net_share_of_kommune_net_pct": _pct(sum(covered), total_net) if covered else None,
            "sources": sorted({ACCOUNTS_TABLE, FINANCING_TABLE} | ({KEY_FIGURES_TABLE} if code in key_figures else set()) | (set(BUILDINGS) if code in buildings else set()) | {l["per_user"]["table"] for l in out_lines if l["per_user"]}),
        })
        out[-1]["source_details"] = [tables[table] for table in out[-1]["sources"] if table in tables]
    return out


def summarise_costs(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Sums over kommuner per cost line, and the kommune financing totals."""
    lines: dict[str, dict[str, Any]] = {}
    money: dict[str, float] = {}
    for record in records:
        for field, value in record["financing"].items():
            money[field] = money.get(field, 0) + (value or 0)
        for line in record["lines"]:
            slot = lines.setdefault(line["id"], {"label": line["label"], **{f: 0 for f in PARTS}, "not_in_the_split": 0,
                                                 "kommuner_with_transfers_to_others": 0, "users": 0, "net_where_users": 0,
                                                 "residents": 0, "net_where_residents": 0})
            for field in PARTS:
                slot[field] += line[field] or 0
            slot["not_in_the_split"] += line["not_in_the_split"] or 0
            slot["kommuner_with_transfers_to_others"] += 1 if line["transfers_to_others"] else 0
            if line["per_user"] and line["per_user"]["users"]:
                slot["users"] += line["per_user"]["users"]
                slot["net_where_users"] += line["net"] or 0
            if line["per_resident"] and line["per_resident"]["residents"]:
                slot["residents"] += line["per_resident"]["residents"]
                slot["net_where_residents"] += line["net"] or 0
    for slot in lines.values():
        slot["transfers_share_of_gross_pct"] = _pct(slot["transfers"], slot["gross"])
        slot["purchased_share_of_gross_pct"] = _pct(slot["purchased_production"], slot["gross"])
        slot["not_in_the_split_share_of_gross_pct"] = _pct(slot["not_in_the_split"], slot["gross"])
        slot["net_kroner_per_user"] = _kroner(slot.pop("net_where_users"), slot["users"])
        slot["net_kroner_per_resident_in_group"] = _kroner(slot.pop("net_where_residents"), slot["residents"])
    net_lines = sum(slot["net"] for slot in lines.values())
    return {
        "kommuner": len(records),
        "year": records[0]["year"] if records else None,
        "unit": "1000 NOK",
        "financing_sum_of_kommuner": money,
        "general_grant_share_of_free_income_pct": _pct(money.get("general_grant"), money.get("free_income")),
        "lines_net_share_of_kommune_net_pct": _pct(net_lines, money.get("net_operating_expenditure")),
        "lines": lines,
    }
