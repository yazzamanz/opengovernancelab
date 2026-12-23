"""The rules of "Redusert foreldrebetaling og gratis kjernetid i barnehage", as code (issue #191).

A reference that shows the draft rules in ``data/build_basis/redusert-foreldrebetaling-i-barnehage.json`` can be run and
give the answers its test cases state; four of those answers are Utdanningsdirektoratet's own. It is no
case handling system, it decides nothing, and no lawyer has read it. The rates come from the file, with their dates.

The order is the regulation's: six per cent of the income (R05), then siblings (R06), then the free core hours (R07).
Where a person must judge, the answer says ``person`` and why, with the figure that follows if the claim is accepted.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from fractions import Fraction
from typing import Any

from .build_basis import rate

ZONES = {"standard": "max_price_month", "least_central": "max_price_month_least_central", "action_zone": "max_price_month_action_zone"}


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def monthly_fees(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """What a household pays per child and month, and whether a system may decide it.

    ``given["children"]`` are the children of the household who live there for good and have a place in the same kommune, the eldest
    first: ``turns`` is the age the child reaches in the year the kindergarten year starts, ``hours`` the hours agreed
    per week, ``price`` the kindergarten's own price when it is lower than the maximum.
    """
    day = given["starts"]
    months = int(rate(basis, "months_paid", day))
    prices = [_exact(p) for p in given.get("max_prices") or [rate(basis, ZONES[given["zone"]], day)] * months]
    limit = given["core_limit"] if "core_limit" in given else rate(basis, "core_hours_income_limit", day)
    full, free = _exact(rate(basis, "full_week_in_calculation", day)), _exact(rate(basis, "core_hours_week", day))
    reasons = []
    income = given["income"]
    if income is None:
        reasons.append("R10")
    if given.get("income_after_lasting_drop") is not None:
        reasons.append("R09")
        income = given["income_after_lasting_drop"]
    fees: list[float | None] = []
    for number, child in enumerate(given["children"]):
        if income is None:
            fees.append(None)
            continue
        # R05: the year's price is compared with six per cent of the year's income, and both are spread over the months paid.
        price = min(sum(prices), _exact(child["price"]) * months) if child.get("price") is not None else sum(prices)
        fee = min(price, _exact(income) * _exact(rate(basis, "income_share", day))) / months
        fee *= [Fraction(1), _exact(rate(basis, "second_child_share", day)), _exact(rate(basis, "third_child_share", day))][min(number, 2)]   # R06
        core = child["turns"] >= 2 and income < limit   # R07: "lavere enn" the limit, so an income on the limit gives nothing
        if child["hours"] < 41:   # R08: a part-time place
            if core and child["hours"] <= free:
                fee = Fraction(0)
            elif fee:
                reasons.append("R08")
                fees.append(None)
                continue
        elif core:
            fee *= (full - free) / full
        fees.append(round(float(fee), 2))
    return {"per_month": fees, "handled_by": "person" if reasons else "system", "because": sorted(set(reasons))}


def period(applied: str, year_starts: str) -> dict[str, str]:
    """R11: the days a decision covers. On 1 August itself the regulation says nothing; the draft lets the decision apply from that day (C4)."""
    start, asked = date.fromisoformat(year_starts), date.fromisoformat(applied)
    first = start if asked <= start else date(asked.year + asked.month // 12, asked.month % 12 + 1, 1)
    end = date(start.year + 1, 7, 31)
    if first > end:
        raise ValueError(f"{applied} is too late for the year that starts {year_starts}")
    return {"from": first.isoformat(), "to": end.isoformat()}


def in_household(given: Mapping[str, Any]) -> bool:
    """R02: whether the income of the person the applicant lives with counts."""
    if given["relation"] in ("spouse", "registered_partner"):
        return True
    return given["relation"] == "cohabitant" and (given["common_child"] or given["months_of_last_18"] >= 12)


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given = test["given"]
    if test["kind"] == "fee":
        found = monthly_fees(basis, given)
        return {"per_month": found["per_month"], "handled_by": found["handled_by"]}
    if test["kind"] == "period":
        return period(given["applied"], given["year_starts"])
    return {"counts": in_household(given)}
