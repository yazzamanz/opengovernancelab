"""The rules around user-controlled personal assistance (brukerstyrt personlig assistanse, BPA), as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis can be run and give the answers its test
cases state. It is no case handling system, and no lawyer has read it.

What a person needs help with, for how many hours, whether the need is there all the time, and whether the scheme is
sound is always a professional's judgement (R07, R11, R16, R23). No function here proposes an answer to it. What is
computed is what surrounds the judgement: which hours count towards 25 and 32, each condition in § 2-1 d by itself, what
is missing before a decision and in it, and the last days.

A missing fact is never read as no or as zero (R39): the answer is then only ``waits_for`` with the names of the facts.
Which facts each question needs, and what a document must hold, is read from the tables of the basis (``lookups``).
What a person may be charged is not computed here: it follows the basis for help at home (R33).
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .build_basis import rate
from .fees import _day_off

Answer = dict[str, Any]


def _rows(basis: Mapping[str, Any], table: str) -> dict[str, Mapping[str, Any]]:
    return {row["value"]: row for row in next(x for x in basis["lookups"] if x["id"] == table)["groups"]}


def _number(basis: Mapping[str, Any], name: str) -> int:
    """An age, a limit or a time limit from the basis. None has more than one value, so any day will do."""
    return int(rate(basis, name, "2026-12-30"))


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month (domstolloven § 148)."""
    years, month = divmod(day.month - 1 + count, 12)
    return date(day.year + years, month + 1, min(day.day, monthrange(day.year + years, month + 1)[1]))


def _turns(born: str, age: int) -> date:
    """The day a person turns ``age``. Someone born on 29 February turns it on 28 February in other years (V8)."""
    return _months(_day(born), 12 * age)


def _working_day(day: date) -> date:
    while _day_off(day):
        day += timedelta(days=1)
    return day


def _missing(given: Mapping[str, Any], *names: str) -> Answer | None:
    """R39: what must be known before the question can be answered, or ``None`` when all of it is."""
    waits_for = [n for n in names if given.get(n) is None]
    return {"waits_for": waits_for} if waits_for else None


def _exact(number: Any) -> Fraction:
    return Fraction(str(number))


def _plain(number: Fraction) -> int | float:
    return int(number) if number.denominator == 1 else float(number)


# --- who and where ------------------------------------------------------------------------------------------------------

def kommune(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R01: who has the case."""
    row = _rows(basis, "places")[given["lives"]]
    return {"decides": row["decides"], "scope": row["scope"]}


def applicant(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R02, R03: whether the one who writes may apply. The message is registered in every case."""
    row = _rows(basis, "acting")[given["acts_as"]]
    if given["acts_as"] == "parent":
        waits = _missing(given, "age")
        if waits:
            return waits
        if given["age"] >= _number(basis, "child_age"):   # a parent of an adult is next of kin
            row = _rows(basis, "acting")["next_of_kin"]
    if row["may_act"] == "no":
        waits = _missing(given, "can_consent")
        if waits:
            return waits
        if given["can_consent"] == "no":   # who cannot consent cannot give a new authority either: a person finds out who may answer
            return {"registered": True, "counts_as": "person_checks", "ask_for": "none"}
        return {"registered": True, "counts_as": "tip", "ask_for": row["paper"]}
    if row["paper"] == "none":
        return {"registered": True, "counts_as": "application", "ask_for": "none"}
    waits = _missing(given, "paper_shown")
    if waits:
        return waits
    return {"registered": True, "counts_as": "application" if given["paper_shown"] else "tip", "ask_for": "none" if given["paper_shown"] else row["paper"]}


def child(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R06: whether a child is asked, is a party and has letters of its own."""
    if given["age"] >= _number(basis, "child_age"):
        return {"ask": "yes", "party": "yes", "own_letters": "yes"}
    waits = _missing(given, "own_view", *(["understands"] if given["age"] >= _number(basis, "party_age") else []))
    if waits:
        return waits
    ask = {"yes": "yes", "no": "no", "unsure": "person_judges"}[given["own_view"]]
    if given["age"] < _number(basis, "party_age"):
        return {"ask": ask, "party": "no", "own_letters": "no"}
    party = {"yes": "yes", "no": "no", "unsure": "person_judges"}[given["understands"]]
    return {"ask": ask, "party": party, "own_letters": party if given["age"] >= _number(basis, "own_letter_age") else "no"}


def case_time(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R05: the day for the interim reply, which is not moved when it ends on a day off (V1), and the warning to the leader."""
    received, today = _day(given["received"]), _day(given["today"])
    by = _months(received, _number(basis, "interim_reply"))
    warn_on = received + timedelta(weeks=_number(basis, "warn_weeks"))
    return {"interim_by": by.isoformat(), "interim_late": not given["interim_sent"] and today > by, "warn_on": warn_on.isoformat(), "warn": today >= warn_on}


# --- the right in § 2-1 d -----------------------------------------------------------------------------------------------

def hours(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R09, R10, R15: the hours a week that count. A person has written each part and judged whether the need is there all the time."""
    services = _rows(basis, "services")
    fields = ("service", "hours", "helpers", "when")
    if not given["parts"] or any(part.get(f) is None for part in given["parts"] for f in fields):
        return {"waits_for": ["parts"]}
    counting = [part for part in given["parts"] if services[part["service"]]["counts"]]
    needs = [name for name, asked in (("two_always", any(p["helpers"] == "two" for p in counting)), ("night_always", any(p["when"] == "night" for p in counting))) if asked]
    waits = _missing(given, *needs)
    if waits:
        return waits
    inside = [p for p in counting if (p["helpers"] == "one" or given["two_always"]) and (p["when"] == "day" or given["night_always"])]
    counted = sum((_exact(p["hours"]) for p in inside), Fraction(0))
    outside = sum((_exact(p["hours"]) for p in given["parts"]), Fraction(0)) - counted
    size = "large" if counted >= _number(basis, "hours_large") else "middle" if counted >= _number(basis, "hours_middle") else "small"
    return {"counted": _plain(counted), "outside": _plain(outside), "size": size, "find_other_help": outside > 0}


def right(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R12 to R19: each condition by itself. One that surely fails gives no, a doubt goes to a person, and no still opens R19."""
    respite, fails, asks = given["for_whom"] == "respite", [], []
    counted, middle = _exact(given["counted"]), False
    decide_on, limit = _day(given["decide_on"]), _turns(given["born"], _number(basis, "age_limit"))
    needs = ["parental_responsibility", "child_turns_18_on", "child_home", "reduced_function"] if respite else []
    if decide_on >= limit and not respite:
        needs.append("bpa_before_67")
        if given.get("bpa_before_67") in ("no", "without_right"):
            needs.append("applied_on")
    if _number(basis, "hours_middle") <= counted < _number(basis, "hours_large"):
        middle = True
        needs.append("extra_cost")
    waits = _missing(given, *needs)
    if waits:
        return waits
    kept = unclear = False
    if decide_on >= limit:
        if respite:
            asks.append("parent_over_67")
        elif given["bpa_before_67"] == "as_a_right":
            kept = True
        elif given["bpa_before_67"] == "unclear":
            unclear = True
            asks.append("old_decision")
        elif _day(given["applied_on"]) < limit:
            asks.append("turned_67_while_waiting")
        else:
            fails.append("age")
    lasting = given["months"] == "no_end" or given["months"] > _number(basis, "lasting")
    small = counted < _number(basis, "hours_middle")
    for name, broken in (("lasting", not lasting), ("hours", small)):
        if broken:   # the law does not say whether these still apply to someone who keeps the right after 67, or may do so (V9)
            (asks if kept or unclear else fails).append(name)
    if middle and given["extra_cost"] == "shown_and_substantial":
        (asks if kept or unclear else fails).append("extra_cost")
    if middle and given["extra_cost"] == "shown_not_judged":
        asks.append("extra_cost")
    if respite:
        if given["parental_responsibility"] != "yes":
            (asks if given["parental_responsibility"] == "foster_parent" else fails).append("parental_responsibility")
        if decide_on >= _day(given["child_turns_18_on"]):
            fails.append("child_age")
        if given["child_home"] != "yes":
            (asks if given["child_home"] == "partly" else fails).append("child_home")
        if not given["reduced_function"]:
            fails.append("reduced_function")
    answer_ = "no" if fails else "person" if asks else "yes"
    return {"right": answer_, "fails": fails, "asks": asks, "next": {"yes": "organise_as_bpa", "no": "consider_bpa_anyway", "person": "person_decides"}[answer_]}


def benefit(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R20: whether the benefit from Nav may be taken into account."""
    return {"may_count": _rows(basis, "benefit_uses")[given["used_for"]]["may_count"]}


# --- the people in the scheme -------------------------------------------------------------------------------------------

def leader(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R21: who leads. That the user cannot lead alone is never a reason to refuse."""
    if given["leader"] == "none":
        return {"may_start": "no", "missing": ["leader"], "may_refuse_bpa": False}
    row = _rows(basis, "leaders")[given["leader"]]
    names = [*(["paper_shown"] if row["paper"] != "none" else []), "judged_able", *(["stand_in"] if row["stand_in"] else [])]
    waits = _missing(given, *names)
    if waits:
        return waits
    missing = [n for n in names if n != "judged_able" and not given[n]]
    missing += [] if given["judged_able"] == "yes" else ["support_or_other_leader"] if given["judged_able"] == "no" else ["person_judges_leader"]
    return {"may_start": "no" if missing else "yes", "missing": missing, "may_refuse_bpa": False}


def employer(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R22: what stops a choice of employer. The choice itself is the kommune's."""
    stops = ["user_did_not_want_it"] if given["employer"] == "user" and given["user_wants"] != "user" else []
    if given["employer"] != "kommune":
        waits = _missing(given, "agreement")
        if waits:
            return waits
        stops += [] if given["agreement"] else ["agreement"]
    return {"stops": stops, "explain_choice": given["employer"] != given["user_wants"] and given["user_wants"] != "no_wish"}


def assistant(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R29: what is missing before the first shift. What a certificate says is never read here."""
    exempt = given["sporadic"] and given["never_alone"]
    needs = [] if exempt else ["certificate", *(["certificate_date", "shown_on"] if given.get("certificate") == "shown" else [])]
    waits = _missing(given, *needs, *(["family_accepted"] if given["close_family"] else []))
    if waits:
        return waits
    missing = [] if given["work_contract"] else ["work_contract"]
    if not exempt and given["certificate"] == "none":
        missing.append("certificate")
    elif not exempt and _day(given["shown_on"]) > _months(_day(given["certificate_date"]), _number(basis, "certificate")):
        missing.append("new_certificate")
    if given["close_family"] and not given["family_accepted"]:
        missing.append("family_accepted")
    return {"may_start": not missing, "missing": missing}


# --- the decision -------------------------------------------------------------------------------------------------------

def ready(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R25: what stops a decision. What it becomes is a person's."""
    checks = _rows(basis, "before_decision")
    holds = {"always": True, "child": given["about_child"], "worse": given["worse_for_user"]}
    names = [name for name, row in checks.items() if holds[row["when"]]]
    waits = _missing(given, *names)
    if waits:
        return waits
    stops = [name for name in names if not given[name]]
    return {"may_decide": not stops, "stops": stops}


def decision_needed(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R26: help that comes regularly over a long time counts as long, however short each visit is."""
    return {"written_decision": given["weeks"] == "no_end" or given["weeks"] > _number(basis, "decision_weeks")}


def letter(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R27: which parts the decision lacks."""
    table = _rows(basis, "decision_parts")
    asked = [part for part, row in table.items() if given["outcome"] in row["when"] and given.get(row.get("only_if"), "only_if" not in row)]
    missing = [part for part in asked if part not in given["contains"]]
    return {"complete": not missing, "missing_parts": missing}


# --- after the decision -------------------------------------------------------------------------------------------------

def account(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R31: hours granted, used and left."""
    granted = _exact(given["hours_per_week"]) * _exact(given["weeks"])
    left = granted - _exact(given["used"])
    saving = "no" if left <= 0 else {"allowed": "yes", "not_allowed": "no", "not_stated": "ask_kommune"}[given["saving"]]
    return {"granted": _plain(granted), "left": _plain(left), "tell_early": left < 0, "may_save": saving}


def trip(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R32: whether a trip needs an agreement with the kommune first."""
    if given["where"] == "abroad":
        return {"may_go": "kommune_decides"}
    waits = _missing(given, "length", "within_hours", "extra_cost")
    if waits:
        return waits
    return {"may_go": "yes" if given["length"] == "short" and given["within_hours"] and not given["extra_cost"] else "agree_first"}


def fee(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R33: whether a part may be charged at all, and to whom. The amount follows the basis for help at home."""
    may = _rows(basis, "services_fee")[given["part"]]["may_charge"]
    if may != "yes":
        return {"may_charge": may, "bill_to": "nobody" if may == "no" else "person_decides"}
    waits = _missing(given, "is_child")
    return waits or {"may_charge": may, "bill_to": "parents" if given["is_child"] else "user"}


def change(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R35: what an event sets going. Nothing stops by itself."""
    row = _rows(basis, "events")[given["event"]]
    return {"next": row["next"], "new_decision": row["new_decision"], "notice_first": row["notice_first"], "help_goes_on": True}


def reduction(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R36: when fewer hours or a stop may start."""
    stops = [name for name in ("notice_sent", "answer_time_over", "says_may_wait") if not given[name]]
    if stops:
        return {"start_from": "not_yet", "stops": stops}
    waits = _missing(given, "arrived", "postponement")
    if waits:
        return waits
    first = _complaint_deadline(basis, given["arrived"]) + timedelta(days=1)
    if given["postponement"] == "granted" and given.get("complained") is False:   # the time limit is out and nobody complained (fvl § 42)
        return {"start_from": first.isoformat(), "stops": []}
    waiting = {"not_asked": None, "not_answered": "postponement_answer", "granted": "complaint_outcome", "refused": None}[given["postponement"]]
    return {"start_from": "not_yet", "stops": [waiting]} if waiting else {"start_from": first.isoformat(), "stops": []}


# --- complaints ---------------------------------------------------------------------------------------------------------

def _complaint_deadline(basis: Mapping[str, Any], arrived: str) -> date:
    return _working_day(_day(arrived) + timedelta(weeks=_number(basis, "complaint")))


def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R37: a complaint goes to the kommune. A late one is never turned away by the system."""
    by, sent = _complaint_deadline(basis, given["arrived"]), _day(given["sent"])
    missing = [n for n in ("written", "signed") if not given[n]]
    too_old = sent > _months(_day(given["decided"]), 12 * _number(basis, "latest_complaint"))
    if sent <= by:
        in_time, next_ = "yes", "person_judges" if too_old else "kommune_examines"   # the letter came very late (V11)
    else:
        in_time, next_ = "no", "not_as_a_complaint" if too_old else "person_judges"
    return {"by": by.isoformat(), "in_time": in_time, "next": next_, "missing": missing}


def second_look(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R38: where the case goes after the kommune has looked at it again."""
    if given["user_was_right"] == "part":
        waits = _missing(given, "withdrawn")
        return waits or {"goes_to": "closed" if given["withdrawn"] else "state_administrator"}
    return {"goes_to": {"full": "closed", "none": "state_administrator"}[given["user_was_right"]]}


KINDS: dict[str, Callable[[Mapping[str, Any], Mapping[str, Any]], Answer]] = {
    f.__name__: f for f in (kommune, applicant, child, case_time, hours, right, benefit, leader, employer, assistant, ready, decision_needed, letter,
                            account, trip, fee, change, reduction, complaint, second_look)}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> Answer:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind not in KINDS:
        raise ValueError(f"unknown kind of test: {kind}")
    return _missing(given, *_rows(basis, "needed_facts")[kind]["needs"]) or KINDS[kind](basis, given)
