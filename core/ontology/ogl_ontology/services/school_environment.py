"""The rules around a safe and good school environment, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis for ``trygt-og-godt-skolemiljoe`` can be run
and give the answers its test cases state. It is no case handling system, and no lawyer has read it.

Children may be suffering. No function here says whether a pupil is safe, how serious a case is, who is to blame or what
would help, and none of them turns a report away. The code opens cases, sends them to the right person, counts days and says
what is missing. Where a person has not answered, the answer is ``person``, never a guess: a missing value (null) is not "no".
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .build_basis import rate
from .fees import _day_off

PERSON = "person"
COVERED = ("primary", "upper_secondary")   # R01
ELSEWHERE = ("training_in_company", "adult_education", "kindergarten")   # R01: other rules hold there
PLAN_EACH = ("what", "when", "who", "evaluate_on")   # R22: what every measure must say


def _day(value: str | None) -> date | None:
    return None if value is None else date.fromisoformat(value)


def _row(basis: Mapping[str, Any], table: str, value: str | None) -> Mapping[str, Any] | None:
    rows = next(t["groups"] for t in basis["lookups"] if t["id"] == table)
    return next((row for row in rows if row["value"] == value), None)


def _working_days_after(day: date, count: int) -> date:
    """The day when so many working days have gone since ``day``; that day itself is not counted."""
    while count:
        day += timedelta(days=1)
        count -= not _day_off(day)
    return day


def _year_after(day: date, years: int) -> date:
    """The same date some years later; 29 February becomes 28 February."""
    leap = (day.month, day.day) == (2, 29)
    return day.replace(year=day.year + years, day=28 if leap else day.day)


def _months_after(day: date, months: int) -> date:
    """The same day number some months later, or the last day of that month (domstolloven § 148)."""
    count = day.year * 12 + day.month - 1 + months
    first = date(count // 12, count % 12 + 1, 1)
    last = date(first.year + first.month // 12, first.month % 12 + 1, 1) - timedelta(days=1)
    return first.replace(day=min(day.day, last.day))


def _until(value: str | None, today: date | None) -> date | None:
    """A day that has come. One after today has not happened yet."""
    day = _day(value)
    return None if day is not None and today is not None and day > today else day


def scope(given: Mapping[str, Any]) -> dict[str, Any]:
    """R01: whom the rules cover, and who is principal and owner there. An unknown kind of school opens a case and asks."""
    where = given["pupil_in"]
    if where in ELSEWHERE:
        return {"rules_apply": False, "next": "guide_to_right_place", "principal_is": None, "owner_is": None}
    owner = {"kommune": "kommune", "fylkeskommune": "fylkeskommune", "private": "school_board"}.get(given["run_by"], PERSON)
    head = {"kommune": "principal", "fylkeskommune": "principal", "private": "daily_leader"}.get(given["run_by"], PERSON)
    return {"rules_apply": True if where in COVERED else PERSON, "next": "open_case" if where in COVERED else "open_case_and_ask", "principal_is": head, "owner_is": owner}


def report(given: Mapping[str, Any]) -> dict[str, Any]:
    """R02, R10 and R11: every report becomes a case. One about the leadership, or one that does not say, never reaches the leadership first."""
    about_leadership = given["about_leadership"]
    to_owner = about_leadership != "no"
    pace = None   # a pupil or a parent has no duty to report, so no pace either
    if given["reporter"] == "employee":
        pace = "directly" if about_leadership == "yes" else "at_once" if given["about_employee"] is not False else "by_seriousness"
    return {"opens_case": True, "goes_to": "school_owner" if to_owner else "principal", "hidden_from_leadership": to_owner, "employee_must_report": pace}


def duty(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R09: who has the duty to follow with, step in and report."""
    row = _row(basis, "who_must_report", given["role"])
    if row is None:
        return {"has_duty": PERSON}
    if row["duty"] == "if_regular":
        return {"has_duty": PERSON if given["regularly_there"] is None else given["regularly_there"]}
    return {"has_duty": row["duty"] == "yes"}


def to_owner(given: Mapping[str, Any]) -> dict[str, Any]:
    """R12 and R13: a case about an employee goes on unless the principal has written why it is clearly groundless; other cases when they are serious."""
    if given["about_employee"]:
        if given["clearly_groundless"] is not True:
            return {"send": True, "missing": []}
        if not given["reason_written"]:
            return {"send": True, "missing": ["reason"]}
    if given["serious"] or given["owner_wants_all"]:
        return {"send": True, "missing": []}
    missing = [name for name in ("about_employee", "serious") if given[name] is None]
    return {"send": PERSON if missing else False, "missing": missing}


def physical(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R08: whom the principal and the employee tell after a physical intervention, and what is written down."""
    before, serious = given["times_before"], given["very_serious"]
    known = serious is True or (before is not None and before + 1 >= rate(basis, "repeated_times", "2026-12-24"))   # V8
    owner = True if known else PERSON if serious is None or before is None else False
    return {"tell": ["principal", "parents"], "tell_owner": owner, "write_down": ["what_happened", "what_was_done", "pupil_view"]}


def nurse(given: Mapping[str, Any]) -> dict[str, Any]:
    """R15: the school nurse and professional secrecy."""
    if given["consent"]:   # with consent the duty to report holds wherever it was learned
        return {"report": "must"}
    if given["learned_in_treatment"] is None:
        return {"report": PERSON}
    if given["learned_in_treatment"]:
        return {"report": "not_without_consent"}
    return {"report": "must"}


def start(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R17: the internal reminder to begin. The law says as soon as possible, so this is never a permission to wait."""
    known, today = _day(given["known_on"]), _day(given["today"])
    started = _until(given["started_on"], today)
    if known is None:
        return {"remind_on": None, "remind_now": started is None}
    remind_on = _working_days_after(known, given["local_days"] or int(rate(basis, "start_days", given["known_on"])))   # V3: the next working day when the owner has set nothing
    return {"remind_on": remind_on.isoformat(), "remind_now": started is None and today is not None and today >= remind_on}


def measures(given: Mapping[str, Any]) -> dict[str, Any]:
    """R21: either the pupil's own word or what the school finds is enough. Something not known goes to a person."""
    both = (given["pupil_says_unsafe"], given["school_finds_unsafe"])
    return {"measures_required": True if True in both else PERSON if None in both else False}


def plan(given: Mapping[str, Any]) -> dict[str, Any]:
    """R22: what the law says a plan must hold, and what the system asks for beside it. A plan with holes never holds a measure back."""
    missing = [] if given["problem"] else ["problem"]
    rows = given["measures"] or []
    missing += [name for name in PLAN_EACH if not rows or any(not row.get(name) for row in rows)]
    ask = [] if given["pupil_view"] in ("heard", "did_not_want_to") else ["pupil_view"]
    ask += [] if given["best_for_pupil"] else ["best_for_pupil"]
    return {"complete": not missing, "missing": missing, "ask_also": ask, "measures_may_start": True}


def measure(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R24: whether a measure can stand in the plan, or needs a decision of its own."""
    row = _row(basis, "measure_types", given["type"])
    if row is None:
        return {"allowed": PERSON, "own_decision": PERSON, "decided_by": PERSON}
    public, private, run_by = row["decided_by"], row["decided_by_private"], given["run_by"]
    by = private if run_by == "private" else public if run_by in ("kommune", "fylkeskommune") or public == private else PERSON
    return {"allowed": row["allowed"], "own_decision": row["own_decision"], "decided_by": by}


def review(given: Mapping[str, Any]) -> dict[str, Any]:
    """R25: the reminder to evaluate, from the day in the plan until somebody has written how it went."""
    planned, today = _day(given["evaluate_on"]), _day(given["today"])
    if _until(given["evaluated_on"], today) is not None:
        return {"remind": False, "days_late": 0}
    if planned is None or today is None:
        return {"remind": True, "days_late": None}
    return {"remind": today >= planned, "days_late": max(0, (today - planned).days)}


def close(given: Mapping[str, Any]) -> dict[str, Any]:
    """R26: what must be there before a person may close a case. The system itself never closes one."""
    word = given["pupil_says_safe"]
    if word == "no":
        return {"may_close": False, "next": "new_measures"}
    if word is None:
        return {"may_close": False, "next": "talk_with_pupil"}
    if not given["evaluated"]:
        return {"may_close": False, "next": "evaluate"}
    if word == "will_not_say" and not given["reason_and_new_date"]:
        return {"may_close": False, "next": "write_reason_and_new_date"}
    return {"may_close": True, "next": "follow_up"} if given["human_agrees"] else {"may_close": False, "next": PERSON}


def tell_home(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R29: who is told. When telling a parent may be dangerous, or nobody has asked, a person decides about the parents."""
    if given["pupil_age"] is None:
        return {"tell": ["pupil"], "a_human_decides": True}
    if given["pupil_age"] >= rate(basis, "adult_age", "2026-12-24"):
        stop = bool(given["pupil_agrees"] and given["danger_if_told"])   # the pupil said yes, but the school knows of a danger
        return {"tell": ["pupil", "parents"] if given["pupil_agrees"] and not stop else ["pupil"], "a_human_decides": stop}
    safe = given["danger_if_told"] is False and not given["care_order"]   # V14: child welfare has taken over the care
    return {"tell": ["pupil", "parents"] if safe else ["pupil"], "a_human_decides": not safe}


def share(given: Mapping[str, Any]) -> dict[str, Any]:
    """R31: a plan or a note goes to the family when a person has read it for facts about others, or when there are none."""
    return {"may_send": given["about_others"] is False or given["read_through"] is True}


def who_to_state(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R33: advice on who can bring the case to the state administrator, who decides it. Nobody is stopped from sending."""
    who, age = given["who"], given["pupil_age"]
    if who in ("pupil", "lawyer"):
        return {"can_report": True}
    if who == "school_employee":
        return {"can_report": False}   # fvl § 12: an employee in the same field cannot act for a party
    if given["written_authority"]:
        return {"can_report": True}
    if who == "child_welfare":
        return {"can_report": PERSON if given["care_order"] is None else given["care_order"]}
    if who == "parent":
        if age is not None and age >= rate(basis, "adult_age", "2026-12-24"):
            return {"can_report": False}
        if given["parental_responsibility"] is False:
            return {"can_report": False}
        return {"can_report": True if age is not None and given["parental_responsibility"] else PERSON}
    return {"can_report": PERSON if who in ("foster_parent", None) else False}


def week(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R34: the same weekday a week after the principal was told, and the day five working days have gone, as Udir counts."""
    raised, today = _day(given["raised_on"]), _day(given["today"])
    if raised is None:
        return {"week_passed": False, "from_day": None, "at_latest": None, "may_send_now": True}
    from_day = raised + timedelta(weeks=int(rate(basis, "wait_before_state", given["raised_on"])))
    counted = _working_days_after(raised, int(rate(basis, "wait_working_days", given["raised_on"])))
    return {"week_passed": None if today is None else today >= from_day, "from_day": from_day.isoformat(),
            "at_latest": max(from_day, counted).isoformat(), "may_send_now": True}


def order(given: Mapping[str, Any]) -> dict[str, Any]:
    """R36: the deadline in the state administrator's decision, and whether a coercive fine is running on the day asked about."""
    deadline, done, today = _day(given["deadline"]), _day(given["done_on"]), _day(given["today"])
    if deadline is None or today is None:
        return {"overdue": None, "fine_runs": False if given["fine_set"] is False else PERSON}
    open_still = done is None or done > today
    overdue = open_still and today > deadline
    reached = overdue and today > (_day(given["fine_from_deadline"]) or deadline)
    if given["fine_set"] is False or not reached:
        return {"overdue": overdue, "fine_runs": False}
    return {"overdue": overdue, "fine_runs": PERSON if given["fine_set"] is None or given["impossible"] else True}


def _may_complain(basis: Mapping[str, Any], given: Mapping[str, Any]) -> bool | str:
    """R37: the pupil, a parent with responsibility for a pupil under 18, and whoever acts for them. Others may be a party themselves."""
    who, age = given["who"], given["pupil_age"]
    if who in ("pupil", "lawyer"):
        return True
    if who == "school_employee":   # fvl § 12: cannot act for a party, but may be a party
        return PERSON
    if who is not None and given["written_authority"]:
        return True
    if who != "parent":
        return PERSON
    if given["parental_responsibility"] is False or (age is not None and age >= rate(basis, "adult_age", "2026-12-24")):
        return False
    return True if age is not None and given["parental_responsibility"] else PERSON


def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R37: three weeks from the day the decision arrived, moved past days off. The school and its owner cannot complain."""
    if given["who"] in ("principal", "school_owner"):
        return {"may_complain": False, "by": None, "in_time": None, "too_old": None}
    arrived, sent, decided = _day(given["arrived"]), _day(given["sent"]), _day(given["decided"])
    by = None
    if arrived is not None:
        by = arrived + timedelta(weeks=int(rate(basis, "complaint_weeks", given["arrived"])))
        while _day_off(by):
            by += timedelta(days=1)
    too_old = None if sent is None or decided is None else sent > _year_after(decided, int(rate(basis, "complaint_last_years", given["decided"])))
    return {"may_complain": _may_complain(basis, given), "by": None if by is None else by.isoformat(),
            "in_time": None if by is None or sent is None else sent <= by, "too_old": too_old}


def event(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """What happens around a case, each with the rule it follows."""
    given = {**dict.fromkeys(("involved", "reason_written", "reporter", "may_be_told", "received", "change", "from_nurse_or_doctor", "also_between_pupils")), **given}
    what = given["what"]
    if what == "asks_for_score_or_ranking":   # R03
        return {"allowed": False}
    if what == "wants_to_turn_report_away":   # R02
        return {"allowed": False}
    if what == "new_report_after_closing":   # R26
        return {"opens_case": True}
    if what == "long_time_without_news":   # R26
        return {"closed_by_system": False}
    if what == "family_withdraws":   # R26, V7
        return {"case_stays_open": True, "goes_to": PERSON}
    if what == "someone_in_danger_now":   # R16
        return {"show_emergency_number": True, "case_opened_too": True}
    if what == "worry_about_care_at_home":   # R16
        return {"child_welfare_question": True, "report_to_principal_too": True}
    if what == "case_leader_is_involved":   # R14
        return {"goes_to": PERSON if given["involved"] is None else "school_owner" if given["involved"] else "principal"}
    if what == "employee_wants_to_investigate_first":   # R10
        return {"allowed": False}
    if what == "wants_to_wait_with_investigation":   # R17
        return {"reason_needed": not given["reason_written"]}
    if what == "talk_without_parents_consent":   # R19
        return {"allowed": True}
    if what == "pupil_does_not_want_to_talk":   # R19, R21
        return {"must_talk": False, "case_stays_open": True}
    if what == "suspected_pupil":   # R19
        return {"must_be_heard": True}
    if what == "first_answer":   # R04, R30
        return {"receipt_at_once": True, "tell_about_state_administrator": given["reporter"] in ("pupil", "parent"), "tell_about_pupil": given["reporter"] == "pupil" or (given["reporter"] == "parent" and given["may_be_told"] is True)}
    if what == "interim_reply":   # R04
        received = _day(given["received"])
        return {"by": None if received is None else _months_after(received, int(rate(basis, "interim_months", given["received"]))).isoformat()}
    if what == "pupil_changes_school":   # R27
        return {"old_school_case": {"for_a_while": "stays_open", "for_good": PERSON}.get(given["change"], PERSON), "new_school_has_duty": True}
    if what == "state_asks_for_information":   # R35
        return {"send_all": True, "consent_needed": given["from_nurse_or_doctor"] is not False}
    if what == "about_the_building":   # R38
        only = given["also_between_pupils"] is False
        return {"building_track": True, "opens_case": not only}
    if what == "numbers_to_council":   # R39
        return {"with_names": False, "rank_schools": False}
    raise ValueError(f"no rule for {what}")


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    with_basis = {"duty": duty, "physical": physical, "start": start, "measure": measure, "tell_home": tell_home, "who_to_state": who_to_state, "week": week, "complaint": complaint,
                  "event": event}
    if kind in with_basis:
        return with_basis[kind](basis, given)
    alone = {
        "scope": scope, "report": report, "to_owner": to_owner, "nurse": nurse, "measures": measures, "plan": plan,
        "review": review, "close": close, "share": share, "order": order,
    }
    if kind not in alone:
        raise ValueError(f"unknown kind of test: {kind}")
    return alone[kind](given)
