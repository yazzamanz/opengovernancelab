"""Users and cost of the service area a provision belongs to (issue #18, value cases 1 and 6).

Two things are put together here, and they are of different kinds:

- **A link from a section of a law to a service area** ("barnehage", "grunnskole", "barnevern", …). It is written by
  this project (``ogl_ontology.groups``, ``groups/data/service_areas.csv``): the section that sets up the service, and
  the age group it is for. It is ``curated`` and ``unreviewed``; no person who knows the field has gone through it.
  A hard check holds it unreviewed, and the page marks it "Ikke validert".
- **Figures from SSB's KOSTRA** for that service area: what the kommuner spent on it in their accounts for the latest
  year, and how many users SSB counts. ``ogl_ontology.groups.costs`` reads them per kommune.

**The figures are for the service area, not for the section.** A service area rests on many provisions, and nothing
here says what one section costs. The page and the API say so wherever a figure stands.

**The national figure is the sum of the kommuner that have a figure.** SSB withholds small counts for single
kommuner, so a sum of kommuner can be lower than SSB's own figure for the country. Each sum says how many kommuner
are in it. Kroner per user is worked out only over the kommuner that have both the amount and the users.

**These are accounts, not budgets**, for the kommune as a group of entities (kommunekonsern). What the state spends,
and what households pay outside the kommune's accounts, is not here. A service area of the fylkeskommune has no
figures here.

**The forecast is SSB's projection of people and this project's arithmetic on the money.** For a line of cost with
an age group, ``service_area_forecast_kommune`` has the residents SSB projects for the group in the kommune (main, low
and high alternative), and what the line would cost if the kommune spent as much per resident in the group as in
the accounting year, at that year's prices. It is not a forecast of a budget: prices, wages, the share of the group
that uses the service, and what the kommune chooses to do are all held still. A lower figure is fewer residents
times the same amount, not a saving anyone has found. Lines without an age group have no forecast.

**Where the law sets no age, the group is the project's planning choice.** The care lines (institusjon,
hjemmetjenester, aktivisering) are set against residents aged 80 and over, by the owner's decision of 21 December 2026
(issue #221). Younger people receive these services too, and the cost is for users of all ages, so kroner per resident
aged 80+ is not what an older resident costs. A hard check holds that every such planning group is used by a line or
states why not.

**Licence.** SSB states CC BY 4.0 for its statistics; this project's contract does not mark it as verified, so the
inputs have ``licence_verified: false``. The owner decided on 20 December 2026 that the source is used and named.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

LINKS, COSTS = "service_area_links", "kommune_service_costs"
INPUTS = (LINKS, COSTS)
# Norway has 357 kommuner in 2026. Far fewer records means the accounts were not read whole.
FEWEST_KOMMUNER = 300
COVERS = "the records, in the file's order, without the times their sources were fetched"
ELEMENTS = ("own_production", "purchased_production", "transfers", "not_in_the_split", "user_fees", "operating_income")
AMOUNTS = ("gross", "net", "user_fees", "own_production", "purchased_production")

SERVICE_AREA_LINK = Table(
    name="service_area_link", sources=(LINKS,),
    description="A section of a law set next to the service area it sets up and the age group the service is for. Written by this project; not reviewed by anyone.",
    key=("id",), indexes=(("section_id", "service_area_id"), ("service_area_id", "id")),
    columns=(
        Column("id", nullable=False), Column("service_area_id", nullable=False), Column("label", nullable=False, description="the service area's name"),
        Column("level", nullable=False, description="kommune or fylkeskommune: who provides the service"),
        Column("group_id", nullable=False, description="the age group, for example group:age:1-5"),
        Column("basis", nullable=False, description="age_in_law (the law states the age), age_from_grade (the age follows from school grades) or not_age_limited (the law sets no age; the group is chosen for planning)"),
        Column("section_id", nullable=False, description="the section that sets up the service"), Column("document_id", nullable=False),
        Column("age_rule_section_id", description="the section that states the age, where one does and it is a section of this build"),
        Column("age_rule_ref", description="the provision that states the age, as written by the project"),
        Column("evidence", description="the project's own sentence on why the section and the group are set together"),
        Column("outside_service_types", description="why the section is not one the area's service types are read from, in the project's words; empty when it is one (issue #225)"),
        Column("no_cost_line_reason", description="for a planning group (basis not_age_limited) that no line of cost is set against: the project's own sentence on why; empty otherwise"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

SERVICE_AREA_COST = Table(
    name="service_area_cost", sources=(COSTS,),
    description="One line of cost for a service area, summed over the kommuner that have a figure: KOSTRA accounts for the latest year, and the users SSB counts.",
    key=("id",), indexes=(("service_area_id", "id"),),
    columns=(
        Column("id", nullable=False, description="for example cost:barnehage"), Column("service_area_id", nullable=False), Column("label", nullable=False),
        Column("functions", "json", nullable=False, description="the KOSTRA functions the line is made of"),
        Column("year", nullable=False, description="the accounting year"), Column("unit", nullable=False, description="the unit of the amounts: 1000 NOK"),
        Column("kommuner", "integer", nullable=False, description="how many kommuner are in the sums of amounts"),
        Column("gross", "integer", nullable=False, description="gross operating expenditure"), Column("net", "integer", nullable=False, description="net operating expenditure"),
        Column("user_fees", "integer", nullable=False), Column("own_production", "integer", nullable=False), Column("purchased_production", "integer", nullable=False),
        Column("users_label", description="what SSB counts as a user of this line; empty when the project has no count of users for it"),
        Column("users_table", description="the SSB table the users are from"), Column("users_year"),
        Column("users", "integer", description="the users, summed over the kommuner that have a count"),
        Column("kommuner_with_users", "integer", nullable=False, description="how many kommuner have a count of users; SSB withholds small counts"),
        Column("net_kroner_per_user", "integer", description="net expenditure in kroner per user, over the kommuner that have both"),
        Column("group_id", description="the age group the line is set against: the age the law states, or, where the law sets none, the project's planning group (link basis not_age_limited)"),
        Column("residents", "integer", description="residents in that age group, summed over the kommuner"), Column("residents_year"),
        Column("net_kroner_per_resident", "integer", description="net expenditure in kroner per resident in the age group"),
    ))

SERVICE_AREA_COST_KOMMUNE = Table(
    name="service_area_cost_kommune", sources=(COSTS,),
    description="The same line for one kommune.",
    key=("cost_id", "region_code"), indexes=(("region_code", "cost_id"),),
    columns=(
        Column("cost_id", nullable=False), Column("service_area_id", nullable=False), Column("region_code", nullable=False, description="the kommune's number"),
        Column("region_name", nullable=False), Column("gross", "integer", nullable=False), Column("net", "integer", nullable=False),
        Column("own_production", "integer", description="the part of gross expenditure that is the kommune's own production (KOSTRA AGD4)"),
        Column("purchased_production", "integer", description="the part that is services bought from others in place of own production (AGD51)"),
        Column("transfers", "integer", description="the part that is transfers (AG34)"),
        Column("not_in_the_split", "integer", description="gross less the three parts above; SSB's parts do not always add up to its gross figure"),
        Column("user_fees", "integer", description="what users paid (art 600); an income, not a part of gross expenditure"),
        Column("operating_income", "integer", description="operating income on the line (AGD14)"),
        Column("net_share_of_kommune_net_pct", "real", description="the line's share of the kommune's whole net operating expenditure"),
        Column("users", "integer", description="empty when SSB gives no count for the kommune"),
        Column("net_kroner_per_user", "integer"), Column("residents", "integer"), Column("net_kroner_per_resident", "integer"),
    ))



ALTERNATIVES = {"MMMM": "main", "LLML": "low", "HHMH": "high"}  # SSB's names for its main, low and high national growth alternatives

SERVICE_AREA_FORECAST_KOMMUNE = Table(
    name="service_area_forecast_kommune", sources=(COSTS,),
    description="SSB's projection of the age group of a line of cost, per kommune, and what the line would cost if the kommune spent as much per "
                "resident in the group as in the accounting year. An arithmetic carried forward, not a forecast of any budget.",
    key=("cost_id", "region_code", "alternative", "year"), indexes=(("region_code", "cost_id"),),
    columns=(
        Column("cost_id", nullable=False), Column("service_area_id", nullable=False), Column("region_code", nullable=False),
        Column("alternative", nullable=False, description="SSB's alternative: MMMM (main), LLML (low national growth) or HHMH (high national growth)"),
        Column("year", nullable=False, description="the year of the projection"),
        Column("residents", "integer", nullable=False, description="residents in the age group, as SSB projects them"),
        Column("net_at_unchanged_cost_per_resident", "integer",
               description="1000 NOK at the accounting year's prices: the line's net expenditure times projected residents over residents today; empty when the group has no resident today"),
        Column("net_change", "integer", description="that figure less the net expenditure of the accounting year; below zero when the group shrinks"),
    ))

KOMMUNE_KEY_FIGURE = Table(
    name="kommune_key_figure", sources=(COSTS,),
    description="Key figures of a kommune's economy as SSB works them out (KOSTRA table 12143), per year, beside SSB's figure for the whole country.",
    key=("region_code", "figure", "year"),
    columns=(
        Column("region_code", nullable=False), Column("region_name", nullable=False),
        Column("figure", nullable=False, description="net_operating_result, free_reserve, net_loan_debt, uncovered_overspending (below zero when the kommune has any, as SSB writes it) or net_interest"),
        Column("year", nullable=False, description="the accounting year"),
        Column("value", "real", description="per cent of the kommune's gross operating income; empty when SSB gives none, for example for the years before the kommune got its number"),
        Column("country", "real", description="the same figure for the kommuner of the whole country, as SSB gives it"),
    ))

KOMMUNE_POPULATION = Table(
    name="kommune_population", sources=(COSTS,),
    description="A kommune's residents, whole and per age group: registered today and as SSB projects them.",
    key=("region_code", "group_id", "series", "year"),
    columns=(
        Column("region_code", nullable=False), Column("region_name", nullable=False),
        Column("group_id", nullable=False, description="group:age:all for the whole kommune, or an age group; the groups shown leave out children under one year, who are in the whole"),
        Column("series", nullable=False, description="registered, or SSB's alternative: MMMM (main), LLML (low national growth), HHMH (high national growth)"),
        Column("year", nullable=False), Column("residents", "integer", nullable=False),
    ))

TABLES = (SERVICE_AREA_LINK, SERVICE_AREA_COST, SERVICE_AREA_COST_KOMMUNE, SERVICE_AREA_FORECAST_KOMMUNE, KOMMUNE_KEY_FIGURE, KOMMUNE_POPULATION)
KOMMUNE_FUNCTION_SPENDING = Table(
    name="kommune_function_spending", sources=(COSTS,),
    description="What one kommune spent on one KOSTRA function in the accounting year (SSB table 12367, the kommune with its own enterprises). SSB's groups of functions are not here.",
    key=("region_code", "function"), indexes=(("function", "region_code"),),
    columns=(
        Column("region_code", nullable=False), Column("function", nullable=False, description="SSB's three-digit code; its name is in kostra_function"),
        Column("year", nullable=False, description="the accounting year"),
        Column("net", "integer", description="net operating expenditure, 1000 kr (AGD2)"), Column("gross", "integer", description="gross operating expenditure, 1000 kr (AGD10)"),
    ))
KOMMUNE_BUILDINGS = Table(
    name="kommune_buildings", sources=(COSTS,),
    description="What a kommune spends on maintaining the buildings it owns, per year, as SSB gives it (KOSTRA tables 12051 and 11906): offices, barnehager, schools, institutions, sports and culture.",
    key=("region_code", "year"),
    columns=(
        Column("region_code", nullable=False), Column("region_name", nullable=False), Column("year", nullable=False, description="the accounting year"),
        Column("maintenance_per_m2", "integer", description="kroner per square metre the kommune owns, in the operating accounts; empty when SSB gives none"),
        Column("maintenance_per_m2_without_oslo", "integer", description="the same figure for the kommuner of the country without Oslo, as SSB gives it"),
        Column("owned_m2", "integer", description="square metres the kommune owns; what it rents is not in it"),
    ))
KEY_FIGURES = ("net_operating_result", "free_reserve", "net_loan_debt", "uncovered_overspending", "net_interest")
WHOLE = "group:age:all"


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when SSB was asked."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k not in ("source_details", "provenance")}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def read_on(path: str | Path) -> str | None:
    """The day SSB's figures were read, in UTC: the earliest among the tables. The page shows it: a build can use an earlier copy (issue #547)."""
    return min((source["retrieved_at"][:10] for record in _lines(path) for source in record.get("source_details") or () if source.get("retrieved_at")), default=None)


def _whole_kommune(build: Build, kommuner: list[dict[str, Any]]) -> None:
    """The kommune as a whole: SSB's key figures of its economy, and its residents today and projected. Nothing is worked out here."""
    figures, people = [], []
    for kommune in kommuner:
        who = {"region_code": kommune["region_code"], "region_name": kommune["region_name"]}
        for figure in kommune.get("key_figures") or []:
            figures += [{**who, "figure": figure["figure"], "year": year, "value": v["value"], "country": v["country"]} for year, v in sorted(figure["years"].items())]
        population = kommune.get("population") or {"groups": []}
        for group in population["groups"]:
            if group["registered"] is not None:
                people.append({**who, "group_id": group["group_id"], "series": "registered", "year": population["year"], "residents": group["registered"]})
            people += [{**who, "group_id": group["group_id"], "series": alternative, "year": year, "residents": residents}
                       for alternative, years in sorted(group["projected"].items()) for year, residents in sorted(years.items()) if residents is not None]
    build.add(KOMMUNE_KEY_FIGURE, figures)
    houses = [{"region_code": kommune["region_code"], "region_name": kommune["region_name"], "year": year,
               **{f: v.get(f) for f in ("maintenance_per_m2", "maintenance_per_m2_without_oslo", "owned_m2")}}
              for kommune in kommuner for year, v in sorted((kommune.get("buildings") or {}).items())]
    if houses:   # accounts kept from a run before the connector read the buildings have none, as with the functions below
        build.add(KOMMUNE_BUILDINGS, houses)
        build.check_none("kommune: no figure for the buildings is below zero",
                         [f"{r['region_code']} {r['year']}" for r in houses if min(r["maintenance_per_m2"] or 0, r["owned_m2"] or 0) < 0])
    spending = [{"region_code": kommune["region_code"], "function": code, "year": kommune["year"], "net": v.get("net"), "gross": v.get("gross")}
                for kommune in kommuner for code, v in sorted((kommune.get("functions") or {}).items())]
    if spending:   # accounts kept from a run before the connector read every function have none, and the build then has no such table
        build.add(KOMMUNE_FUNCTION_SPENDING, spending)
    build.add(KOMMUNE_POPULATION, people)
    build.check_none("kommune: every key figure is one the step knows", sorted({r["figure"] for r in figures} - set(KEY_FIGURES)))
    build.check_none("kommune: every projection is one of SSB's alternatives the step knows", sorted({r["series"] for r in people} - set(ALTERNATIVES) - {"registered"}))
    whole = {(r["region_code"], r["series"], r["year"]): r["residents"] for r in people if r["group_id"] == WHOLE}
    parts: Counter = Counter()
    for r in people:
        if r["group_id"] != WHOLE:
            parts[(r["region_code"], r["series"], r["year"])] += r["residents"]
    # The groups do not overlap, and only children under one year are outside them.
    build.check_none("kommune: the age groups shown are never more than the whole kommune", sorted(str(k) for k, n in parts.items() if n > whole.get(k, -1)))


def run(build: Build, options: Mapping[str, Any]) -> None:
    links, kommuner = _lines(build.input(LINKS).path), _lines(build.input(COSTS).path)
    sections = {r["id"]: r["document_id"] for r in build.rows("section")}

    link_rows = [{
        "id": link["id"], "service_area_id": link["from"], "label": link["service_area_label"], "level": link["level"], "group_id": link["to"], "basis": link["basis"],
        "section_id": (link.get("legal_basis") or {}).get("section"), "document_id": (link.get("legal_basis") or {}).get("document"),
        "age_rule_section_id": (link.get("age_rule_source") or {}).get("section") if (link.get("age_rule_source") or {}).get("section") in sections else None,
        "age_rule_ref": (link.get("age_rule_source") or {}).get("ref"), "evidence": link.get("evidence"),
        "outside_service_types": link.get("outside_service_types") or None,
        "no_cost_line_reason": link.get("no_cost_line_reason") or None,
        "link_class": link["link_class"], "review_status": link["review_status"],
    } for link in links]
    build.add(SERVICE_AREA_LINK, link_rows)

    per_kommune: list[dict[str, Any]] = []
    by_line: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for kommune in kommuner:
        for line in kommune["lines"]:
            per_user, per_resident = line.get("per_user") or {}, line.get("per_resident") or {}
            by_line[line["id"]].append((kommune, line))
            per_kommune.append({
                "cost_id": line["id"], "service_area_id": line["service_area"], "region_code": kommune["region_code"], "region_name": kommune["region_name"],
                "gross": line["gross"], "net": line["net"], "net_share_of_kommune_net_pct": line.get("net_share_of_kommune_net_pct"),
                **{name: line.get(name) for name in ELEMENTS},
                "users": per_user.get("users"), "net_kroner_per_user": per_user.get("net_kroner"),
                "residents": per_resident.get("residents"), "net_kroner_per_resident": per_resident.get("net_kroner"),
            })
    # The age group carried forward with SSB's projection, at the same net expenditure per resident as in the accounts.
    forecast: list[dict[str, Any]] = []
    unknown_alternatives: set[str] = set()
    for kommune in kommuner:
        for line in kommune["lines"]:
            per_resident = line.get("per_resident") or {}
            today = per_resident.get("residents")
            for alternative, years in sorted((per_resident.get("projected_residents") or {}).items()):
                if alternative not in ALTERNATIVES:
                    unknown_alternatives.add(alternative)
                    continue
                for year, residents in sorted(years.items()):
                    if residents is None:
                        continue
                    net = round(line["net"] * residents / today) if today and line.get("net") is not None else None
                    forecast.append({"cost_id": line["id"], "service_area_id": line["service_area"], "region_code": kommune["region_code"], "alternative": alternative,
                                     "year": str(year), "residents": residents, "net_at_unchanged_cost_per_resident": net,
                                     "net_change": net - line["net"] if net is not None else None})
    build.add(SERVICE_AREA_FORECAST_KOMMUNE, forecast)
    _whole_kommune(build, kommuner)

    cost_rows = []
    for cost_id, pairs in sorted(by_line.items()):
        first = pairs[0][1]
        with_users = [(k, l) for k, l in pairs if (l.get("per_user") or {}).get("users") is not None]   # a count of 0 is a count; None is no count
        with_residents = [(k, l) for k, l in pairs if (l.get("per_resident") or {}).get("residents")]
        users = sum(l["per_user"]["users"] for _, l in with_users)
        residents = sum(l["per_resident"]["residents"] for _, l in with_residents)
        some_user, some_resident = (with_users[0][1]["per_user"] if with_users else first.get("per_user") or {}), (with_residents[0][1]["per_resident"] if with_residents else {})
        cost_rows.append({
            "id": cost_id, "service_area_id": first["service_area"], "label": first["label"], "functions": [f.rsplit(":", 1)[-1] for f in first["functions"]],
            "year": pairs[0][0]["year"], "unit": pairs[0][0]["unit"], "kommuner": len(pairs),
            **{name: sum(l[name] for _, l in pairs) for name in AMOUNTS},
            "users_label": some_user.get("label"), "users_table": some_user.get("table"), "users_year": some_user.get("users_year"),
            "users": users if with_users else None, "kommuner_with_users": len(with_users),
            "net_kroner_per_user": round(sum(l["net"] for _, l in with_users) * 1000 / users) if users else None,
            "group_id": some_resident.get("group_id"), "residents": residents or None, "residents_year": some_resident.get("residents_year"),
            "net_kroner_per_resident": round(sum(l["net"] for _, l in with_residents) * 1000 / residents) if residents else None,
        })
    build.add(SERVICE_AREA_COST, cost_rows)
    build.add(SERVICE_AREA_COST_KOMMUNE, per_kommune)
    years = {k["year"] for k in kommuner}
    if years:
        build.state(COSTS, as_of=max(years))

    areas = {r["service_area_id"] for r in link_rows}
    build.check_none("service areas: every link is curated and unreviewed", [r["id"] for r in link_rows if (r["link_class"], r["review_status"]) != ("curated", "unreviewed")])
    build.check_none("service areas: every link stands on a section of this build, in the document it names",
                     [r["id"] for r in link_rows if not r["section_id"] or sections.get(r["section_id"]) != r["document_id"]])
    build.check_none("service areas: no link is there twice", [k for k, n in Counter((r["service_area_id"], r["group_id"], r["section_id"]) for r in link_rows).items() if n > 1])
    build.check("service areas: the accounts were read for the kommuner whole", len(kommuner) >= FEWEST_KOMMUNER, f"{len(kommuner)} kommuner; at least {FEWEST_KOMMUNER}")
    build.check("service areas: the accounts are of one year and in one unit", len(years) == 1 and {k["unit"] for k in kommuner} == {"1000 NOK"}, f"years {sorted(years)}")
    build.check_none("service areas: every line of cost belongs to a service area that has a link to a section", sorted({r["service_area_id"] for r in cost_rows} - areas))
    # Where the law sets no age, the project chooses a planning group. Each such choice is used by a line of cost, or says why not (issue #221).
    used = {(r["service_area_id"], r["group_id"]) for r in cost_rows if r["group_id"]}
    build.check_none("service areas: every planning group (not_age_limited) is used by a line of cost or states why not",
                     sorted(r["id"] for r in link_rows if r["basis"] == "not_age_limited" and (r["service_area_id"], r["group_id"]) not in used and not r["no_cost_line_reason"]))
    build.check_none("service areas: a link a line of cost uses gives no reason for not being used",
                     sorted(r["id"] for r in link_rows if r["no_cost_line_reason"] and (r["service_area_id"], r["group_id"]) in used))
    today_of = {(r["cost_id"], r["region_code"]): r for r in per_kommune if r["residents"] is not None}
    build.check_none("service areas: SSB's projection has no alternative the step does not know", sorted(unknown_alternatives))
    build.check_none("service areas: a projection stands on a line the kommune has residents for",
                     sorted({f"{r['cost_id']} {r['region_code']}" for r in forecast if (r["cost_id"], r["region_code"]) not in today_of}))
    placed = [(r, today_of[(r["cost_id"], r["region_code"])]) for r in forecast if (r["cost_id"], r["region_code"]) in today_of]
    build.check_none("service areas: a projected cost is there exactly when the group has a resident today and the line has a net amount",
                     sorted({f"{r['cost_id']} {r['region_code']}" for r, now in placed
                             if (r["net_at_unchanged_cost_per_resident"] is None) != (not now["residents"] or now["net"] is None)}))
    # Held a second way, without the division: cost over residents is the same in the projection as today, to the rounding.
    build.check_none("service areas: a projected cost follows the projected residents",
                     sorted({f"{r['cost_id']} {r['region_code']} {r['alternative']} {r['year']}" for r, now in placed if r["net_at_unchanged_cost_per_resident"] is not None
                             and abs(r["net_at_unchanged_cost_per_resident"] * now["residents"] - now["net"] * r["residents"]) > now["residents"]}))
    build.check_none("service areas: the parts of a kommune's gross expenditure and what is left over add up to it",
                     sorted(f"{r['cost_id']} {r['region_code']}" for r in per_kommune
                            if None not in (r["own_production"], r["purchased_production"], r["transfers"], r["not_in_the_split"])
                            and r["own_production"] + r["purchased_production"] + r["transfers"] + r["not_in_the_split"] != r["gross"]))
    build.check_none("service areas: no kommune has a line twice", [k for k, n in Counter((r["cost_id"], r["region_code"]) for r in per_kommune).items() if n > 1])
    # The sums are made a second way, from the rows per kommune, so a slip above stops the build.
    for name in ("gross", "net"):
        again = Counter()
        for row in per_kommune:
            again[row["cost_id"]] += row[name]
        build.check_none(f"service areas: a line's {name} amount is the sum of its kommuner", [r["id"] for r in cost_rows if r[name] != again[r["id"]]])
    counted = Counter()
    for row in per_kommune:
        counted[row["cost_id"]] += row["users"] or 0
    build.check_none("service areas: a line's users are the sum of the kommuner that have a count", [r["id"] for r in cost_rows if (r["users"] or 0) != counted[r["id"]]])
    build.check_none("service areas: kroner per user is given only where there are users", [r["id"] for r in cost_rows if (r["net_kroner_per_user"] is None) != (not r["users"])])
    build.notes["service_areas"] = {
        "links": len(link_rows), "service_areas": len(areas), "sections_with_a_service_area": len({r["section_id"] for r in link_rows}),
        "cost_lines": len(cost_rows), "service_areas_with_a_cost_line": len({r["service_area_id"] for r in cost_rows}),
        "service_areas_without_figures": sorted(areas - {r["service_area_id"] for r in cost_rows}),
        "kommuner": len(kommuner), "year": max(years) if years else None, "reviewed": 0,
        "kommuner_without_a_count_of_users": {r["id"]: r["kommuner"] - r["kommuner_with_users"] for r in cost_rows if r["users_label"]},
        "forecast_rows": len(forecast), "forecast_years": sorted({r["year"] for r in forecast}), "forecast_alternatives": sorted({r["alternative"] for r in forecast}),
        "lines_with_a_forecast": sorted({r["cost_id"] for r in forecast}), "kommuner_with_a_forecast": len({r["region_code"] for r in forecast}),
        "what_is_not_here": "what one section costs; the state's own spending and transfers; what households pay outside the kommune's accounts; "
                            "fylkeskommuner; budgets; SSB's own figure for the country",
    }
