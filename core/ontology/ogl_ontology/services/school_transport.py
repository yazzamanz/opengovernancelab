"""The rules around free school transport, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis for ``skoleskyss`` can be run and give the
answers its test cases state. It is no case handling system, and no lawyer has read it.

Much of this service can be measured: distance, age, dates and who pays. Three things are a person's judgement, and no
function here proposes an answer to them: whether a road is particularly dangerous for this pupil (R05), whether an injury,
illness or disability makes transport necessary (R08), and whether the transport offered is sound (R19).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction
from math import floor
from typing import Any

from .build_basis import rate
from .fees import _day_off

MAY_HAVE_A_RIGHT = ("primary", "upper_secondary", "adult_preparatory", "adult_upper_secondary")   # R01
NEAR_LIMIT = Fraction(1, 10)   # V1: this many kilometres or less short of the limit, a person checks the route before a no
NEEDED = {   # R29: what each ground needs before anyone can decide
    "all": ("home", "school", "grade", "pupil_view"),
    "distance": (),
    "boat": (),
    "dangerous_road": ("road_description",),
    "health": ("statement_of_need",),
    "two_homes": ("agreement_on_homes",),
}


def _exact(value: float | int) -> Fraction:
    return Fraction(str(value))


def _money(value: Fraction) -> float | int:
    kroner = Fraction(floor(value * 100 + Fraction(1, 2)), 100)   # half an øre is rounded up (R24)
    return int(kroner) if kroner.denominator == 1 else float(kroner)


def _minutes(clock: str) -> int:
    hour, minute = (int(part) for part in clock.split(":"))
    return hour * 60 + minute


def _year_after(day: date) -> date:
    """The same date a year later; 29 February becomes 28 February."""
    return day.replace(year=day.year + 1, day=28) if (day.month, day.day) == (2, 29) else day.replace(year=day.year + 1)


def _month_after(day: date) -> date:
    """The same day number the month after, or the last day of that month (domstolloven § 148)."""
    first = date(day.year + day.month // 12, day.month % 12 + 1, 1)
    last = date(first.year + first.month // 12, first.month % 12 + 1, 1) - timedelta(days=1)
    return first.replace(day=min(day.day, last.day))


def limit(basis: Mapping[str, Any], given: Mapping[str, Any]) -> float:
    """R03 and R17: the distance limit in kilometres for this pupil on this day."""
    level = given["level"]
    if level == "primary":
        name = "limit_first_grade" if given["grade"] == 1 else "limit_other_grades"
    else:
        name = "limit_adult" if level == "adult_preparatory" else "limit_upper_secondary"
    return rate(basis, name, given["date"])


def far(basis: Mapping[str, Any], given: Mapping[str, Any]) -> bool:
    return given["km"] > limit(basis, given)   # "more than": exactly on the limit gives no right


def near(basis: Mapping[str, Any], given: Mapping[str, Any]) -> bool:
    """V1: so close under the limit, or exactly on it, that a person checks the route before the answer is no."""
    return not far(basis, given) and _exact(limit(basis, given)) - _exact(given["km"]) <= NEAR_LIMIT


def measure(given: Mapping[str, Any]) -> dict[str, Any]:
    """R04: the shortest passable route to each door the pupils can use, and then the door that is farthest away."""
    lengths = []
    for door in given["doors"]:
        if not door["usable"]:
            continue
        open_routes = [route["km"] for route in door["routes"] if route["passable"]]
        if not open_routes:
            return {"goes_to": "person"}   # the door farthest away may be this one, so nothing is measured without it
        lengths.append(min(open_routes))
    return {"km": max(lengths)} if lengths else {"goes_to": "person"}


def case(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R03, R05, R07, R08, R12 and R32: which grounds hold, who decides, and whether the system may say yes."""
    primary = given["level"] == "primary"
    states = {
        "distance": "holds" if far(basis, given) else "no",
        "boat": "holds" if given.get("needs_boat") and given["level"] != "adult_preparatory" else "no",   # § 21-1 names no boat
        "health": given.get("assessed_need", "no"),
        "dangerous_road": given.get("dangerous_road", "no") if primary else "no",   # R05: primary school only
    }
    holds = [ground for ground, state in states.items() if state == "holds"]
    unclear = [ground for ground, state in states.items() if state == "not_assessed"]
    refused = [ground for ground, asked in (("health", "assessed_need"), ("dangerous_road", "dangerous_road")) if asked in given and states[ground] == "no"]
    first = holds or unclear or (refused if primary else [])
    body = "kommune" if first == ["dangerous_road"] else "fylkeskommune"   # R12: the other grounds go first
    if not holds and not unclear and first == ["health", "dangerous_road"]:
        body = "both"   # R12: each refuses its own ground
    may_say_yes = "distance" in holds or "boat" in holds   # R32: what is measured, never what is judged
    return {"grounds": holds, "not_assessed": unclear, "body": body, "check_route": near(basis, given), "goes_to": "system" if may_say_yes else "person"}


def boat(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R07: the boat is free at any distance; transport on land as well when the whole way is long or another ground holds."""
    judged = given.get("assessed_need") == "holds" or (given["level"] == "primary" and given.get("dangerous_road") == "holds")
    land_too = far(basis, given) or judged
    unclear = [ground for ground, field in (("health", "assessed_need"), ("dangerous_road", "dangerous_road")) if given.get(field) == "not_assessed"]
    if given["level"] != "primary":
        unclear = [ground for ground in unclear if ground == "health"]
    # an adult in preparatory education has no right because of the boat, but the whole way is free when another ground holds
    free = given["needs_boat"] and (given["level"] != "adult_preparatory" or land_too)
    return {"boat_free": free, "land_too": land_too, "not_assessed": [] if land_too else unclear}


def trip(given: Mapping[str, Any]) -> dict[str, bool]:
    """R09: which trips the right covers for a pupil who has it on this ground. After-school care is for primary school only."""
    if given["trip"] == "homework_help" or given["school_holiday"]:
        return {"right": False}
    return {"right": given["trip"] == "school" or (given["ground"] == "health" and given.get("level", "primary") == "primary")}


def homes(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, list[str]]:
    """R10: each home by itself. An unclear stay goes to a person; a visit now and then gives nothing."""
    long_way = [home for home in given["homes"] if far(basis, {**given, "km": home["km"]})]
    return {"right_to": [h["home"] for h in long_way if h["stay"] == "regular"], "to_be_assessed": [h["home"] for h in long_way if h["stay"] == "unclear"],
            "check_route_to": [h["home"] for h in given["homes"] if h["stay"] != "now_and_then" and near(basis, {**given, "km": h["km"]})]}


def temporary_home(given: Mapping[str, Any]) -> dict[str, Any]:
    """R11: a public decision or agreement is needed, except at a crisis centre. Child welfare pays for a short stay it has decided."""
    if given["decided_by"] == "crisis_centre":
        return {"right_possible": True, "pays": "ordinary_rule", "goes_to": "system"}
    if not given["public_decision"]:
        return {"right_possible": False, "pays": "family", "goes_to": "person"}   # a person asks why before anyone says no (C7)
    return {"right_possible": True, "pays": "child_welfare" if given["decided_by"] == "child_welfare" and given["short_stay"] else "ordinary_rule", "goes_to": "system"}


def other_school(given: Mapping[str, Any]) -> dict[str, Any]:
    """R14 and R15: who pays when the pupil goes to another school than the local one."""
    if not given["far_to_new"]:
        return {"right": "none"}
    condition = given["condition_in_decision"] and not given["secures_right"]
    fylke = "as_to_local_school" if given["far_to_local"] else "nothing"
    if condition:
        return {"right": "part" if given["far_to_local"] else "none", "fylkeskommune": fylke, "kommune": "nothing", "family": "the_rest"}
    return {"right": "whole", "fylkeskommune": fylke, "kommune": "the_rest", "family": "nothing"}


def split_cost(given: Mapping[str, Any]) -> dict[str, Any]:
    """R14 in kroner: the fylkeskommune never pays more than the local school would have cost."""
    fylke = min(given["cost_to_local"], given["cost_to_new"]) if given["far_to_local"] else 0
    rest = given["cost_to_new"] - fylke
    family = given["condition_in_decision"] and not given["secures_right"]
    return {"fylkeskommune": fylke, "kommune": 0 if family else rest, "family": rest if family else 0}


def private_school(given: Mapping[str, Any]) -> dict[str, str]:
    """R16: the right stops at the border of the kommune, or of the county for upper secondary."""
    if given["approved_under"] != "private_school_act" or given["school_in"] == "abroad":
        return {"right": "none"}
    inside = ("home_kommune",) if given["level"] == "primary" else ("home_kommune", "home_county")
    return {"right": "whole" if given["school_in"] in inside else "to_the_border"}


def adult(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, bool]:
    """R17: to the end of the school year that starts in the year the adult turns 24."""
    return {"right_possible": given["age_that_year"] <= rate(basis, "adult_age", given["school_year_starts"])}


def travel_time(given: Mapping[str, Any]) -> dict[str, Any]:
    """R18: door to school start and back. A local guide is shown beside it, and a person decides (R19)."""
    morning = _minutes(given["school_starts"]) - _minutes(given["leaves_home"])
    afternoon = _minutes(given["home_again"]) - _minutes(given["school_ends"])
    guide = given.get("local_guide")
    return {"morning": morning, "afternoon": afternoon, "over_guide": None if guide is None else max(morning, afternoon) > guide, "goes_to": "person"}


def walk(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R20: what can never be right is stopped; the rest is a person's judgement."""
    too_far = given["walk_km"] >= limit(basis, given)
    transport_is_small = _exact(given["walk_km"]) * 2 >= _exact(given["km"])
    return {"must_change": too_far or transport_is_small, "goes_to": "person"}


def mileage(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R24: the tax-free rate, a supplement for passengers with a right, and what is documented beside it."""
    each_km = _exact(rate(basis, "km_rate", given["date"])) + given["passengers_with_right"] * _exact(rate(basis, "km_passenger", given["date"]))
    amount = _exact(given["km"]) * each_km + _exact(given["documented_extra"])
    return {"amount": _money(amount), "check_real_cost": given["level"] in ("primary", "adult_preparatory")}


def discount(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, bool]:
    """R25: a discount card may stand in for free transport when every condition holds, but never for a pupil who needs transport for health reasons."""
    if given.get("ground") == "health":
        return {"allowed": False}
    cheap = _exact(given["price"]) * 100 < _exact(given["ordinary_price"]) * _exact(rate(basis, "discount_share", given["from"]))
    a_year = date.fromisoformat(given["to"]) < _year_after(date.fromisoformat(given["from"]))
    return {"allowed": cheap and a_year and given["covers_leisure"] and given["good_public_transport"]}


def refund(given: Mapping[str, Any]) -> dict[str, Any]:
    """R26: the single fare for every trip on every day with a right, whether or not the seat is used."""
    return {"amount": _money(_exact(given["single_fare"]) * given["trips_a_day"] * given["days_with_right"])}


def application(given: Mapping[str, Any]) -> dict[str, Any]:
    """R29: what is missing. Something missing is asked for; it is never a reason to refuse at once."""
    needed = [*NEEDED["all"], *(item for ground in given["grounds"] for item in NEEDED[ground])]
    missing = [item for item in needed if item not in given["has"]]
    return {"complete": not missing, "missing": missing}


def may_apply(given: Mapping[str, Any]) -> dict[str, bool]:
    """R02: parents until 18, the pupil from 15, a lawyer, the school where that is agreed, and others with a written authority.
    Nobody who works with such cases for the body may act for the family."""
    if given.get("works_with_these_cases"):
        return {"accepted": False}
    if given["applicant"] == "pupil":
        return {"accepted": given["age"] >= 15}
    if given["applicant"] == "parent" and given["age"] < 18:
        return {"accepted": True}
    if given["applicant"] == "lawyer" or (given["applicant"] == "school" and given.get("agreed_locally")):
        return {"accepted": True}
    return {"accepted": given["written_authority"]}


def deadline(what: str, start: str) -> dict[str, str]:
    """R31: a month for a first answer. R35 and R39: three weeks, moved past days off."""
    day = date.fromisoformat(start)
    if what == "interim_reply":
        return {"by": _month_after(day).isoformat()}
    if what not in ("complaint", "claim_for_costs"):
        raise ValueError(f"no deadline for {what}")
    day += timedelta(weeks=3)
    while _day_off(day):
        day += timedelta(days=1)
    return {"by": day.isoformat()}


def complaint(given: Mapping[str, Any]) -> dict[str, Any]:
    """R36: in time, late (a person looks at it), or more than a year after the decision."""
    too_old = date.fromisoformat(given["sent"]) > _year_after(date.fromisoformat(given["decided"]))
    if given["sent"] <= deadline("complaint", given["arrived"])["by"]:
        return {"in_time": True, "goes_to": "person" if too_old else "body_that_decided"}   # the letter came very late
    return {"in_time": False, "goes_to": "not_as_a_complaint" if too_old else "person"}


def new_grade(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, bool]:
    """R40: the right by distance before and after, and whether the road must be looked at before anything is taken away."""
    before, after = (far(basis, {**given, "level": "primary", "grade": grade}) for grade in (given["from_grade"], given["to_grade"]))
    return {"right_before": before, "right_after": after, "ask_about_the_road": before and not after, "check_route": near(basis, {**given, "level": "primary", "grade": given["to_grade"]})}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    """What happens around the sum itself, each with the rule it follows."""
    what = given["what"]
    if what == "asks_for_transport":   # R01
        return {"right_possible": given["pupil_group"] in MAY_HAVE_A_RIGHT}
    if what == "sent_to_the_wrong_body":   # R13
        return {"refused": False, "sent_on_to": given["right_body"]}
    if what == "wants_family_to_pay":   # R15
        return {"allowed": given["condition_in_decision"] and not given["secures_right"]}
    if what == "family_drives":   # R23. In upper secondary documented costs are covered until the means of transport is settled
        if given.get("level") in ("upper_secondary", "adult_upper_secondary") and given.get("means_of_transport_settled") is False:
            return {"paid": True}
        return {"paid": given["family_agreed"] and given["body_agreed"]}
    if what == "bus_is_planned":   # R27
        return {"enough_seats": given["city_bus"] or given["seats_with_belt"] >= given["pupils_with_right"]}
    if what == "ready_to_decide":   # R28
        return {"may_decide": given["pupil_was_asked"]}
    if what == "wants_to_take_away":   # R30
        return {"may_decide": given["warned"] and given["time_to_answer"]}
    if what == "new_information":   # R30
        return {"may_decide": given["shown_to_family"] and given["time_to_answer"]}
    if what == "outcome":   # R32
        return {"decided_by": "system" if given["answer"] == "yes" and not given["needs_judgement"] and given.get("consent") else "person"}
    if what == "sends_the_decision":   # R34
        return {"sent_to": ["pupil"] if given["age"] >= 18 else ["parents", "pupil"] if given["age"] >= 15 else ["parents"]}
    if what == "second_look_done":   # R37
        return {"goes_to": "closed" if given["full_agreement"] else "statsforvalter"}
    if what == "wants_to_change_own_decision":   # R40
        return {"allowed": not given["harms_family"] or given["decision_invalid"] or not given["family_was_told"] or given.get("decision_or_law_allows", False)}
    if what in ("moves", "new_school", "new_agreement_on_homes", "road_rebuilt"):   # R40
        return {"check_all_grounds": True}
    raise ValueError(f"no rule for {what}")


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "distance":
        return {"right": far(basis, given), "check_route": near(basis, given)}
    if kind == "deadline":
        return deadline(given["what"], given["from"])
    with_rates = {
        "case": case, "boat": boat, "homes": homes, "adult": adult, "walk": walk, "mileage": mileage, "discount": discount, "new_grade": new_grade,
    }
    if kind in with_rates:
        return with_rates[kind](basis, given)
    alone = {
        "measure": measure, "trip": trip, "temporary_home": temporary_home, "other_school": other_school, "split_cost": split_cost,
        "private_school": private_school, "travel_time": travel_time, "refund": refund, "application": application, "may_apply": may_apply,
        "complaint": complaint, "event": event,
    }
    if kind not in alone:
        raise ValueError(f"unknown kind of test: {kind}")
    return alone[kind](given)
