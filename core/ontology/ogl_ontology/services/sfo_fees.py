"""The rules of "Redusert foreldrebetaling i skolefritidsordningen", as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/redusert-foreldrebetaling-i-sfo.json`` can
be run and give the answers its test cases state. It is no case handling system, and no lawyer has read it.

Household, income, period and deadlines are the kindergarten's (``fees.py``). The price is not: SFO has no national maximum,
so the kommune's own prices come with the case. The order is six per cent of the income (R05), then the kommune's own
sibling discount (R06), then the twelve free hours (R07), as Utdanningsdirektoratet's rundskriv says.
"""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from math import floor
from typing import Any

from .build_basis import rate
from .fees import deadline, household_income, in_household, period

LAST_GRADE_SPECIAL_NEEDS = 7


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _fee(basis: Mapping[str, Any], child: Mapping[str, Any], income: float, share: Fraction, own: list[float]) -> list[int] | None:
    """What one child costs per month in each price period, in whole kroner; None when the kommune's price is missing."""
    prices, free_hours = child["prices"], child["grade"] <= rate(basis, "last_grade_free_hours", "")
    if any(p.get("full") is None or free_hours and p.get("after_free_hours") is None for p in prices):
        return None
    year = sum(_exact(p["full"]) * p["months"] for p in prices)
    limit = _exact(income) * _exact(rate(basis, "income_share", ""))
    fees = []
    for p in prices:
        full = _exact(p["full"])
        fee = min(full, limit / int(rate(basis, "months_paid", ""))) if year > limit else full   # R05, V3
        left = _exact(p["after_free_hours"]) / full if free_hours and full else Fraction(1)   # R06, V2
        fees.append(floor(min([fee * share * left, *map(_exact, own)])))   # R20, V1
    return fees


def _is_free(child: Mapping[str, Any], last: float, free_hours: float, own: list[float]) -> bool:
    """Whether the place costs nothing whatever the income is: beyond doubt (R14)."""
    if child["grade"] > last:
        return bool(child.get("special_needs")) and child["grade"] <= LAST_GRADE_SPECIAL_NEEDS   # R08
    return 0 in own or child["grade"] <= free_hours and all(p.get("after_free_hours") == 0 for p in child["prices"])


def monthly_fees(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    children, last, free_hours = given["children"], rate(basis, "last_grade_income", ""), rate(basis, "last_grade_free_hours", "")
    shares = [_exact(s) for s in given.get("sibling_shares", [1])]
    income, lower, reasons = given["income"] or None, given.get("income_after_lasting_drop"), []
    drop = lower is not None and (income is None or lower < income)
    fees: list[list[int] | None] = [None] * len(children)
    for place, number in enumerate(sorted(range(len(children)), key=lambda n: -children[n]["grade"])):   # every child in SFO has a place in the row (V13)
        child = children[number]
        own = [s["price"] for s in given.get("local_schemes", []) if child["grade"] in s["grades"]   # R20: the kommune's own scheme
               and (s.get("income_below") is None or income is not None and (lower if drop else income) < s["income_below"])]
        always = [s["price"] for s in given.get("local_schemes", []) if child["grade"] in s["grades"] and s.get("income_below") is None]
        if _is_free(child, last, free_hours, always):
            fees[number] = [0] * len(child["prices"])
        elif child["grade"] > last:
            reasons.append("R08")
        else:
            reasons += ["R11"] * (income is None) + ["R10"] * drop
            if income is not None or drop:
                fees[number] = _fee(basis, child, lower if drop else income, shares[min(place, len(shares) - 1)], own)
                reasons += ["R07"] * (fees[number] is None)
    return {"per_month": fees, "handled_by": "person" if reasons else "system", "because": sorted(set(reasons))}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """Who takes a case that comes in, and what a new school year means (R01, R03, R14)."""
    if given["what"] == "new_year":   # R14
        return {"new_decision": given["application_still_holds"], "new_application": not given["application_still_holds"]}
    if given["what"] == "price_with_food":   # R16
        return {"price_used": given["price"] - given["food"]}
    if given["private_school"]:
        return {"goes_to": "nobody"}   # R01: the state pays these schools itself
    return {"goes_to": "system" if given["same_home"] else "person"}   # R03, V9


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
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    if kind == "event":
        return event(given)
    raise ValueError(f"{test['id']}: no rule for {kind}")
