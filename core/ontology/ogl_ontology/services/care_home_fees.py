"""The rules of the fee for a place in a care home, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/plass-i-sykehjem.json`` can be run and
give the answers its test cases state. It is no case handling system, and no lawyer has read it. It says nothing about who
gets a place: that is a professional judgement, and nothing here touches it.

The order is the regulation's: what counts as income (R06), less tax and interest (R07), less what is set aside for the
family at home (R08 to R10), then the free amount, 75 and 85 per cent (R12, R13), and at last the two limits: what the
resident keeps (R14) and what the stay costs (R15).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction
from math import floor
from typing import Any

from .build_basis import rate
from .fees import _day_off, _month
from .fees import deadline as first_deadline

COUNTED = ("national_insurance", "other_pension", "work", "business", "rent", "interest", "dividend")   # R06
NOT_COUNTED = ("sale_gain", "child_benefit", "basic_benefit", "compensation_yield")   # Helsedirektoratet and Oslo say so
FOUR_WEEKS = 4


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _a_month_after(day: date) -> date:
    following = _month(day, 1)
    last = (_month(day, 2) - timedelta(days=1)).day
    return following.replace(day=min(day.day, last))


def long_stay_fee(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """What a resident pays in a year and in a month, with the rates of ``day``. ``income`` is after tax and interest."""
    if given["income"] is None:
        return {"per_year": None, "per_month": None, "handled_by": "person"}   # R16
    r = lambda name: _exact(rate(basis, name, given["day"]))   # noqa: E731
    g, months_double = r("base_amount"), given.get("months_in_double_room", 0)
    free = (r("free_amount") * (12 - months_double) + r("free_amount_double_room") * months_double) / 12   # R12, V3
    left = max(Fraction(0), _exact(given["income"]) - _exact(given.get("deduction", 0)))
    fee = r("share_below") * max(Fraction(0), min(left, g) - free) + r("share_above") * max(Fraction(0), left - g)   # R13
    keeps = r("share_kept") * g + r("share_below") * free   # R14, V1
    fee = min(fee, max(Fraction(0), left - keeps))
    if given.get("real_cost") is not None:
        fee = min(fee, _exact(given["real_cost"]))   # R15
    return {"per_year": floor(fee), "per_month": floor(fee / 12), "handled_by": "person" if given.get("special_law_pension") else "system"}   # R24, V2


def short_stay_fee(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R02, R05: a rate for each day until 60 days in the calendar year; the days after that follow the income."""
    if given.get("purpose") in ("relief", "emergency"):   # R01
        return {"amount": 0, "days_by_rate": 0, "days_by_income": 0}
    name = "day_or_night_rate" if given.get("part_of_day") else "short_stay_rate"
    day, used, amount, by_rate, by_income = date.fromisoformat(given["from"]), given.get("days_before_this_year", 0), Fraction(0), 0, 0
    for number in range(given["days"]):
        today = day + timedelta(days=number)
        if number and (today.month, today.day) == (1, 1):
            used = 0
        if used < rate(basis, "days_before_income_fee", today.isoformat()):
            amount += _exact(rate(basis, name, today.isoformat()))
            by_rate += 1
        else:
            by_income += 1
        used += 1
    return {"amount": int(amount), "days_by_rate": by_rate, "days_by_income": by_income}


def first_day_of_payment(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, str]:
    """R04: a month after moving in. A stay the resident comes straight from counts, and 60 days this year end the free month."""
    moved = date.fromisoformat(given["moved_in"])
    if given.get("days_before_this_year", 0) >= rate(basis, "days_before_income_fee", given["moved_in"]):
        return {"from": moved.isoformat()}
    began = date.fromisoformat(given.get("straight_from_institution_since") or given["moved_in"])
    return {"from": max(moved, _a_month_after(began)).isoformat()}


def counted_income(given: Mapping[str, Any]) -> dict[str, Any]:
    """R06, R07: the year's income that counts, less tax and the resident's own interest on debt."""
    kinds = [s["kind"] for s in given["incomes"]]
    if any(k not in COUNTED + NOT_COUNTED for k in kinds) or any(s["amount"] is None for s in given["incomes"]) or given["tax"] is None:
        return {"income": None, "handled_by": "person"}
    total = sum(s["amount"] for s in given["incomes"] if s["kind"] in COUNTED)
    return {"income": max(0, total - given["tax"] - given["debt_interest"]), "handled_by": "system"}


def _for_spouse(basis: Mapping[str, Any], spouse: Mapping[str, Any], given: Mapping[str, Any]) -> tuple[Fraction | None, bool]:
    """R08: the least that is set aside for a spouse at home, and whether a person must look."""
    own = _exact(spouse.get("work_income", 0)) + _exact(spouse.get("national_insurance_pension", 0))
    if spouse["situation"] == "old_age_pension" and spouse["born"] < 1963:   # the thought survivor's pension is Nav's sum to work out
        thought = spouse.get("thought_survivor_pension")
        return (None, True) if thought is None else (max(Fraction(0), _exact(thought) - own), False)
    if spouse["situation"] != "no_pension":   # public AFP, disability benefit, old age pension born 1963 or later: nothing, but see R11
        return Fraction(0), True
    moved, day = date.fromisoformat(given["moved_in"]), date.fromisoformat(given["day"])
    to_67 = spouse["born"] <= 1963 and spouse.get("low_income_last_five_years", False)
    if day.year - spouse["born"] >= 67 or not to_67 and day >= date(moved.year + 3, moved.month, 1):   # V6
        return Fraction(0), True
    return max(Fraction(0), _exact(rate(basis, "survivor_share", given["day"])) * _exact(rate(basis, "base_amount", given["day"])) - own), False


def family_deduction(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R08 to R10: the least deduction, taken after tax. The kommune may give more (R11)."""
    parts, person = [], False
    if given.get("cohabitant"):   # R22
        person = True
    if given.get("spouse"):
        found, person = _for_spouse(basis, given["spouse"], given)
        parts.append(found)
    for child in given.get("children", []):   # R09
        age = date.fromisoformat(given["day"]).year - child["born"]
        if age < 18 or age < 20 and child.get("supported"):
            parts.append(_exact(rate(basis, "child_survivor_share", given["day"])) * _exact(rate(basis, "base_amount", given["day"])))
        elif child.get("supported"):
            person = True
    if parts:
        parts.append(_exact(rate(basis, "share_other_pensions", given["day"])) * _exact(given.get("other_pensions", 0)))   # R10
    total = None if None in parts else floor(sum(parts, Fraction(0)))
    return {"deduction": total, "handled_by": "person" if person else "system"}


def settlement(given: Mapping[str, Any]) -> dict[str, Any]:
    """R19: what was paid against what should have been paid."""
    gap = given["should_have_paid"] - given["paid"]
    return {"difference": abs(gap), "owed_by": "nobody" if not gap else "resident" if gap > 0 else "kommune"}


def deadline(what: str, start: str) -> dict[str, str]:
    """R17: four weeks to complain, moved past days off. R26: a month for a first answer."""
    if what == "interim_reply":   # a month, and it does not move
        return first_deadline(what, start)
    if what != "complaint":
        raise ValueError(f"no deadline for {what}")
    day = date.fromisoformat(start) + timedelta(weeks=FOUR_WEEKS)
    while _day_off(day):
        day += timedelta(days=1)
    return {"by": day.isoformat()}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """What happens around the sum itself: told in time (R03), new sums (R18), a child who lives there (R23)."""
    if given["what"] == "agreed_to_move_in":   # R03
        return {"told_in_time": given["told"] is not None and given["told"] <= given["agreed"]}
    if given["what"] == "child_lives_there":   # R23
        return {"counts": ["own_income"] if given["has_own_income"] else [], "pays": given["has_own_income"]}
    if given["what"] == "collect_the_fee":   # R20
        return {"from_nav": min(given["fee"], given["benefit"]), "invoice": max(0, given["fee"] - given["benefit"])}
    if given["what"] == "local_rate":   # R21
        return {"rate": min(given["local"], given["highest"])}
    return {"goes_to": "person" if given["what"] == "income_changes" else "system", "calculate_again": True}   # R18


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "long_stay":
        return long_stay_fee(basis, given)
    if kind == "short_stay":
        return short_stay_fee(basis, given)
    if kind == "first_payment":
        return first_day_of_payment(basis, given)
    if kind == "income":
        return counted_income(given)
    if kind == "deduction":
        return family_deduction(basis, given)
    if kind == "settlement":
        return settlement(given)
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    if kind == "event":
        return event(given)
    raise ValueError(f"{test['id']}: no rule for {kind}")
