"""The rules around a licence to serve alcohol, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/skjenkebevilling.json`` can be run and
give the answers its test cases state. It is no case handling system, and no lawyer has read it.

This service differs from the ones about payment. Whether a place gets a licence is the kommune's judgement (R11), so no
function here says yes or no. What can be computed is what surrounds the judgement: whether the application is complete,
whom the kommune must hear, how long a licence lasts, when alcohol may be served, the fee, and the penalty points.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction
from math import floor
from typing import Any

from .build_basis import rate
from .fees import _day_off

GROUPS = ("1", "2", "3")
ONE_TIME = ("single_event", "ambulatory")   # R33
POINTS = {   # R27
    "served_under_18": 8, "did_not_assist": 8, "unsound_operation": 8, "hindered_control": 8,
    "served_intoxicated": 4, "outside_hours": 4, "spirits_to_18_or_19": 4, "server_too_young": 4,
    "intoxicated_person_inside": 2, "internal_control": 2, "sales_report_late": 2, "fee_late": 2, "manager_missing": 2,
    "repeated_drug_sales": 2, "repeated_discrimination": 2,
    "no_alcohol_free_choice": 1, "serving_size": 1, "brought_own_alcohol": 1, "taken_outside": 1, "licence_condition": 1,
    "advertising": 1, "other": 1,
}
DAY = 24 * 60
FIRST, LAST = 6 * 60, DAY + 3 * 60   # R16: the serving day runs from 06:00 to 03:00 the next day
EARLIEST = {"1": FIRST, "2": FIRST, "3": 13 * 60}
NORMAL = {"1": ("08:00", "01:00"), "2": ("08:00", "01:00"), "3": ("13:00", "24:00")}


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month."""
    month = day.month - 1 + count
    first = date(day.year + month // 12, month % 12 + 1, 1)
    following = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return first.replace(day=min(day.day, (following - timedelta(days=1)).day))


def _minutes(clock: str) -> int:
    """Minutes since midnight at the start of the serving day: 01:00 comes after 23:00."""
    hour, minute = (int(part) for part in clock.split(":"))
    total = hour * 60 + minute
    return total + DAY if total < FIRST else total


def _clock(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


# --- before the decision ------------------------------------------------------------------------------------------------

def missing_from_application(given: Mapping[str, Any]) -> dict[str, Any]:
    """R10: what must be there before the four months start to run."""
    needed = ["business", "premises", "groups", "area_drawing", "right_to_premises", "owners", "manager"]
    if given["licence"] in ONE_TIME:
        needed = ["business", "premises", "groups", "manager", "event"]
    else:
        needed += ["knowledge_test_manager"]
        if not given.get("deputy_exemption"):
            needed += ["deputy", "knowledge_test_deputy"]
        if given.get("outdoor"):
            needed += ["outdoor_permission"]
        if given.get("needs_serving_licence"):   # R04
            needed += ["general_manager", "establisher_test"]
    missing = [name for name in needed if name not in given["has"]]
    return {"complete": not missing, "missing": missing}


def missing_statements(given: Mapping[str, Any]) -> dict[str, Any]:
    """R05: the kommune must hear these before it decides. The directorate asks for none before an ambulatory licence."""
    if given.get("licence") == "ambulatory":
        return {"missing": [], "may_be_decided": True}
    needed = ["social_services", "police"] + (["military"] if given.get("military_training_area") else [])
    missing = [body for body in needed if body not in given["received"]]
    return {"missing": missing, "may_be_decided": not missing}


def person_meets_requirements(given: Mapping[str, Any]) -> dict[str, Any]:
    """R08, R09: the manager or the deputy. Whether a breach of the law counts against someone is for a person to judge."""
    missing = []
    if given["age"] < 20:
        missing.append("age")   # V2
    if not given["works_there"]:
        missing.append("works_there")
    if given["role"] == "manager" and not given["directs_the_serving"]:
        missing.append("directs_the_serving")
    if given["licence"] not in ONE_TIME and not given["passed_test"]:
        missing.append("passed_test")
    return {"missing": missing, "handled_by": "system" if given["remarks"] is False else "person"}


# --- how long a licence lasts -------------------------------------------------------------------------------------------

def last_day(given: Mapping[str, Any]) -> dict[str, Any]:
    """R14: up to four years, and no later than 30 September the year after a new council takes its seat."""
    start = date.fromisoformat(given["from"])
    year = start.year + (0 - start.year) % 4   # councils take their seats in 2023, 2027 and so on
    end = date(year, 9, 30)
    if start > end:
        end = date(year + 4, 9, 30)
    return {"latest_end": min(end, _months(start, 48) - timedelta(days=1)).isoformat()}


def during_renewal(given: Mapping[str, Any]) -> dict[str, Any]:
    """R15: an old licence lives on while the kommune handles an application that came in time."""
    end = date.fromisoformat(given["period_ends"])
    if given["applied"] is None or date.fromisoformat(given["applied"]) > end:
        return {"valid_to": end.isoformat()}
    latest = _months(end + timedelta(days=1), 3) - timedelta(days=2)   # V4: 30 December, as the directorate says
    if given["decided"] is None:
        return {"valid_to": latest.isoformat()}
    decided = date.fromisoformat(given["decided"])
    if decided <= end:
        return {"valid_to": end.isoformat()}
    return {"valid_to": min(latest, _months(decided.replace(day=1), 1) - timedelta(days=1)).isoformat()}


def after_change_of_owner(given: Mapping[str, Any]) -> dict[str, Any]:
    """R21: how long the business may go on with the old licence."""
    day = date.fromisoformat(given["on"])
    if given["event"] == "bankruptcy" or not given["told_kommune"]:
        return {"may_serve_to": None}
    if given["event"] == "death":
        return {"may_serve_to": _months(day, 3).isoformat()}
    applied = given["applied"] and date.fromisoformat(given["applied"])
    if not applied or applied > day + timedelta(days=30):
        return {"may_serve_to": None}
    return {"may_serve_to": _months(day, 4 if given.get("extra_month_given") else 3).isoformat()}


# --- when alcohol may be served -----------------------------------------------------------------------------------------

def serving_hours(given: Mapping[str, Any]) -> dict[str, Any]:
    """R16, R17: the hours for one group, and whether the kommune's own hours are within the law."""
    group, local = given["group"], given["local"] or {}
    opens, closes = local.get(group) or NORMAL[group]
    start, end = _minutes(opens), _minutes(closes)
    legal = EARLIEST[group] <= start < end <= LAST
    if group == "3":
        legal = legal and end <= min(_minutes((local.get(g) or NORMAL[g])[1]) for g in ("1", "2"))
    return {"within_the_law": legal, "drink_up_by": _clock(end + 30) if legal else None}


def may_serve(given: Mapping[str, Any]) -> dict[str, Any]:
    """R16, R17: may this group be served at this time? The hour it closes is too late (V5)."""
    if given.get("overnight_guest") and given["group"] != "3":
        return {"allowed": True}
    if not serving_hours(given)["within_the_law"]:
        return {"allowed": False}
    opens, closes = (given["local"] or {}).get(given["group"]) or NORMAL[given["group"]]
    return {"allowed": _minutes(opens) <= _minutes(given["time"]) < _minutes(closes)}


# --- the fee ------------------------------------------------------------------------------------------------------------

def yearly_fee(basis: Mapping[str, Any], day: str, litres: Mapping[str, float]) -> int:
    """R18, R19: litres in each group times the rate, and never under the minimum."""
    fee = sum((_exact(litres.get(g, 0)) * _exact(rate(basis, f"fee_group_{g}", day)) for g in GROUPS), Fraction(0))
    return max(floor(fee), int(rate(basis, "fee_minimum", day)))   # V6


def _unknown(litres: Mapping[str, Any] | None) -> bool:
    """V7: a report that is missing, or has a figure missing."""
    return litres is None or None in litres.values()


def fee(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    handled_by = "person" if given.get("asks_for_lower") else "system"   # R19
    if given["licence"] == "ambulatory":
        if given["local_fee"] is None:
            return {"fee": None, "handled_by": "person"}
        return {"fee": min(given["local_fee"], int(rate(basis, "fee_ambulatory", given["day"]))), "handled_by": handled_by}
    if _unknown(given["litres"]):
        return {"fee": None, "handled_by": "person"}   # R20, V7
    return {"fee": yearly_fee(basis, given["day"], given["litres"]), "handled_by": handled_by}


def settlement(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R20: what is left to pay (or to pay back, below zero) once the year's real turnover is known."""
    if not given["kommune_settles"]:
        return {"to_pay": 0}
    if _unknown(given["sold"]) or _unknown(given["expected"]):
        return {"to_pay": None}
    return {"to_pay": yearly_fee(basis, given["day"], given["sold"]) - yearly_fee(basis, given["day"], given["expected"])}


# --- after the decision -------------------------------------------------------------------------------------------------

def controls(given: Mapping[str, Any]) -> dict[str, Any]:
    """R25: every place once a year, and three times as many controls as places."""
    done = given["controls_per_place"]
    unseen = sum(1 for count in done if count == 0)
    return {"places_without_control": unseen, "controls_left": max(unseen, 3 * len(done) - sum(done), 0)}


def withdrawal_days(points: int) -> int:
    """R28: the directorate's table. V9: past 24 points the table starts again."""
    if points < 12:
        return 0
    weeks, rest = divmod(points, 12)
    return 7 * weeks + (rest // 2 + 1 if rest else 0)


def _counted_already(control: Mapping[str, Any]) -> set[str]:
    """R27: the breaches unsound operation rests on, when points are given for unsound operation."""
    return set(control.get("part_of_unsound_operation", [])) if "unsound_operation" in control["breaches"] else set()


def penalty_points(given: Mapping[str, Any]) -> dict[str, Any]:
    """R27, R28: the points of each control, those of the last two years, and how long the licence is withdrawn."""
    if given["licence"] in ONE_TIME:
        return {"points": [0] * len(given["controls"]), "in_two_years": 0, "withdrawn_days": 0}   # R33
    seen = sorted(given["controls"], key=lambda control: control["on"])
    points = [sum(POINTS[breach] for breach in set(control["breaches"]) - _counted_already(control)) for control in seen]
    with_breach = [control for control in seen if control["breaches"]]
    if not with_breach:
        return {"points": points, "in_two_years": 0, "withdrawn_days": 0}
    after = _months(date.fromisoformat(with_breach[-1]["on"]), -24)   # V8: a breach exactly two years earlier is out
    total = sum(p for p, control in zip(points, seen, strict=True)
                if date.fromisoformat(control["on"]) > after
                and control["on"] >= (given.get("transferred_on") or "")
                and control["on"] > (given.get("last_breach_in_earlier_withdrawal") or ""))
    return {"points": points, "in_two_years": total, "withdrawn_days": withdrawal_days(total)}


def deadline(what: str, start: str) -> dict[str, Any]:
    """The last day of a deadline. Only the deadline to complain moves past days off (R32, V10)."""
    day = date.fromisoformat(start)
    ends = {
        "decide_serving_alcohol": _months(day, 4),   # R22
        "decide_serving_food": day + timedelta(days=60),   # R23
        "hold_knowledge_test": _months(day, 2),   # R09
        "send_control_report": day + timedelta(weeks=1),   # R26
        "answer_control_report": day + timedelta(weeks=2),   # R26
        "apply_after_change_of_owner": day + timedelta(days=30),   # R21
        "carry_out_withdrawal": day + timedelta(weeks=4),   # R30
        "complain": day + timedelta(weeks=3),   # R32
    }[what]
    while what == "complain" and _day_off(ends):
        ends += timedelta(days=1)
    return {"by": ends.isoformat()}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """Changes and special cases around a licence, each with the rule it follows."""
    what = given["what"]
    if what == "asks_for_the_licence":   # R01
        return {"allowed": given["runs_it_at_own_risk"]}
    if what == "asks_for_groups":   # R02
        return {"allowed": given["groups"] in ([1], [1, 2], [1, 2, 3])}
    if what in ("larger_premises", "new_outdoor_area", "new_type_of_business"):   # R03
        return {"new_decision": True}
    if what == "new_manager":   # R37
        return {"needs_approval": True, "new_licence": False}
    if what == "second_company_same_premises":   # R03
        return {"allowed": not given["hours_overlap"]}
    if what == "licence_decided":   # R24
        return {"in_the_register": given["licence"] not in ONE_TIME}
    if what == "goes_on_without_application":   # R38
        return {"allowed": given["council_reviewed_policy"] and (given["written_criteria"] or not given.get("only_some_places", True)) and given["decided_before_end"]}
    if what == "asks_to_make_or_import":   # R39
        return {"goes_to": "nobody" if given["licence"] != "ordinary" or given["groups"] == [2] else "person"}
    if what in ("unused_for_a_year", "owner_breaks_conduct_rules", "many_applicants_few_places"):   # R31, R12
        return {"goes_to": "person"}
    if what == "clocks_change":   # R40: 02:00 becomes 03:00 in spring; no extra hour in autumn
        ends = given["serving_ends"]
        return {"stop_at": "02:00" if given["clocks_go"] == "forward" and "02:00" <= ends <= "03:00" else ends}
    if what == "wants_to_give_points":   # R30
        return {"allowed": given["warned"] and given["place_could_answer"]}
    raise ValueError(f"no rule for {what}")


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "event":
        return event(given)
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    if kind in ("fee", "settlement"):
        return {"fee": fee, "settlement": settlement}[kind](basis, given)
    by_kind = {
        "application": missing_from_application, "statements": missing_statements, "person": person_meets_requirements,
        "period": last_day, "renewal": during_renewal, "transfer": after_change_of_owner, "hours": serving_hours,
        "serving": may_serve, "controls": controls, "points": penalty_points,
    }
    if kind not in by_kind:
        raise ValueError(f"unknown kind of test: {kind}")
    return by_kind[kind](given)
