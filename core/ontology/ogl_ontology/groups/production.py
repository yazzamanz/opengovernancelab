"""What it costs a kommune to produce a service, apart from what it pays out, set against how much it delivers.

``data/service_production.csv`` says, for each service, which KOSTRA functions it is run on, what is a payout and what is counted. The
list is this project's own and no person who knows the field has gone through it.

* ``operations`` (1000 kroner): the cost of running the service. SSB's own production plus what is bought in place of it (AGD4 and
  AGD51 in table 12367). Transfers are not in it: they are money passed on. Where SSB counts what was paid out, that count is taken
  off instead: the introduksjonsprogram and the kvalifiseringsprogram book the payout as wages, and about 80 kommuner let another
  kommune pay their sosialhjelp and book it all as a service they buy, so that the payout cannot be seen in their accounts.
  Where that count is larger than all the kommune spent, the two do not fit together: ``operations`` is then empty.
* ``spent`` (1000 kroner): the same before that count is taken off, so that a sum of many kommuner can be made without leaving out
  those whose figures do not fit, which would make the rest look dearer than they are.
* ``payouts`` (1000 kroner): what the kommune paid to people in the scheme.
* ``count`` and ``kroner_per_unit``: how many cases, applications, children or users SSB counts, and operations divided by that.
* ``problem`` says why a figure is not there, and nothing is guessed in its place.

Three kinds of service are kept apart: ``case`` (applications, cases and payouts), ``direct`` (work done with people: care, school,
barnehage) and ``shared`` (administration, which is not spread over the others). A low figure per unit is not a good service, and
neither is it a saving: what a user needs, how a kommune books its costs and how small it is all move the figure.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import _rows

RECORD_TYPE = "kommune_production"
KINDS = ("case", "direct", "shared")
RESIDENTS = "residents"
NO_ACCOUNTS, NO_COUNT, NO_PAYOUT, PAYOUT_TOO_LARGE, NOTHING_SPENT, OTHER_YEAR = PROBLEMS = (
    "no_accounts", "no_count", "no_payout_figure", "payout_larger_than_spending", "nothing_spent", "count_of_another_year")


def load_services() -> list[dict[str, Any]]:
    services = []
    for row in _rows("service_production.csv"):
        for field in ("functions", "payout_functions", "count_cells"):
            row[field] = row[field].split("|") if row[field] else []
        row["count_cells"] = [":".join([*cell.split(":")[:2], *(";".join(sorted(part.split(";"))) for part in cell.split(":")[2:])]) for cell in row["count_cells"]]
        if row["kind"] not in KINDS:
            raise ValueError(f"{row['id']}: unknown kind {row['kind']}")
        if not set(row["payout_functions"]) <= set(row["functions"]):
            raise ValueError(f"{row['id']}: a payout is booked on one of the service's own functions")
        if bool(row["count_cells"]) == bool(row["no_count_nb"]):
            raise ValueError(f"{row['id']}: a service has a count, or says why not")
        if bool(row["payout_label_nb"]) != bool(row["payout_functions"] or row["payout_cell"]) or bool(row["count_cells"]) != bool(row["count_label_nb"] and row["unit_nb"]):
            raise ValueError(f"{row['id']}: a payout and a count each have words")
        services.append(row)
    functions = [f for s in services for f in s["functions"]]
    if len(set(functions)) != len(functions) or len({s["id"] for s in services}) != len(services):
        raise ValueError("service_production.csv has a service or a KOSTRA function twice")
    return services


def tables_of(service: Mapping[str, Any]) -> list[str]:
    cells = [c for c in [*service["count_cells"], service["payout_cell"]] if c and c != RESIDENTS]
    return ["ssb:table:12367", *sorted({f"ssb:table:{c.split(':')[0]}" for c in cells})]


def counts_of(record: Mapping[str, Any], users: Sequence[Mapping[str, Any]]) -> dict[str, tuple[Any, str]]:
    """Every count for the kommune by its key: those in the record, and those the connector already reads as users."""
    found = {key: (value, record["count_years"][key]) for key, value in record["counts"].items()}
    for row in users:
        ((year, value),) = row["years"].items()
        cell = ";".join(f"{n}={c}" for n, c in sorted(row["dimensions"].items()))
        found.setdefault(":".join([row["table"].rsplit(":", 1)[-1], row["contents_code"], *([cell] if cell else [])]), (value, year))
    return found


def lines(record: Mapping[str, Any], users: Sequence[Mapping[str, Any]] = (), residents: int | None = None, services: Sequence[Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """One line per service for one kommune."""
    counts, out = counts_of(record, users), []
    for service in services if services is not None else load_services():
        amounts = [record["amounts"].get(f) or {} for f in service["functions"]]
        known = any(a.get(part) is not None for a in amounts for part in ("own", "bought", "transfers"))

        def total(part: str, functions: Sequence[str] = service["functions"]) -> int:
            return sum((record["amounts"].get(f) or {}).get(part) or 0 for f in functions)

        spent = operations = total("own") + total("bought")
        payouts, wages, problem = None, total("wages"), None
        if not known:
            spent = operations = wages = None
            problem = NO_ACCOUNTS
        elif service["payout_cell"]:
            spent += total("transfers", service["payout_functions"])
            operations = spent
            paid, year = counts.get(service["payout_cell"], (None, None))
            if not service["payout_functions"]:
                wages = None   # the payout is booked as wages, so the wages of those who run the scheme cannot be told apart
            if paid is None or year != record["year"]:
                problem, operations = (NO_PAYOUT if operations else NOTHING_SPENT), (None if operations else 0)
            else:
                payouts = round(paid / 1000)
                problem, operations = (PAYOUT_TOO_LARGE, None) if payouts > spent else (None, spent - payouts)
        elif service["payout_functions"]:
            payouts = total("transfers", service["payout_functions"])
        count = None
        if service["count_cells"] == [RESIDENTS]:
            count = residents
        elif service["count_cells"]:
            found = [counts.get(cell, (None, None)) for cell in service["count_cells"]]
            if all(value is not None for value, _ in found):
                if {year for _, year in found} == {record["year"]}:
                    count = sum(value for value, _ in found)
                else:
                    problem = problem or OTHER_YEAR
        if problem is None and service["count_cells"]:
            problem = NOTHING_SPENT if operations is not None and operations <= 0 else NO_COUNT if not count else None
        out.append({"id": service["id"], "spent": spent, "operations": operations, "payouts": payouts, "wages": wages, "count": count,
                    "kroner_per_unit": round(operations * 1000 / count) if problem is None and count else None, "problem": problem})
    return out
