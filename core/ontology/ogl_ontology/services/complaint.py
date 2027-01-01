"""The rules around a complaint on a kommune's decision, as code (issue #191).

A reference like ``alcohol_licence.py``: it shows that the draft rules in the build basis can be run and give the answers
its test cases state. It is no case handling system, and no lawyer has read it.

Whether a complaint is right is always a person's judgement, and so is whether a late one is let in, whether a decision
waits, and whether costs were necessary. What is computed here is what surrounds the judgement: the last day, who decides
the complaint, what is missing, who must have a letter, who may not take part, and where the case goes next.

The time limits are read from the basis (``rate``). Who decides, and which time limit applies, is read from its table of
decisions (``lookups``), so that a kommune can add a kind of decision without touching the code.
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .build_basis import rate
from .fees import _day_off


def _group(basis: Mapping[str, Any], decision: str) -> Mapping[str, Any]:
    """The row for one kind of decision. A kind that is not there is an error, never the general rule by default."""
    table = next(x for x in basis["lookups"] if x["id"] == "decision_kinds")
    for group in table["groups"]:
        if group["value"] == decision:
            return group
    raise ValueError(f"{decision}: not in the table of decisions")


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month (domstolloven § 148)."""
    years, month = divmod(day.month - 1 + count, 12)
    year = day.year + years
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def _next_working_day(day: date) -> date:
    """R13: a deadline that ends on a Saturday, Sunday or public holiday moves to the next working day."""
    while _day_off(day):
        day += timedelta(days=1)
    return day


# --- the time limit -----------------------------------------------------------------------------------------------------

def _length(basis: Mapping[str, Any], group: Mapping[str, Any], day: date) -> timedelta:
    """R11: the length of the time limit for this kind of decision."""
    parameter = next(p for p in basis["parameters"] if p["id"] == group["time_limit"])
    value = int(rate(basis, parameter["id"], day.isoformat()))
    return timedelta(days=value) if parameter["unit"] == "dager" else timedelta(weeks=value)


def _last_day(basis: Mapping[str, Any], given: Mapping[str, Any]) -> tuple[date | None, str]:
    """R11 to R14: the last day to complain and "system", or no day and what is waited for."""
    group = _group(basis, given["decision"])
    # R12: the letter came, the decision was announced, or someone got to know of it, in that order
    start = given.get("arrived_on") or given.get("announced_on") or given.get("learned_on")
    if group.get("starts_when") == "knew_enough":   # R12: health and care: the day the person knew enough to complain, when someone has set it
        start = given.get("learned_on") or start
    longer = date.fromisoformat(given["extended_to"]) if given.get("extended_to") else None
    if group["time_limit"] is None or start is None:
        return (longer, "system") if longer else (None, "person")
    first = date.fromisoformat(start)
    last = _next_working_day(first + _length(basis, group, first))
    if longer:   # R17: a person gave a longer time limit. That can only be done before the first one ended
        if given.get("extended_on") and date.fromisoformat(given["extended_on"]) > last:
            return None, "person"
        last = longer
    asked = given.get("asked_for_reasons_on")
    missing = True if group.get("own_complaint_rules") else given.get("reasons_were_missing")   # R12: § 24 second paragraph
    if asked and date.fromisoformat(asked) <= last and missing is not False:   # R12: a new time limit runs when the reasons have come
        if missing is None:
            return None, "person"
        if given.get("reasons_arrived_on") is None:
            return None, "waits_for_reasons"
        again = date.fromisoformat(given["reasons_arrived_on"])
        last = max(last, _next_working_day(again + _length(basis, group, again)))
    if given.get("gives_someone_else_a_right") and not longer:   # R14: the time limit of others ends at the latest here
        if given.get("decided_on") is None:
            return None, "person"
        made = date.fromisoformat(given["decided_on"])
        last = min(last, _next_working_day(_months(made, int(rate(basis, "others_latest", given["decided_on"])))))
    return last, "system"


def complaint_deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    last, by = _last_day(basis, given)
    return {"by": last.isoformat() if last else None, "handled_by": by}


def in_time(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R15, R17, R18: sent by the last day is enough. A late complaint goes to a person, and after a year it is no complaint case."""
    last, by = _last_day(basis, given)
    if by == "person" or given.get("sent_on") is None:
        return {"in_time": None, "next": "person"}
    sent = date.fromisoformat(given["sent_on"])
    made = given.get("decided_on")   # without it nobody knows whether a year has passed, so a late complaint goes to a person
    a_year = _months(date.fromisoformat(made), 12 * int(rate(basis, "latest_after_decision", made))) if made else date.max
    if _group(basis, given["decision"]).get("own_complaint_rules"):   # R18: forvaltningsloven § 31 does not hold for a place in a kindergarten
        a_year = date.max
    if last is None or sent <= last:   # a complaint sent while the reasons are waited for is not late
        return {"in_time": True, "next": "person" if sent > a_year else "handle"}   # V5
    return {"in_time": False, "next": "reversal_review" if sent > a_year else "person"}


def send_again(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R16: a complaint that never arrived is sent again within a week. No time limit in the table is shorter than that."""
    known = date.fromisoformat(given["knew_it_was_lost_on"])
    return {"by": _next_working_day(known + timedelta(weeks=int(rate(basis, "send_again", given["knew_it_was_lost_on"])))).isoformat()}


# --- receiving the complaint --------------------------------------------------------------------------------------------

def may_complain(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R01, R02, R05: what it is about, and who complains. Only the clear cases are answered here."""
    row = _special(basis, given)
    tell = given["about"] not in ("decision", "final_answer_from_appeal_body") and bool(row.get("complaint_without_decision"))   # R02, pasient- og brukerrettighetsloven § 7-2
    return {"next": _may_complain(row, given), "tell_about_complaint_without_decision": tell}


def _may_complain(row: Mapping[str, Any], given: Mapping[str, Any]) -> str:
    if given["about"] in ("place_to_settle", "programme_given_to_another", "help_given_to_another", "municipal_plan", "plan_stopped",
                          "final_answer_from_appeal_body"):   # R01
        return "explain_no_right"
    if given["about"] != "decision":   # R02: how a service is done, or something nobody can place
        return "person"
    return "handle" if given["who"] == "party" and not row.get("check_right_to_complain") else "person"   # R05


def wrong_place(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R04: the complaint goes to the one who made the decision, and the sender is told."""
    direct = _group(basis, given["decision"]).get("sent_straight_to_body", False)   # an emergency decision (barnevernsloven § 14-23)
    right = "welfare_board" if direct else "decision_maker"
    return {"send_to": None if given["received_by"] == right else right, "tell_it_moved": given["received_by"] != right}


def _special(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Mapping[str, Any]:
    """The row in the table when the kind of decision is known, or nothing: then the general rules hold."""
    return _group(basis, given["decision"]) if given.get("decision") else {}


def complete(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R10: which decision, which change, and who sends it, or what the table says. Nothing is rejected before a deadline to mend it."""
    needed = _special(basis, given).get("must_have", ["decision", "change", "signature"])
    has = set(given["has"]) | ({"signature"} if given.get("logged_in") else set())
    missing = [name for name in needed if name not in has]
    if not missing:
        return {"missing": [], "next": "handle"}
    return {"missing": missing, "next": "person" if given.get("deadline_to_mend_passed") else "set_deadline"}


def representative(given: Mapping[str, Any]) -> dict[str, Any]:
    """R06: who may complain for another, and whether a written authority is needed."""
    if given["kind_of_helper"] == "legal_representative":   # a parent, a guardian or the one who decides for a patient: a person checks the role
        return {"accepted": None, "missing": []}
    if given["employee_in_same_field"] or given["kind_of_helper"] == "person" and not given["adult"]:
        return {"accepted": False, "missing": []}
    if given["kind_of_helper"] == "organisation" and not given["is_member"]:
        return {"accepted": False, "missing": []}
    if given["kind_of_helper"] != "lawyer" and not given["written_authority"]:
        return {"accepted": False, "missing": ["written_authority"]}
    return {"accepted": True, "missing": []}


def letters_to(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R06, R07: who must have the letters in the case. In a health matter a person decides it for those between 12 and 18."""
    if _special(basis, given).get("own_letter_rules") and 12 <= given["age"] < 18:
        return {"letters_to": None}
    if given["age"] < 18:
        first = ["guardian"] + (["child"] if given["age"] >= 15 else [])   # V7
    else:
        first = ["complainant"]
    if not given.get("helper"):
        return {"letters_to": first}
    asked = {"both": ["helper", *first], "only_me": first}   # the person chooses
    return {"letters_to": asked.get(given.get("wants_letters"), ["helper"] + (["child"] if "child" in first else []))}


# --- the kommune looks again --------------------------------------------------------------------------------------------

def ready(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R08, R19, R22, R23: what must be done before the complaint is decided or sent on."""
    done, needed = given["done"], []
    if given.get("other_party"):
        needed += ["other_party_told", "other_party_deadline_passed"]
    if _special(basis, given).get("ask_owner"):   # a complaint on admission to a kindergarten is always put to its owner
        needed.append("owner_has_answered")
    if given.get("new_facts_from_others"):
        needed.append("facts_shown_to_complainant")
    if given.get("child_is_party"):
        needed.append("child_could_speak")
    if given.get("asks_to_wait"):
        needed.append("answer_on_waiting")
    missing = [name for name in needed if name not in done]
    return {"missing": missing, "may_be_decided": not missing}


def after_second_look(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R25: what follows from what the caseworker found."""
    if given["found"] == "rejects" and _special(basis, given).get("rejected_goes_on"):   # admission to a kindergarten
        return {"new_decision": False, "send_on": True, "ask_complainant": False}
    return {
        "agrees": {"new_decision": True, "send_on": False, "ask_complainant": False},
        "agrees_partly": {"new_decision": True, "send_on": False, "ask_complainant": True},   # V9
        "keeps_decision": {"new_decision": False, "send_on": True, "ask_complainant": False},
        "rejects": {"new_decision": True, "send_on": False, "ask_complainant": False},   # R26: to reject is a decision of its own
    }[given["found"]]


def appeal_body(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R27: who decides the complaint. The table names the body, and the general rule asks who made the decision."""
    group = _group(basis, given["decision"])
    if group["decided_by"] != "own_board":
        return {"decided_by": group["decided_by"]}
    return {"decided_by": {
        "administration": "own_board",
        "council": group.get("when_council_decided", "ministry"),
        "host_municipality": "board_of_delegating_municipality",
        "company": "company_board",
        "company_top_body": "ministry",
    }[given["made_by"]]}


def may_take_part(given: Mapping[str, Any]) -> dict[str, Any]:
    """R29: someone who prepared or made the decision may look again, but not work for the kommune's own appeal body."""
    if given["stage"] == "second_look":
        return {"may_take_part": True}
    return {"may_take_part": not (given["worked_on_decision"] or given["boss_worked_on_decision"])}


def after_final_answer(given: Mapping[str, Any]) -> dict[str, Any]:
    """R35: an answer from the appeal body is final. A rejection can be appealed, with exceptions."""
    if given["result"] != "rejected" or given["first_also_rejected"] or given["first_found_it_could_be_handled"]:
        return {"may_complain": False, "goes_to": None}
    if given["decided_by"] == "ministry":   # the King in Council would be next, and does not take such complaints
        return {"may_complain": False, "goes_to": None}
    next_body = {"own_board": "state_administrator", "state_administrator": "superior_state_body"}.get(given["decided_by"])
    return {"may_complain": True, "goes_to": next_body} if next_body else {"may_complain": None, "goes_to": "person"}


def costs(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R36, R37: who decides the claim, and whether it came in time. Whether the costs were necessary is for a person."""
    if given["result"] in ("not_changed", "changed_against"):   # only a change in favour of the one who claims
        return {"tell_about_right": False, "in_time": None, "next": None, "decided_by": None}
    by = _next_working_day(date.fromisoformat(given["told_on"]) + timedelta(weeks=int(rate(basis, "claim_costs", given["told_on"]))))
    claimed = given.get("claimed_on")
    ok = date.fromisoformat(claimed) <= by if claimed else None
    return {"tell_about_right": True, "in_time": ok, "next": None if ok is None else "handle" if ok else "person",   # R37: late is for a person
            "decided_by": "decision_maker" if given["changed_by"] == "decision_maker" else "appeal_body"}


# --- deadlines for the kommune and the appeal body ----------------------------------------------------------------------

def deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """The last day of the other deadlines around a complaint."""
    what, start = given["what"], given["from"]
    day = date.fromisoformat(start)

    def of(name: str) -> int:
        return int(rate(basis, name, start))

    if what == "answer_access_request":   # R40: working days only
        left = of("access_request")
        while left:
            day += timedelta(days=1)
            left -= not _day_off(day)
        return {"by": day.isoformat()}
    if what == "own_goal":   # R21: the goal the kommune has set itself. It is no deadline in the law, so it does not move
        return {"by": (day + timedelta(weeks=given["goal_weeks"])).isoformat()}
    if what == "decide_building_complaint":   # R21: shorter when the decision waits
        length = of("building_decide_waiting" if given.get("decision_waits") else "building_decide")
        return {"by": _next_working_day(day + timedelta(weeks=length)).isoformat()}
    ends = {
        "interim_reply": lambda: _months(day, of("interim_reply")),   # R20, V6: does not move
        "send_on_building_complaint": lambda: _next_working_day(day + timedelta(weeks=of("building_send_on"))),   # R21
        "tell_about_worse_result": lambda: _months(day, of("worse_result")),   # R33, V6
        "claim_costs": lambda: _next_working_day(day + timedelta(weeks=of("claim_costs"))),   # R37
        "complain_to_ombud": lambda: _months(day, 12 * of("ombud")),   # R35, V6
        "remind_about_digital_letter": lambda: day + timedelta(weeks=of("digital_reminder")),   # R38
    }
    return {"by": ends[what]().isoformat()}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    with_basis = {"may_complain": may_complain, "time_limit": complaint_deadline, "in_time": in_time, "send_again": send_again, "wrong_place": wrong_place, "complete": complete,
                  "letters": letters_to, "ready": ready, "second_look": after_second_look, "appeal_body": appeal_body, "costs": costs, "deadline": deadline}
    alone = {"helper": representative, "take_part": may_take_part, "final": after_final_answer}
    if kind in with_basis:
        return with_basis[kind](basis, given)
    if kind not in alone:
        raise ValueError(f"unknown kind of test: {kind}")
    return alone[kind](given)
