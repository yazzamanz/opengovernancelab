"""The rules of the fee for practical help at home, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/helse-og-omsorgstjenester-i-hjemmet.json``
can be run and give the answers its test cases state. It is no case handling system, and no lawyer has read it. Who gets
help, and how much, is a professional judgement and is not here.

Most help at home is free. Only practical help and training may cost something (R01, R02). The kommune sets its own prices
in steps by income; the regulation sets three limits on them: what the hour costs the kommune (R08), a monthly cap for
households under 2 G (R13), and that the person keeps enough to live on, which a person must judge (R17).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from fractions import Fraction
from math import ceil, floor
from typing import Any

from .build_basis import rate
from .care_home_fees import deadline

FREE = ("personal_care", "nursing", "supervision", "relief", "needed_alarm")   # R02, R03
PAID = ("cleaning", "shopping", "laundry", "cooking", "training", "personal_assistance_practical")   # R01


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _new_year(day: str) -> str:
    return f"{date.fromisoformat(day).year}-01-01"


def own_cost_per_hour(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Fraction:
    """R08: average hourly wage and social costs, with ten per cent for administration. Nothing for travel."""
    return (_exact(given["hourly_wage"]) + _exact(given["social_costs"])) * (1 + _exact(rate(basis, "administration_share", "")))


def paid_hours(given: Mapping[str, Any]) -> dict[str, Any]:
    """R01, R02, R07: the hours in a month that may cost something, rounded to the nearest half hour."""
    if any(v["task"] not in FREE + PAID for v in given["visits"]):
        return {"hours": None, "handled_by": "person"}
    minutes = sum(v["minutes"] for v in given["visits"] if v["task"] in PAID)
    return {"hours": ceil(Fraction(minutes, 30) - Fraction(1, 2)) / 2, "handled_by": "system"}   # V1: exactly between goes down


def household_income(given: Mapping[str, Any]) -> dict[str, Any]:
    """R09 to R11, R16: the taxable net income of those who count, with help benefit and without care benefit."""
    total: int | None = 0
    for m in given["members"]:
        counts = m["relation"] in ("recipient", "spouse", "cohabitant") or m["relation"] == "child" and m["under_18"] and given.get("help_for_child", False)
        if not counts or m.get("pays_for_long_stay"):
            continue
        if m["net_income"] is None or total is None:
            total = None
            continue
        total += m["net_income"] + m.get("help_benefit", 0) - m.get("care_benefit", 0)
    return {"income": total, "handled_by": "person" if total is None else "system"}


def monthly_fee(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R06, R08, R12 to R15: the hours at the kommune's price for the income step, under every limit that applies."""
    if given["income"] is None or given["hours"] is None:
        return {"per_month": None, "handled_by": "person"}
    g = _exact(rate(basis, "base_amount", _new_year(given["day"])))   # R12
    income, cost, hours = _exact(given["income"]), _exact(given["own_cost"]), _exact(given["hours"])
    step = next((s for s in given["steps"] if s.get("below_g") is None or income < _exact(s["below_g"]) * g), None)
    if step is None:
        return {"per_month": None, "handled_by": "person"}   # the kommune's table has a hole
    fee = _exact(step["per_hour"]) * hours if step.get("per_hour") is not None else _exact(step["subscription"]) if hours else Fraction(0)
    limits = [fee, cost * hours]   # R08, R15
    limits += [_exact(step["cap_month"])] if step.get("cap_month") is not None else []
    limits += [_exact(step["cap_year"]) / 12] if step.get("cap_year") is not None else []   # V3
    if income < _exact(rate(basis, "cap_limit_in_g", "")) * g:
        limits.append(_exact(rate(basis, "cap_under_two_g", given["day"])))   # R13
    return {"per_month": floor(min(limits)), "handled_by": "person" if given.get("says_too_little_left") else "system"}   # R17


def alarm(given: Mapping[str, Any]) -> dict[str, Any]:
    """R03, R04: an alarm that covers a need is free, installation too. One given as a service may cost what it costs the kommune."""
    if given["need_assessed"] is None:
        return {"may_charge": None, "at_most": None, "handled_by": "person"}
    free = given["need_assessed"] or not given["can_be_declined"]
    return {"may_charge": not free, "at_most": 0 if free else given["own_cost"], "handled_by": "system"}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """Who pays (R05), and when the sum is made again (R19, R20)."""
    if given["what"] == "help_is_given":   # R05
        return {"payer": "parents" if given["because_of_child_under_18"] else "recipient"}
    if given["what"] == "has_savings":   # R18
        return {"savings_count": False}
    return {"goes_to": {"new_year": "system", "income_changes": "person"}[given["what"]]}   # R20, R19


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "fee":
        return monthly_fee(basis, given)
    if kind == "hours":
        return paid_hours(given)
    if kind == "income":
        return household_income(given)
    if kind == "own_cost":
        return {"per_hour": round(float(own_cost_per_hour(basis, given)), 2)}
    if kind == "alarm":
        return alarm(given)
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    if kind == "event":
        return event(given)
    raise ValueError(f"{test['id']}: no rule for {kind}")
