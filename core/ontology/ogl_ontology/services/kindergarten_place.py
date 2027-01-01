"""The rules around a place in a barnehage, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis ``barnehageplass`` can be run and give the
answers its test cases state. It is no case handling system, and no lawyer has read it.

What can be computed is who has a right to a place and from when, the order of the applicants under criteria the owner has
written down, who may complain and by what day, and what happens next. Whether a child has a disability, whether two equal
needs can be told apart, and whether a late complaint shall be heard is never decided here: the answer is then ``person``.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .alcohol_licence import _months
from .build_basis import rate
from .fees import _day_off

SCHOOL_YEAR = 6   # R06: the year a child turns six, or seven when school start is put off
RESIDENT = ("here", "moves_here_before_start", "shared_home_agreed_here")   # R07
CHILD_WELFARE = ("5-1a", "5-1b", "5-1c", "5-1d", "3-1", "3-4b")   # R11: the decisions barnehageloven § 18 names


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


# --- before the admission -----------------------------------------------------------------------------------------------

def missing_from_application(given: Mapping[str, Any]) -> dict[str, Any]:
    """R09: what stops the application, and what only stops the priority the parents ask for."""
    has = given["has"]
    missing = [name for name in ("child", "parent", "home", "wishes", "wanted_start") if name not in has]
    papers = {"disability": "expert_assessment", "child_welfare": "child_welfare_decision", "own_criterion": "documentation"}
    return {"in_admission": not missing, "missing": missing,
            "missing_for_priority": [papers[claim] for claim in given["claims"] if papers[claim] not in has]}


def right_to_place(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R04 to R08: does the child have a right to a place, and from when. The year is that of the deadline (V1)."""
    born, final = date.fromisoformat(given["born"]), date.fromisoformat(given["deadline"])
    year = final.year
    no: dict[str, Any] = {"right": False, "from": None, "by": None}
    if year - born.year >= SCHOOL_YEAR + (1 if given.get("school_start_put_off") else 0):
        return {**no, "why": "school_age"}
    autumn = born.year == year - 1 and born.month > rate(basis, "last_month_from_august", given["deadline"])
    if born.year >= year or (autumn and born.month > rate(basis, "last_month_in_birth_month", given["deadline"])):
        return {**no, "why": "too_young"}
    if given["home"] == "unclear":
        return {**no, "right": None, "why": "home_unclear"}
    if given["home"] not in RESIDENT:
        return {**no, "why": "not_resident"}
    if date.fromisoformat(given["applied"]) > final:
        return {**no, "why": "after_deadline"}
    end_of_month = _months(date(year, born.month if autumn else 8, 1), 1) - timedelta(days=1)
    if final > end_of_month:   # V13: a deadline late in the year. The right is there, and a person sets the first day
        return {"right": True, "from": None, "by": None, "why": "right_has_started"}
    if autumn:   # R05
        return {"right": True, "from": None, "by": _iso(end_of_month), "why": "in_birth_month"}
    first = date(year, 8, 1)
    return {"right": True, "from": _iso(first) if final <= first else None, "by": None, "why": "from_august"}   # V13: no day that has passed


def priority(given: Mapping[str, Any]) -> dict[str, Any]:
    """R10, R11: priority by law. An expert says whether a disability gives it; no system and no caseworker guesses."""
    if not given["in_catchment"]:   # R12
        return {"priority": False, "handled_by": "system"}
    if given.get("child_welfare_decision") in CHILD_WELFARE or given.get("expert_says") is True:
        return {"priority": True, "handled_by": "system"}
    if given.get("asks_for_expert_priority") and given.get("expert_says") is None:
        return {"priority": None, "handled_by": "person"}
    return {"priority": False, "handled_by": "system"}


# --- who is offered a place ---------------------------------------------------------------------------------------------

def criteria(given: Mapping[str, Any]) -> dict[str, Any]:
    """R12: only criteria that stand in the statutes of the barnehage may be used, and the priority by law comes first."""
    return {"not_allowed": [name for name in given["used"] if name not in given["in_statutes"] and name != "paragraph_18"],   # the law holds without them
            "law_comes_first": given["in_statutes"][:1] == ["paragraph_18"]}


def ranking(given: Mapping[str, Any]) -> dict[str, Any]:
    """R13, R14, R20, R28: who is offered the free places in one barnehage. Children in the first two groups are equal, so a person chooses between them."""
    later, tie = given["admission"] == "later", given["tie_breaker"]

    def key(child: Mapping[str, Any]) -> tuple[Any, ...]:
        if child.get("paragraph_18"):
            return (0,)
        if child.get("complaint_upheld"):
            return (1,)
        group = 3 if later and not child.get("on_waiting_list") else 2
        drawn = child.get("lottery_number") if tie == "lottery" else None   # a person draws, and the number is kept (V16)
        return (group, child["criterion"], child["born"] if tie == "oldest_first" else "", drawn is None, drawn or 0)

    queue = sorted((child for child in given["applicants"] if child["in_catchment"]), key=key)
    places = given["places"]
    order = [child["id"] for child in queue]
    groups: dict[tuple[Any, ...], list[str]] = {}
    for child in queue:
        groups.setdefault(key(child), []).append(child["id"])
    # equals who all stand inside the places need no choice. The others must be settled before the places of all barnehager are shared out (R15)
    tied = [same for same in groups.values() if len(same) > 1 and 0 < places <= order.index(same[-1])]
    if 0 < places < len(queue) and key(queue[places - 1]) == key(queue[places]):   # R14: equal on each side of the last place
        clear = [child["id"] for child in queue[:places] if key(child) != key(queue[places])]
        return {"order": order, "tied": tied, "offers": clear, "handled_by": "person"}
    return {"order": order, "tied": tied, "offers": order[:places], "handled_by": "system"}


def allocation(given: Mapping[str, Any]) -> dict[str, Any]:
    """R15, R16, R19: several wishes and several barnehager (V2). Each child asks at its best wish, and each barnehage keeps the best by its own order."""
    order, wishes = given["order"], given["wishes"]
    held: dict[str, list[str]] = {nursery: [] for nursery in given["places"]}
    turn = dict.fromkeys(wishes, 0)
    waiting = list(wishes)
    while waiting:
        child = waiting.pop(0)
        if turn[child] >= len(wishes[child]):
            continue
        nursery = wishes[child][turn[child]]
        turn[child] += 1
        if child not in order[nursery]:   # outside the catchment
            waiting.append(child)
            continue
        ranked = sorted([*held[nursery], child], key=order[nursery].index)
        held[nursery], out = ranked[:given["places"][nursery]], ranked[given["places"][nursery]:]
        waiting += out
    offers = {child: nursery for child in wishes for nursery in held if child in held[nursery]}
    lists: dict[str, list[str]] = {}
    for nursery, ranked in order.items():
        first = [child for child in ranked if wishes.get(child, [])[:1] == [nursery] and offers.get(child) != nursery]
        if first:
            lists[nursery] = first
    return {"offers": offers, "must_get_place": [child for child in dict.fromkeys([*wishes, *given["with_right"]]) if child in given["with_right"] and child not in offers], "waiting_lists": lists}


def offer(given: Mapping[str, Any]) -> dict[str, Any]:
    """R22: an offer that nobody answers never ends a child's right without a person (V6)."""
    last, today = date.fromisoformat(given["sent"]) + timedelta(days=given["answer_days"]), date.fromisoformat(given["today"])
    if given["reminded_on"]:   # the reminder gives new days to answer
        last = max(last, date.fromisoformat(given["reminded_on"]) + timedelta(days=given["reminder_days"]))
    if given["answer"] is not None and today > last:
        step = "person"
    elif given["answer"] == "yes":
        step = "give_place"
    elif given["answer"] == "no":
        step = "ask_about_waiting_list"
    elif today <= last:
        step = "wait"
    elif not given["reminded_on"]:
        step = "remind"
    else:
        step = "person" if given["has_right"] else "close_offer"
    return {"last_day": _iso(last), "next": step}


# --- reasons and complaint ----------------------------------------------------------------------------------------------

def rights_after_answer(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R18, R19, R21, R23, R24: what the applicant shall be told, and may ask for. ``got`` is the number of the wish, or 0 for none."""
    got = given["got"]
    if given["admission"] == "with_deadline":   # regulation §§ 3, 4 and 6: only those who applied in time, also with priority by law
        told = bool(given["in_time"])
        may = told and (got == 0 or got > rate(basis, "wishes_without_complaint", given["day"]))
    else:   # § 3 a
        told = may = bool(given["paragraph_18"]) and got != 1
    return {"told_of_rights": told, "may_ask_reasons": may, "may_complain": may, "may_be_on_waiting_list": got != 1 and given.get("first_wish_in_catchment", True)}


def _complaint_ends(basis: Mapping[str, Any], start: str) -> date:
    day = date.fromisoformat(start) + timedelta(weeks=int(rate(basis, "complaint_weeks", start)))
    while _day_off(day):   # V3
        day += timedelta(days=1)
    return day


def complaint_deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R25: three weeks from when the answer arrived, and three new weeks from the reasons when they were asked for in time."""
    last = _complaint_ends(basis, given["arrived"])
    if given["reasons_asked"] is None or date.fromisoformat(given["reasons_asked"]) > last:
        return {"last_day": _iso(last)}
    if given["reasons_arrived"] is None:
        return {"last_day": None}
    return {"last_day": _iso(_complaint_ends(basis, given["reasons_arrived"]))}


def complaint(given: Mapping[str, Any]) -> dict[str, Any]:
    """R26 to R29: the next step for a complaint. The kommune never ends one itself except by giving the applicant right."""
    if not given["in_time"] and given["hear_it_anyway"] is None:
        return {"next": "person"}
    if not given["owner_heard"]:   # regulation § 7: always, so also when the kommune will not hear a late complaint (V15)
        return {"next": "ask_owner"}
    if not given["in_time"] and given["hear_it_anyway"] is False:
        return {"next": "send_to_appeal_body"}
    if given["kommune_agrees"] is None:
        return {"next": "person"}
    if not given["kommune_agrees"]:
        return {"next": "send_to_appeal_body"}
    return {"next": "offer_place_now" if given["free_places"] > given["paragraph_18_waiting"] else "first_free_place"}


def interim_reply(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R30: the last day for an interim reply."""
    return {"by": _iso(_months(date.fromisoformat(given["received"]), int(rate(basis, "interim_reply_months", given["received"]))))}


# --- the start, and what happens around the place -----------------------------------------------------------------------

def start(given: Mapping[str, Any]) -> dict[str, Any]:
    """R34: a declaration about the child's health comes first. Parents may give it when the child has been to the ordinary checks."""
    by = given["declaration_from"]
    return {"may_start": by == "health_service" or (by == "parents" and given["been_to_checks"])}


def payment(given: Mapping[str, Any]) -> dict[str, Any]:
    """R35: a child with a right in its birth month is not made to pay before the parents want the place."""
    if given["right_by"] is None or given["wanted_start"] > given["right_by"]:
        return {"pay_from": None, "handled_by": "person"}
    return {"pay_from": max(given["wanted_start"], given["place_from"]), "handled_by": "system"}


def event(given: Mapping[str, Any]) -> dict[str, Any]:
    what = given["what"]
    if what == "parents_owe_fees":   # R35
        return {"may_refuse": given["who"] == "one_nursery" and given["in_statutes"] and not given["paragraph_18"]}
    if what == "wrong_information":   # R33
        return {"next": "place_stands" if given["knowingly"] is False or given["decisive"] is False else "person"}
    if what == "private_nursery_admits":   # R36
        return {"tell": ["nursery_kommune", "home_kommune"] if given["child_from_other_kommune"] else []}
    if what == "nursery_closes":   # R39
        return {"must_find_place": given["has_right"]}
    if what == "asks_for_access":   # R31
        return {"access": given["about"] != "others_personal_matters"}
    if what == "complains_about":   # R29
        return {"goes_to": "kommune_appeal_body" if given["matter"] == "admission" else "statsforvalter"}
    if what in ("answer_sent", "refused_in_later_admission"):   # R17: everyone gets a written answer, also those who got a place
        return {"written_answer": True}
    if what == "wants_start_after_right":   # R08, C6
        return {"next": "person"}
    raise ValueError(f"no rule for {what}")


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    with_rates = {"right": right_to_place, "rights_after_answer": rights_after_answer, "complaint_deadline": complaint_deadline, "interim_reply": interim_reply}
    if kind in with_rates:
        return with_rates[kind](basis, given)
    by_kind = {"application": missing_from_application, "priority": priority, "criteria": criteria, "ranking": ranking, "allocation": allocation,
               "offer": offer, "complaint": complaint, "start": start, "payment": payment, "event": event}
    if kind not in by_kind:
        raise ValueError(f"unknown kind of test: {kind}")
    return by_kind[kind](given)
