"""The rules around individually adapted teaching (individuelt tilrettelagt opplæring), as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis can be run and give the answers its test
cases state. It is no case handling system, and no lawyer has read it.

Whether a pupil needs help, which help, and what is best for the pupil is always a person's judgement (R15). No function
here proposes an answer to it, gives a score or compares pupils. What is computed is what surrounds the judgement: who is
asked for consent, what is missing in a case, a letter or a plan, how many hours were not given, and the last days.

A missing fact is never read as no or as zero (R09): the answer is then only ``waits_for`` with the names of the facts.
Which facts each question needs, and which parts a document must hold, is read from the tables of the basis (``lookups``).
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Callable, Iterable, Mapping
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .build_basis import rate
from .fees import _day_off

Answer = dict[str, Any]


def _rows(basis: Mapping[str, Any], table: str) -> dict[str, Mapping[str, Any]]:
    return {row["value"]: row for row in next(x for x in basis["lookups"] if x["id"] == table)["groups"]}


def _number(basis: Mapping[str, Any], name: str) -> int:
    """An age, a ceiling or a time limit from the basis. None has more than one value, so any day will do."""
    return int(rate(basis, name, "2026-12-30"))


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month (domstolloven § 148)."""
    years, month = divmod(day.month - 1 + count, 12)
    return date(day.year + years, month + 1, min(day.day, monthrange(day.year + years, month + 1)[1]))


def _working_day(day: date) -> date:
    while _day_off(day):
        day += timedelta(days=1)
    return day


def _missing(given: Mapping[str, Any], *names: str) -> Answer | None:
    """R09: what must be known before the question can be answered, or ``None`` when all of it is."""
    waits_for = [n for n in names if given.get(n) is None]
    return {"waits_for": waits_for} if waits_for else None


def _without(wanted: Iterable[str], held: Iterable[str]) -> list[str]:
    return [part for part in wanted if part not in held]


# --- who ----------------------------------------------------------------------------------------------------------------

def group(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R01: the right a group of pupils has."""
    return {"right": _rows(basis, "groups")[given["group"]]["right"]}


def who_decides(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R02: the kommune or the county, where the pupil lives."""
    row = _rows(basis, "groups")[given["group"]]
    if row["right"] != "whole_chapter":
        return {"decides": "not_this_right"}
    if row["decides"] == "ministry":   # a Norwegian school abroad
        return {"decides": "ministry"}
    if given["lives_in"] != "home":   # §§ 28-3 to 28-5 give the county the schools for these, and say nothing of private schools
        return {"decides": "person" if given["group"] == "private_school_act" else "county_of_the_place"}
    if row["decides"] == "by_level":
        return _missing(given, "level") or {"decides": "kommune" if given["level"] == "primary" else "county"}
    return {"decides": row["decides"]}


def request(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R03: a request is registered whatever the school thinks of it."""
    known = given["asked_by"] in ("family", "school")
    return {"registered": True, "send_on": given["sent_to"] == "wrong_place", "next": "case_starts" if known else "ask_family_first",
            "must_end_in_decision": known}


def consent(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R05: who is asked, by the age on the day of the consent."""
    if given["age"] >= _number(basis, "consent_age"):
        return _missing(given, "understands") or {"asks": ["pupil"] if given["understands"] == "yes" else ["person_finds_out"]}
    return _missing(given, "child_welfare_decides") or {
        "asks": ["child_welfare_service", "foster_parents_or_institution"] if given["child_welfare_decides"] else ["parents"]}


def letters(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R28: who has the letter. A pupil of 15 to 17 has it too, whoever acts for them (forvaltningsloven § 27)."""
    young = _number(basis, "consent_age") <= given["age"] < _number(basis, "adult_age")
    if given["representative"]:
        return {"sent_to": [*(["pupil"] if young else []), "representative"]}
    if given["age"] >= _number(basis, "adult_age"):
        return {"sent_to": ["pupil"]}
    waits = _missing(given, "child_welfare_decides")
    if waits:
        return waits
    guardians = ["child_welfare_service", "foster_parents_or_institution"] if given["child_welfare_decides"] else ["parents"]
    return {"sent_to": [*(["pupil"] if young else []), *guardians]}


# --- before the decision ------------------------------------------------------------------------------------------------

def to_ppt(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R06, R07, R10: whether the case needs an expert assessment, and whether it may be sent."""
    if not given["asks_for"]:   # nobody has said yet what the pupil needs
        return {"waits_for": ["asks_for"]}
    if "adapted_teaching" not in given["asks_for"]:
        return {"needs_ppt": False}
    waits = _missing(given, "consent", "all_agree")
    if waits:
        return waits
    stops = [name for name, stop in (("disagreement", not given["all_agree"]), ("consent", not given["consent"]),
                                     ("person_talks_with_pupil", given.get("pupil_disagrees"))) if stop]   # R07
    return {"needs_ppt": True, "sees_needs_together": len(set(given["asks_for"])) > 1, "may_send": not stops, "stops": stops}


def ppt_waiting(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R11: a warning to the leader. It is no time limit in the law."""
    warn_on = _months(_day(given["sent"]), _number(basis, "ppt_warning"))
    reason = given.get("reason")
    accepted = "ask_for_reason" if reason is None else "no" if reason in ("too_few_people", "money") else "person_judges"
    return {"warn_on": warn_on.isoformat(), "warn": _day(given["today"]) >= warn_on, "reason_accepted": accepted}


def assessment(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R12: which parts the expert assessment lacks. What it says is never judged here."""
    table = _rows(basis, "assessment_parts")
    holds = {"always": True, "not_enough_benefit": not given["enough_benefit"], "other_competence": given["other_competence"], "other_rights": given["other_rights"]}
    wanted = [part for part, row in table.items() if row["required"] and holds[row["when"]]]
    advised = [part for part, row in table.items() if not row["required"] and holds[row["when"]]]
    missing = _without(wanted, given["contains"])
    return {"complete": not missing, "missing_parts": missing, "ask_ppt_about": _without(advised, given["contains"])}


def ready(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R16: whether a person may decide now. What the answer becomes is theirs."""
    stops = ["no_authority"] if given.get("authority_set") is False else []   # R02: nobody has been given the task of deciding
    if given["pupil_heard"] not in ("heard", "chose_not_to"):
        stops.append("pupil_view")
    if not given["family_took_part"]:
        stops.append("family_view")
    if given["needs_ppt"]:
        waits = _missing(given, "assessment_complete", "all_agree", "consent")
        if waits:
            return waits
        if not given["assessment_complete"]:
            stops.append("assessment")
        if not given["all_agree"]:
            stops.append("disagreement")
        if not given["consent"]:
            stops.append("consent" if given["answer"] != "no" else "person_asks_family")   # yes, or yes to a part of it
        if given.get("pupil_disagrees"):   # R07: a pupil under 15
            stops.append("person_talks_with_pupil")
    return {"may_decide": not stops, "stops": stops}


def departure(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R17: a decision that departs from the assessment needs one kind of reason, written in the decision."""
    if given["follows_ppt"]:
        return {"may_continue": True, "stops": []}
    waits = _missing(given, "reason", "explained_in_decision")
    if waits:
        return waits
    stops = [] if given["reason"] == "enough_benefit_another_way" else ["reason_not_allowed"]
    if not given["explained_in_decision"]:
        stops.append("not_explained")
    return {"may_continue": not stops, "stops": stops}


def renewal(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R25: whether a new assessment and a new decision are needed on a day."""
    if given["need"] == "no_longer":   # a person has found that the help is not needed. The family can always ask again (R03)
        return {"new_assessment": "no", "new_decision": "no"}
    on, valid_to = _day(given["on"]), given["assessment_valid_to"]
    beyond = given["need"] == "changed_beyond_decision"
    if given["change"] == "upper_secondary" or beyond:
        new_assessment = "yes"
    elif valid_to == "not_stated":
        new_assessment = "person_judges"
    else:
        new_assessment = "yes" if on > _day(valid_to) else "no"
    new_decision = new_assessment == "yes" or given["change"] != "same_school" or on > _day(given["decision_ends"])
    return {"new_assessment": new_assessment, "new_decision": "yes" if new_decision else "no"}


def start_in_time(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R26: counted backwards from the day the decision ends."""
    start_by = _day(given["decision_ends"]) - timedelta(weeks=given["ppt_weeks"] + given["decision_weeks"])
    return {"start_by": start_by.isoformat(), "late": _day(given["today"]) > start_by}


# --- the decision -------------------------------------------------------------------------------------------------------

def decision(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R18, R19, R21: which parts the letter lacks for one right."""
    table = _rows(basis, "decision_parts")
    row, special = table[given["right"]], _rows(basis, "special_parts")
    says_yes = given["answer"] in ("yes", "partly")
    in_hours = says_yes and row["amount_in_hours"]
    waits = _missing(given, "amount_as") if in_hours else None
    if waits:
        return waits
    wanted = [*table["every_decision"]["parts"], *(row["parts"] if says_yes else []), *(special[s]["part"] for s in given["special"])]
    held = [part for part in given["contains"] if part != "amount" or not in_hours or given["amount_as"] == "hours"]   # R19: a word is no amount
    missing = _without(wanted, held)
    return {"complete": not missing, "missing_parts": missing}


def total_hours(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R19, R24: fewer hours than other pupils takes a decision of its own."""
    if given["hours"] >= given["ordinary_hours"]:
        return {"allowed": True}
    return _missing(given, "exemption_decision") or {"allowed": given["exemption_decision"]}


def teacher(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R20: whether the requirement or an exception in the decision is met. A person has judged each fact."""
    if given["exception"] == "none":
        waits = _missing(given, "teacher_education", "subject_competence")
        if waits:
            return waits
        missing = [] if given["teacher_education"] else ["teacher_education"]
        missing += ["subject_competence"] if given["subject_competence"] == "no" else []
        return {"may_teach": not missing, "missing_parts": missing}
    needs = {"teacher_education": ("other_higher_education", "better_for_pupil"), "subject": ("teacher_education", "concrete_assessment")}[given["exception"]]
    needs = (*needs, "exception_in_decision", "ppt_described_competence")
    waits = _missing(given, *needs)
    if waits:
        return waits
    missing = [n for n in needs if not given[n]]
    return {"may_teach": not missing, "missing_parts": missing}


def extra_hours(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R22: the ceiling for hours on top of the ordinary timetable. How many the pupil needs is a person's judgement."""
    right = given["sight"] == "blind_or_very_low" and given["training"] in ("braille", "technical_aids", "mobility") and given["level"] in ("primary", "upper_secondary")
    most = _number(basis, "extra_hours_primary" if given["level"] == "primary" else "extra_hours_upper") if right else 0
    return {"most": most, "within": given["hours"] <= most}


def other_place(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R23: teaching away from the school. Whether it is best for the pupil is a person's judgement."""
    young = given["age"] < _number(basis, "adult_age")
    names = ["pupil_consent", *(["parents_consent"] if young else []), "ppt_recommends", "reason_in_decision"]
    waits = _missing(given, *names)
    if waits:
        return waits
    stops = [n for n in names if not given[n]]
    return {"may_decide": not stops, "stops": stops}


def exemption(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R24: being freed from the duty to attend, wholly or in part."""
    if given["level"] != "primary":
        return {"may_decide": False, "stops": ["only_in_primary_school"]}
    names = ("told_what_it_means", "parents_consent", "pupil_consent", "assessment_exists", "good_for_pupil")
    waits = _missing(given, *names)
    if waits:
        return waits
    stops = [n for n in names if not given[n]]
    return {"may_decide": not stops, "stops": stops}


# --- after the decision -------------------------------------------------------------------------------------------------

def plan(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R30: which plans are needed, and whether the individual plan may be used."""
    needed = ["individual_plan"] if "adapted_teaching" in given["rights"] else []
    if "mobility" in given["rights"] or "technical_aids" in given["rights"]:
        needed.append("training_plan")
    if "individual_plan" not in needed:
        return {"needed": needed}
    waits = _missing(given, "decision_made", "contains", "same_as_decision")
    if waits:
        return waits
    missing = _without(_rows(basis, "decision_parts")["individual_plan"]["parts"], given["contains"])
    return {"needed": needed, "may_use": given["decision_made"] and given["same_as_decision"] and not missing, "missing_parts": missing}


def hours(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R31: hours that should have been given by now and were not."""
    gone = max(Fraction(0), Fraction(str(given["hours_planned_so_far"])) - Fraction(str(given["hours_given"])))
    return {"missing_hours": int(gone) if gone.denominator == 1 else float(gone), "make_a_plan": gone > 0}


def change_school(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R32: what the old school may share."""
    if given["shares"] == "necessary_for_schooling":
        return {"may_share": True}
    return _missing(given, "agreed") or {"may_share": given["agreed"]}


def report(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R33: the yearly report."""
    missing = _without(_rows(basis, "decision_parts")["yearly_report"]["parts"], given["contains"])
    done = not missing and given["shared"]
    return {"done": done, "missing_parts": missing, "tell_leader": not done and _day(given["today"]) > _day(given["report_by"])}


def grades(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R34: being freed from a grade in one subject. In upper secondary the adapted teaching may be in any subject, but only one grade can go."""
    source = "individual_plan" if given["adapted_in_subject"] == "yes" and given["goals"] == "own_goals" else "curriculum"
    if given["level"] == "upper_secondary":
        may = given["adapted_in_subject"] != "no" and given["subject"] == "second_written_norwegian"
    else:   # adults in preparatory training follow the rules for the primary school (opplæringsforskrifta § 15-15)
        may = given["adapted_in_subject"] == "yes"
    if not (may and given["asked"]):
        return {"exempt": "no", "assessed_from": source}
    return {"exempt": "yes" if given["told_what_it_means"] else "tell_first", "assessed_from": source}


# --- time limits and complaints -----------------------------------------------------------------------------------------

def _complaint_deadline(basis: Mapping[str, Any], arrived: str) -> date:
    return _working_day(_day(arrived) + timedelta(weeks=_number(basis, "complaint")))


def deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R29, R35, R40: the last day. The interim reply does not move when it ends on a day off (V6)."""
    if given["what"] == "interim_reply":
        by = _months(_day(given["from"]), _number(basis, "interim_reply"))
    elif given["what"] == "complaint":
        by = _complaint_deadline(basis, given["from"])
    else:
        by = _working_day(_day(given["from"]) + timedelta(weeks=_number(basis, "claim_costs")))
    return {"by": by.isoformat()}


def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R36, R37: where a complaint goes. A late one is never turned away by the system."""
    if given["about"] == "help_not_given":
        return {"in_time": "no_limit", "goes_to": "body_that_decided", "missing_parts": []}
    waits = _missing(given, "decided", "arrived", "sent", "names_decision", "says_what_to_change", "signed")
    if waits:
        return waits
    missing = [n for n in ("names_decision", "says_what_to_change", "signed") if not given[n]]
    sent = _day(given["sent"])
    too_old = sent > _months(_day(given["decided"]), 12 * _number(basis, "latest_complaint"))
    if sent <= _complaint_deadline(basis, given["arrived"]):
        return {"in_time": "yes", "goes_to": "person_judges" if too_old else "body_that_decided", "missing_parts": missing}   # the letter came very late
    return {"in_time": "no", "goes_to": "not_as_a_complaint" if too_old else "person_judges", "missing_parts": missing}


def second_look(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R38: where the case goes after the body has looked at its own decision again."""
    return {"goes_to": {"full": "closed", "part": "ask_family", "none": "state_administrator"}[given["family_was_right"]]}


KINDS: dict[str, Callable[[Mapping[str, Any], Mapping[str, Any]], Answer]] = {
    f.__name__: f for f in (group, who_decides, request, consent, letters, to_ppt, ppt_waiting, assessment, ready, departure, renewal, start_in_time, decision,
                            total_hours, teacher, extra_hours, other_place, exemption, plan, hours, change_school, report, grades, deadline, complaint, second_look)}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> Answer:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind not in KINDS:
        raise ValueError(f"unknown kind of test: {kind}")
    return _missing(given, *_rows(basis, "needed_facts")[kind]["needs"]) or KINDS[kind](basis, given)
