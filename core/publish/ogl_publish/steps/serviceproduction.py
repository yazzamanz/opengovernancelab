"""What it costs a kommune to run each service, apart from what it pays out, set against how much the service delivers.

The figures are SSB's (KOSTRA accounts, table 12367, and SSB's counts of cases, applications, children and users). Which KOSTRA
functions make up a service, what is a payout and what is counted, is this project's own list
(``ogl_ontology.groups``, ``data/service_production.csv``), unreviewed; ``ogl_ontology.groups.production`` works the lines out.

**Running cost is not payouts.** ``operations`` is what the kommune spent on producing the service: its own production and what it
buys in place of it. ``payouts`` is money passed on to people. Both are in 1000 kroner, for one accounting year.

**A figure per unit is not a grade.** It moves with what the users need, with how the kommune books its costs, and with how small
it is. Nothing here ranks a kommune, and a lower figure is not a saving. A kommune is set beside the middle half of the kommuner
of about its own size, and only those with at least ``FEWEST_UNITS`` units are in that comparison: with fewer, one case moves the figure.

**The national figure is the sum over the kommuner whose payout is known**, those with a payout larger than what they booked
included. Leaving them out would make running cost look higher than it is.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from statistics import quantiles
from typing import Any

from ogl_ontology.groups.production import NO_ACCOUNTS, NO_PAYOUT, PROBLEMS, load_services, tables_of

from ..build import Build
from ..tables import Column, Table
from .servicecosts import COSTS, WHOLE, _lines

FEWEST_UNITS = 20       # fewer cases than this, and one case more or less moves the figure per unit a lot
FEWEST_KOMMUNER = 10    # fewer kommuner than this is no comparison
SIZES = (("small", 0), ("medium", 5_000), ("large", 20_000))   # residents, from

SERVICE_PRODUCTION = Table(
    name="service_production", sources=(COSTS,),
    description="A service and what it costs the kommuner to run it, apart from what they pay out, against how much it delivers. SSB's figures; the list of services is this project's, not reviewed.",
    key=("id",),
    columns=(
        Column("id", nullable=False, description="for example production:sosialhjelp"), Column("ordinal", "integer", nullable=False, description="the order of the list"),
        Column("kind", nullable=False, description="case (applications, cases and payouts), direct (work done with people) or shared (administration, not spread over the others)"),
        Column("label", nullable=False), Column("functions", "json", nullable=False, description="the KOSTRA functions the service is run on"),
        Column("tables", "json", nullable=False, description="the SSB tables the figures are from"),
        Column("year", nullable=False, description="the accounting year, and the year of the count"), Column("unit", nullable=False, description="the unit of the amounts: 1000 NOK"),
        Column("payout_label", description="what is paid out; empty when the service has no payout of its own"),
        Column("count_label", description="what SSB counts; empty when no count fits what the service is spent on"), Column("count_unit", description="one of them"),
        Column("no_count_reason", description="why no figure per unit is worked out, in the project's words"), Column("note", description="what is in the cost, or left out of it, that a reader has to know"),
        Column("kommuner", "integer", nullable=False, description="how many kommuner are in the sums of amounts"),
        Column("operations", "integer", nullable=False, description="the cost of running the service: what was spent less what was paid out"),
        Column("payouts", "integer", description="what was paid out to people"),
        Column("kommuner_with_count", "integer", nullable=False, description="how many kommuner have both the amounts and the count"),
        Column("count", "integer", description="the count, summed over them"), Column("kroner_per_unit", "integer", description="running cost in kroner per unit, over them"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SERVICE_PRODUCTION_KOMMUNE = Table(
    name="service_production_kommune", sources=(COSTS,),
    description="The same for one kommune.",
    key=("production_id", "region_code"), indexes=(("region_code", "production_id"),),
    columns=(
        Column("production_id", nullable=False), Column("region_code", nullable=False, description="the kommune's number"), Column("region_name", nullable=False),
        Column("size", description="small (under 5 000 residents), medium (5 000 to 19 999) or large (20 000 and up)"),
        Column("operations", "integer", description="the cost of running the service, 1000 NOK; empty when it cannot be told from what was paid out"),
        Column("wages", "integer", description="the part of it that is wages less sick pay refunds; empty when payouts are booked as wages"),
        Column("payouts", "integer", description="what was paid out to people, 1000 NOK"),
        Column("count", "integer", description="empty when SSB gives no count for the kommune"),
        Column("kroner_per_unit", "integer", description="running cost in kroner per unit; empty when either is missing"),
        Column("few_units", "integer", nullable=False, description=f"1 when there are fewer than {FEWEST_UNITS} units, so that one more or less moves the figure a lot"),
        Column("problem", description="why a figure is empty: " + ", ".join(PROBLEMS)),
    ))

SERVICE_PRODUCTION_SPREAD = Table(
    name="service_production_spread", sources=(COSTS,),
    description=f"Running cost per unit among kommuner of about the same size: the middle value and the bounds of the middle half. Only kommuner with at least {FEWEST_UNITS} units are in it.",
    key=("production_id", "size"),
    columns=(
        Column("production_id", nullable=False), Column("size", nullable=False), Column("kommuner", "integer", nullable=False),
        Column("lower", "integer", nullable=False, description="a quarter of the kommuner are at or below this"), Column("median", "integer", nullable=False),
        Column("upper", "integer", nullable=False, description="a quarter of the kommuner are at or above this"),
    ))
TABLES = (SERVICE_PRODUCTION, SERVICE_PRODUCTION_KOMMUNE, SERVICE_PRODUCTION_SPREAD)


def size_of(residents: int | None) -> str | None:
    return None if residents is None else [name for name, start in SIZES if residents >= start][-1]


def _residents(kommune: Mapping[str, Any]) -> int | None:
    return next((g["registered"] for g in (kommune.get("population") or {}).get("groups", ()) if g["group_id"] == WHOLE), None)


def _sum(rows: Iterable[Mapping[str, Any]], field: str) -> int:
    return sum(r[field] or 0 for r in rows)


def _running(service: Mapping[str, Any], rows: list[Mapping[str, Any]]) -> int:
    """What running the service cost these kommuner together. What SSB counts as paid out is inside what was spent; a payout read from the accounts is a transfer and is not."""
    return _sum(rows, "spent") - (_sum(rows, "payouts") if service["payout_cell"] else 0)


def run(build: Build, options: Mapping[str, Any]) -> None:
    kommuner = [k for k in _lines(build.input(COSTS).path) if k.get("production")]
    if not kommuner:   # an older copy of the accounts has none: the build then has no such tables, and the page says so
        return
    services = {s["id"]: s for s in load_services()}
    lines: dict[str, list[tuple[Mapping[str, Any], Mapping[str, Any]]]] = defaultdict(list)
    for kommune in kommuner:
        for line in kommune["production"]:
            lines[line["id"]].append((kommune, line))
    build.check_none("service production: every line is of a service on the project's list, and every service has lines", sorted(set(lines) ^ set(services)))

    per_kommune, spread, whole = [], [], []
    for ordinal, (production_id, service) in enumerate(services.items()):
        pairs = lines.get(production_id, [])
        rows = [{
            "production_id": production_id, "region_code": k["region_code"], "region_name": k["region_name"], "size": size_of(_residents(k)),
            **{name: line[name] for name in ("operations", "wages", "payouts", "count", "kroner_per_unit", "problem")},
            "few_units": int(line["count"] is not None and line["count"] < FEWEST_UNITS),
        } for k, line in pairs]
        per_kommune += rows
        for size, _ in SIZES:
            values = [r["kroner_per_unit"] for r in rows if r["size"] == size and r["kroner_per_unit"] is not None and not r["few_units"]]
            if len(values) >= FEWEST_KOMMUNER:
                lower, median, upper = (round(q) for q in quantiles(values, n=4, method="inclusive"))
                spread.append({"production_id": production_id, "size": size, "kommuner": len(values), "lower": lower, "median": median, "upper": upper})
        known = [line for _, line in pairs if line["problem"] not in (NO_ACCOUNTS, NO_PAYOUT)]
        counted = [line for line in known if line["count"] is not None]
        count = _sum(counted, "count")
        whole.append({
            "id": production_id, "ordinal": ordinal, "kind": service["kind"], "label": service["label_nb"], "functions": service["functions"], "tables": tables_of(service),
            "year": max(k["year"] for k in kommuner), "unit": kommuner[0]["unit"], "payout_label": service["payout_label_nb"] or None,
            "count_label": service["count_label_nb"] or None, "count_unit": service["unit_nb"] or None, "no_count_reason": service["no_count_nb"] or None, "note": service["note_nb"] or None,
            "kommuner": len(known), "operations": _running(service, known),
            "payouts": _sum(known, "payouts") if service["payout_label_nb"] else None,
            "kommuner_with_count": len(counted), "count": count or None,
            "kroner_per_unit": round(_running(service, counted) * 1000 / count) if count else None,
            "link_class": "curated", "review_status": "unreviewed",
        })
    build.add(SERVICE_PRODUCTION, whole)
    build.add(SERVICE_PRODUCTION_KOMMUNE, per_kommune)
    build.add(SERVICE_PRODUCTION_SPREAD, spread)

    build.check_none("service production: every service is marked curated and unreviewed", [r["id"] for r in whole if (r["link_class"], r["review_status"]) != ("curated", "unreviewed")])
    build.check("service production: the figures are of one year and in one unit", len({(k["year"], k["unit"]) for k in kommuner}) == 1)
    build.check_none("service production: no kommune has a service twice", [k for k, n in Counter((r["production_id"], r["region_code"]) for r in per_kommune).items() if n > 1])
    build.check_none("service production: a figure per unit is there exactly when nothing is missing, and a missing one says why",
                     [f"{r['production_id']} {r['region_code']}" for r in per_kommune if services[r["production_id"]]["count_cells"] and (r["kroner_per_unit"] is None) != (r["problem"] is not None)])
    build.check_none("service production: a service without a fitting count has no figure per unit", [f"{r['production_id']} {r['region_code']}" for r in per_kommune if r["kroner_per_unit"] is not None and not services[r["production_id"]]["count_cells"]])
    build.check_none("service production: every problem is one the page has words for", sorted({r["problem"] for r in per_kommune if r["problem"]} - set(PROBLEMS)))
    # Held a second way, without the division.
    build.check_none("service production: kroner per unit times the units is the running cost, to the rounding",
                     [f"{r['production_id']} {r['region_code']}" for r in per_kommune if r["kroner_per_unit"] is not None and abs(r["kroner_per_unit"] * r["count"] - r["operations"] * 1000) > r["count"]])
    build.check_none("service production: the bounds of a comparison are in order", [f"{r['production_id']} {r['size']}" for r in spread if not r["lower"] <= r["median"] <= r["upper"]])
    # The sums again, from the rows per kommune. A kommune whose payout is larger than what it booked has no running cost of its own,
    # and pulls the sum down: the country's sum is never above the sum of the rows.
    again, unfit = Counter(), {r["production_id"] for r in per_kommune if r["operations"] is None}
    for r in per_kommune:
        again[r["production_id"]] += r["operations"] or 0
    build.check_none("service production: the country's running cost is the sum of its kommuner, less what does not fit together",
                     [r["id"] for r in whole if (r["operations"] > again[r["id"]] if r["id"] in unfit else r["operations"] != again[r["id"]])])
    build.notes["service_production"] = {
        "services": len(whole), "kommuner": len(kommuner), "services_with_a_figure_per_unit": sum(1 for r in whole if r["kroner_per_unit"]), "reviewed": 0,
        "operations_by_kind": {kind: sum(r["operations"] for r in whole if r["kind"] == kind) for kind in sorted({r["kind"] for r in whole})},
        "rows_without_a_figure_by_problem": dict(sorted(Counter(r["problem"] for r in per_kommune if r["problem"]).items())),
    }
