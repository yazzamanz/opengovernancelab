"""The rules of "Redusert foreldrebetaling og gratis kjernetid i barnehage", as code (issue #191).

A reference that shows the draft rules in ``data/build_basis/redusert-foreldrebetaling-i-barnehage.json`` can be run and
give the answers its test cases state; five of those answers are Utdanningsdirektoratet's own. It is no
case handling system, it decides nothing, and no lawyer has read it. The rates come from the file, with their dates.

The order is the regulation's: six per cent of the income (R05), then siblings (R06), then the free core hours (R07).
Where a person must judge, the answer says ``person`` and why, with the figure that follows if the claim is accepted.
Where the sources are silent, the code follows the choices the draft states (V1 to V16).
"""

from __future__ import annotations

from collections.abc import Mapping
from calendar import monthrange
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .build_basis import rate

ZONES = {"standard": "max_price_month", "least_central": "max_price_month_least_central", "action_zone": "max_price_month_action_zone"}


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _month(start: date, number: int) -> date:
    return date(start.year + (start.month - 1 + number) // 12, (start.month - 1 + number) % 12 + 1, 1)


def monthly_fees(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """What a household pays per child and month, and whether a system may decide it.

    ``given["children"]`` are one group of siblings who live there for good and have a place in the same kommune, in any
    order: ``turns`` is the age the child reaches in the year the kindergarten year starts, ``hours`` the hours agreed per
    week, ``price`` the kindergarten's own price when it is not the maximum, ``postponed_start`` whether school is put off.
    """
    day, children = given["starts"], given["children"]
    months = int(rate(basis, "months_paid", day))
    prices = [_exact(rate(basis, ZONES[given["zone"]], _month(date.fromisoformat(day), n).isoformat())) for n in range(months)]
    full, free = _exact(rate(basis, "full_week_in_calculation", day)), _exact(rate(basis, "core_hours_week", day))
    shares = [Fraction(1), _exact(rate(basis, "second_child_share", day)), _exact(rate(basis, "third_child_share", day))]
    if not any(prices):   # the place is free whatever the income is: beyond doubt (R14)
        return {"per_month": [0.0] * len(children), "handled_by": "system", "because": []}
    if any(c["turns"] >= 6 and not c.get("postponed_start") for c in children):   # R07: at school, or not? It moves every sibling's place
        return {"per_month": [None] * len(children), "handled_by": "person", "because": ["R07"]}
    reasons = []
    income, lower = given["income"], given.get("income_after_lasting_drop")
    if not income:   # R10: missing, or a zero that need not be a zero
        reasons.append("R10")
        income = None
    if lower is not None and (income is None or lower < income):   # R09: only an income that is lower is a drop
        reasons.append("R09")
        income = lower
    fees: list[float | None] = [None] * len(children)
    eldest_first = sorted(range(len(children)), key=lambda n: -children[n]["turns"])   # R06
    for place, number in enumerate(eldest_first if income is not None else []):
        child = children[number]
        # R05: the year's price is compared with six per cent of the year's income, and both are spread over the months paid.
        year = sum(min(p, _exact(child["price"])) if child.get("price") is not None else p for p in prices)
        fee = min(year, _exact(income) * _exact(rate(basis, "income_share", day))) / months * shares[min(place, 2)]
        core = child["turns"] >= 2 and fee > 0 and income < rate(basis, "core_hours_income_limit", day)   # R07: an income on the limit gives nothing
        if child["hours"] < 41 and fee:   # a part-time place
            if not (core and child["hours"] <= free):
                reasons.append("R21")
                continue
            fee = Fraction(0)   # R08
        elif core:
            fee *= (full - free) / full
        fees[number] = round(float(fee), 2)   # V1
    return {"per_month": fees, "handled_by": "person" if reasons else "system", "because": sorted(set(reasons))}


def period(applied: str, year_starts: str) -> dict[str, str]:
    """R11: the days a decision covers. On 1 August itself, in any year, the regulation says nothing (V3). It lasts to the first 31 July after that, so with no whole month left it is the next year, and an application long after the chosen year is for the year it came in."""
    start, asked = date.fromisoformat(year_starts), date.fromisoformat(applied)
    first = start if asked < start else asked if (asked.month, asked.day) == (8, 1) else _month(asked, 1)
    return {"from": first.isoformat(), "to": date(first.year + (first.month > 7), 7, 31).isoformat()}


def in_household(given: Mapping[str, Any]) -> bool:
    """R02: whether the income of the person counts."""
    if given["relation"] in ("applicant", "spouse", "registered_partner"):
        return True
    return given["relation"] == "cohabitant" and (given["common_child"] or given["months_of_last_18"] >= 12)


def household_income(members: list[Mapping[str, Any]]) -> dict[str, Any]:
    """R04: the income of everyone who counts. One figure that is missing leaves no sum (R10)."""
    figures = [m[k] for m in members if in_household(m) for k in ("personal_income", "capital_income")]
    total = None if None in figures else sum(figures)
    return {"income": total, "handled_by": "system" if total else "person"}


def _day_off(day: date) -> bool:
    """A Saturday, a Sunday or a public holiday (domstolloven § 149). Easter by the anonymous Gregorian method."""
    a, b, c = day.year % 19, day.year // 100, day.year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = h + k - 7 * ((a + 11 * h + 22 * k) // 451) + 114
    easter = date(day.year, m // 31, m % 31 + 1)
    return day.weekday() >= 5 or (day - easter).days in (-3, -2, 1, 39, 50) or (day.month, day.day) in ((1, 1), (5, 1), (5, 17), (12, 25), (12, 26))


def deadline(what: str, start: str) -> dict[str, str]:
    """R19 and R20: a month for a first answer, three weeks for a complaint, moved past days off (forvaltningsloven § 30)."""
    day = date.fromisoformat(start)
    if what == "complaint":
        day += timedelta(weeks=3)
        while _day_off(day):
            day += timedelta(days=1)
        return {"by": day.isoformat()}
    following = _month(day, 1)
    return {"by": following.replace(day=min(day.day, monthrange(following.year, following.month)[1])).isoformat()}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """Who takes a case that comes in, and what a change means for a decision that is there (R01, R03, R13, R15)."""
    if given["what"] == "application":
        if not given["child_registered_here"]:
            return {"goes_to": "other_kommune"}   # R01
        return {"goes_to": "system" if given["same_home"] else "person"}   # R03, V13
    if given["what"] == "new_year":   # R13
        return {"new_decision": given["application_still_holds"], "new_application": not given["application_still_holds"]}
    return {"new_decision": {"income_rises": False, "max_price_changes": False}[given["what"]]}   # R15


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "fee":
        found = monthly_fees(basis, given)
        return {"per_month": found["per_month"], "handled_by": found["handled_by"]}
    if kind == "period":
        return period(given["applied"], given["year_starts"])
    if kind == "household":
        return {"counts": in_household(given)}
    if kind == "income":
        return household_income(given["members"])
    if kind == "settlement":   # R16
        return {"kommune_covers": round(min(given["price"], given["zone_max"]) - given["family_pays"], 2)}
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    if kind == "event":
        return event(given)
    raise ValueError(f"{test['id']}: no rule for {kind}")
