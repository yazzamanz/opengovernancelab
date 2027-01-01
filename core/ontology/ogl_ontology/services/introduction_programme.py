"""The rules around the introduction programme for newly arrived refugees (introduksjonsprogrammet), as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis can be run and give the answers its test
cases state. It is no case handling system, and no lawyer has read it.

Which goal a person should have, whether a reason is good enough, whether to stop a programme and who was to blame for a
wrong payment are a person's judgement. No function here proposes an answer to them. What is computed is what surrounds
them: which rules apply from the dates of the case, who is in the group, how long, how much, how many days, and by when.

A missing fact is never read as no or as zero: the answer is then only ``waits_for`` with the names of the facts. Which
facts each question needs, and every date, length and list, is read from the tables of the basis (``lookups``) and its
``parameters``. The numbers of the rules stand in the basis too, so the comments here name rules by their title.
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
Given = Mapping[str, Any]


def _rows(basis: Given, table: str) -> dict[str, Mapping[str, Any]]:
    return {row["value"]: row for row in next(x for x in basis["lookups"] if x["id"] == table)["groups"]}


def _number(basis: Given, name: str) -> Any:
    """An age, a ceiling or a time limit from the basis. Only the base amount has more than one value, so any day will do."""
    return rate(basis, name, "2026-12-30")


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _from(basis: Given, what: str, day: str) -> bool:
    """Whether a day is on or after the day a rule changes. The guidance reads «etter 1. januar» as from and including."""
    return day >= _rows(basis, "cut_off_dates")[what]["date"]


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month (domstolloven § 148)."""
    years, month = divmod(day.month - 1 + count, 12)
    return date(day.year + years, month + 1, min(day.day, monthrange(day.year + years, month + 1)[1]))


def _working_day(day: date) -> date:
    while _day_off(day):
        day += timedelta(days=1)
    return day


def _add_working_days(day: date, count: int) -> date:
    """The last of ``count`` working days that come after ``day``."""
    while count:
        day += timedelta(days=1)
        count -= not _day_off(day)
    return day


def _money(amount: Fraction) -> float:
    """Kroner and whole øre, half an øre up. Only the final amount is rounded."""
    return int(amount * 100 + Fraction(1, 2)) / 100


def _plain(number: Fraction) -> int | float:
    return int(number) if number.denominator == 1 else float(number)


def _missing(given: Given, *names: str) -> Answer | None:
    """What must be known before the question can be answered, or ``None`` when all of it is."""
    waits_for = [n for n in names if given.get(n) is None]
    return {"waits_for": waits_for} if waits_for else None


# --- who ----------------------------------------------------------------------------------------------------------------

def which_rules(basis: Given, given: Given) -> Answer:
    """The act, and whether the changes of 2026 apply: by the first permit, or the arrival of one who applied from abroad."""
    days = [given["permit_date"]]
    if given["applied_from_abroad"] and not _from(basis, "rules_2026", given["permit_date"]):
        waits = _missing(given, "arrived")
        if waits:
            return waits
        days.append(given["arrived"])
    return {"act": "integration_act" if _from(basis, "act", max(days)) else "introduction_act", "new_rules": _from(basis, "rules_2026", max(days))}


def target_group(basis: Given, given: Given) -> Answer:
    """Right and duty, only a right, an offer the kommune may give, or outside. Every condition is tried on the day of the decision."""
    permit = _rows(basis, "permits")[given["permit"]]
    settled = _day(given["first_settled"])
    too_late = _months(settled, 12 * _number(basis, "years_lived"))
    for reason, outside in (("nordic_or_eea", given["nordic_or_eea"]), ("permit", permit["route"] == "none"),
                            ("too_young", given["age_at_permit"] < _number(basis, "lowest_age")), ("lived_too_long", _day(given["decision_date"]) >= too_late)):
        if outside:
            return {"group": "outside", "because": [reason]}
    before = {"decide_before": too_late.isoformat()}
    if permit["route"] == "other_family":
        return {"group": "may_offer", "because": ["other_family"], **before}
    if permit["route"] == "family":
        waits = _missing(given, "reference_settled", "family_applied")
        if waits:
            return waits
        if _day(given["family_applied"]) >= _months(_day(given["reference_settled"]), 12 * _number(basis, "years_reference")):
            return {"group": "person_judges", "because": ["reference_lived_too_long"], **before}
    because = ["too_old"] if given["age_at_permit"] > _number(basis, "highest_age") else []
    if permit["agreement"] != "no":
        waits = _missing(given, "settled_by_agreement")
        if not waits and not given["settled_by_agreement"] and permit["agreement"] == "unless_earlier_family":
            waits = _missing(given, "earlier_family_permit")
        if waits:
            return waits
        exempt = permit["agreement"] == "unless_earlier_family" and given.get("earlier_family_permit")
        if not given["settled_by_agreement"] and not exempt:
            because.append("no_agreement")
    if because:
        return {"group": "may_offer", "because": because, **before}
    waits = _missing(given, "job_hours")
    if waits:
        return waits
    if given["job_hours"] >= _number(basis, "job_hours"):
        return {"group": "outside" if given["new_rules"] else "person_judges", "because": ["works_full_time"], **before}
    if given["permit"] == "collective_protection" and not given["new_rules"]:
        return {"group": "right_only", "because": ["collective_before_2026"], **before}
    return {"group": "right_and_duty", "because": [], **before}


def job_ended(basis: Given, given: Given) -> Answer:
    """Whether the right comes back when a job of 30 hours ends: before the two years are out, and only once (§ 8 and the guidance)."""
    too_late = _months(_day(given["first_settled"]), 12 * _number(basis, "years_lived"))
    before = {"decide_before": too_late.isoformat()}
    if _day(given["job_ended_on"]) >= too_late:
        return {"right_back": "no", "because": ["too_late"], **before}
    if given["returned_before"]:
        return {"right_back": "no", "because": ["only_once"], **before}
    return {"right_back": "yes", "because": [], **before} if given["new_rules"] else {"right_back": "person_judges", "because": ["old_rules"], **before}


def look_again(basis: Given, given: Given) -> Answer:
    """What a person should look at because the sources do not agree or do not say. The case goes on; nothing is decided here."""
    def known(name: str) -> str | None:
        return None if given[name] == "none" else given[name]

    start, plan, changed, other = known("start_date"), known("plan_date"), known("plan_changed_on"), known("disability_or_aap_from")
    new = known("new_permit_date")
    marks = (("first_of_january", any(d and d.endswith("-01-01") for d in (given["permit_date"], start, known("decision_date"), plan))),
             ("changed_permit", bool(new) and _from(basis, "rules_2026", new) and given["permit_date"] < _rows(basis, "cut_off_dates")["rules_2026"]["date"]),
             ("plan_changed", bool(plan and changed) and not _from(basis, "declaration", plan) and _from(basis, "declaration", changed)),
             ("turns_25", given["turns_this_year"] == _number(basis, "young_age")),
             ("benefit_after_start", bool(start and other) and other > start))
    return {"look_at": [name for name, yes in marks if yes]}


def change(basis: Given, given: Given) -> Answer:
    """A new permit under way. One who had collective protection gets no new right (forskriften § 43h)."""
    if given["lawful_stay"] == "no":
        return {"may_finish": False, "new_right": "no"}
    ordinary = {"may_finish": given["started"], "new_right": "not_needed" if given["started"] else "check_again"}
    if not given["had_collective"]:
        return ordinary
    waits = _missing(given, "decision_or_refusal", "new_permit_date")
    if waits:
        return waits
    if not given["decision_or_refusal"]:
        return ordinary
    return {"may_finish": given["started"], "new_right": "no" if _from(basis, "no_new_right", given["new_permit_date"]) else "person_judges"}


def leaves_programme(basis: Given, given: Given) -> Answer:
    """What it means that someone quits, says no, moves or often stays away. A person confirms it."""
    happened, right = given["happened"], "right_in_first_kommune"
    if happened == "often_away":
        return {right: "kept", "next": "consider_stop"}
    if happened == "moved":
        waits = _missing(given, "started", "got_offer")
        if waits:
            return waits
        if not given["started"] and not given["got_offer"]:   # the first kommune still owes the offer
            return {right: "kept", "next": "give_offer"}
        return {right: "ended" if given["started"] else "person_judges", "next": "new_kommune_may_offer"}
    waits = _missing(given, "got_offer", "guided")
    if waits:
        return waits
    if not given["got_offer"]:   # nobody can refuse what was never offered
        return {right: "kept", "next": "give_offer"}
    return {right: "ended", "next": "write_it_down"} if given["guided"] else {right: "kept", "next": "explain_first"}


# --- before the start ---------------------------------------------------------------------------------------------------

def before_plan(basis: Given, given: Given) -> Answer:
    """The mapping comes before the plan. Career guidance is reminded of, and never stops the case."""
    collective, stops = given["collective_protection"], []
    if given["mapping"] == "not_done":
        stops = ["mapping"]
    elif given["mapping"] == "declined":
        waits = _missing(given, "start_date") if collective else None
        if waits:
            return waits
        stops = ["mapping"] if not collective or _from(basis, "mapping_duty", given["start_date"]) else []
    remind = {"done": [], "not_done": ["ask_county_for_guidance"], "declined": [] if collective else ["guidance_is_a_duty"]}[given["career_guidance"]]
    return {"may_make_plan": not stops, "stops": stops, "reminds": remind}


def goals(basis: Given, given: Given) -> Answer:
    """Which goals are possible, and what is usual under 25. Which one is right for the person is never answered here."""
    level = "none" if given["education"] == "in_doubt" else given["education"]
    doubt = given["education"] == "in_doubt"
    old = given["age_at_permit"] > _number(basis, "highest_age")
    if old and not given["new_rules"]:
        return {"possible_goals": ["person_judges"], "usual_goals": [], "start_recognition": doubt}
    rules = ("both", "new" if given["new_rules"] else "old")
    possible = [r["goal"] for r in _rows(basis, "durations").values() if r["education"] == level and r["for_rules"] in rules and (not old or r["aim"] == "work")]
    young = level == "none" and not old and given["turns_this_year"] <= _number(basis, "young_until")
    return {"possible_goals": possible, "usual_goals": ["upper_secondary", "trade"] if young else [], "start_recognition": doubt}


def _duration(basis: Given, given: Given) -> tuple[str, Any, Any]:
    """Whether the new or the old lengths apply, and the longest time and extension in months."""
    level = "none" if given["education"] == "in_doubt" else given["education"]
    row = _rows(basis, "durations").get(f"{level}:{given['goal']}")
    if row is None:
        return "new", "not_possible", "not_possible"
    new = given["start_date"] >= row["new_from"]
    most, extension = (row["most"], row["extension"]) if new else (row["before_most"], row["before_extension"])
    return "new" if new else "old", "person_judges" if most is None else most, "person_judges" if extension is None else extension


def length(basis: Given, given: Given) -> Answer:
    """The longest time, by the goal, the education and the day the programme starts."""
    rules, most, extension = _duration(basis, given)
    if isinstance(most, str):
        return {"most_months": most}
    return {"rules": rules, "most_months": most, "extension_months": extension, "latest_end": _months(_day(given["start_date"]), most).isoformat()}


def extension(basis: Given, given: Given) -> Answer:
    """Whether an extension is open. A person has judged if it can help."""
    longest = _duration(basis, given)[2]
    if isinstance(longest, str):
        return {"answer": "person_judges"}
    left = longest - given["extended_months"]
    if left <= 0:
        return {"answer": "cannot_be_extended"}
    if _day(given["today"]) > _day(given["latest_end"]):
        return {"answer": "too_late"}
    return _missing(given, "can_help") or ({"answer": "must_extend", "most_months": left} if given["can_help"] else {"answer": "no"})


def norwegian_goal(basis: Given, given: Given) -> Answer:
    """The level the regulation recommends (§ 28). A person sets the goal at this level or above it."""
    taught, level = given["taught_in"], given["schooling"]
    row = taught if taught != "norwegian_course" else "needs_b2" if given["needs_b2"] and level == "upper_secondary" else level
    found = _rows(basis, "norwegian_levels")[row]
    return {"oral": found["oral"], "other_skills": found["other_skills"], "or_grade": found["grade"]}


def contents(basis: Given, given: Given) -> Answer:
    """The parts the programme must have, and whether it is full time. Whether the parts suit the person is a person's judgement."""
    hours = given["hours_week"]
    least = _number(basis, "full_time_least" if given["much_self_study"] else "full_time_usual")
    full = "too_much" if hours > _number(basis, "full_time_most") else "yes" if hours >= least else "no"
    if given["collective_protection"] and not given["new_rules"]:   # these had rules of their own that are not described here
        return {"complete": "person_judges", "missing_parts": [], "full_time": full}
    holds = {"always": True, "influences_child": given["influences_child"], "not_collective_new": not given["collective_protection"]}
    missing = [part for part, row in _rows(basis, "program_parts").items() if holds[row["when"]] and part not in given["parts"]]
    return {"complete": "no" if missing else "yes", "missing_parts": missing, "full_time": full}


def life_skills(basis: Given, given: Given) -> Answer:
    """Hours left of each theme, by the education and the day of the decision."""
    if not _from(basis, "life_skills", given["decision_date"]):
        return {"enough": "person_judges"}
    row = _rows(basis, "course_sizes")["none" if given["education"] == "in_doubt" else given["education"]]
    left = {f"{theme}_left": max(0, row[f"{theme}_hours"] - given[f"{theme}_hours"]) for theme in ("migration", "career")}
    return {**left, "enough": "no" if any(left.values()) else "yes"}


def parent_guidance(basis: Given, given: Given) -> Answer:
    """The number of meetings, and the lower number when the kommune lacks capacity."""
    row = _rows(basis, "course_sizes")[given["form"]]
    least = row["least_capacity" if given["lacks_capacity"] else "least"]
    return {"least": least, "most": row["most"], "enough": "yes" if given["meetings"] >= least else "no"}


def work_hours(basis: Given, given: Given) -> Answer:
    """Fifteen hours a week in a programme that aims at work, from three or six months after the start."""
    if given["aim"] != "work" or not given["new_rules"]:
        return {"enough": "not_required"}
    after = _number(basis, "work_from_with" if given["education"] == "upper_secondary" else "work_from_without")
    start = _months(_day(given["start_date"]), after)
    if _day(given["today"]) < start:
        return {"applies_from": start.isoformat(), "enough": "not_yet"}
    waits = _missing(given, "work_hours_week")
    return waits or {"applies_from": start.isoformat(), "enough": "yes" if given["work_hours_week"] >= _number(basis, "work_hours") else "no"}


def document(basis: Given, given: Given) -> Answer:
    """Which parts a plan, a decision, a warning or a declaration lacks. What the parts say is never judged here."""
    missing = [part for part in _rows(basis, "document_parts")[given["document"]]["parts"] if part not in given["contains"]]
    return {"complete": not missing, "missing_parts": missing}


def declaration(basis: Given, given: Given) -> Answer:
    """A declaration only the participant signs, or a contract both sign, by the day of the plan."""
    new = _from(basis, "declaration", given["plan_date"])
    wanted = ["participant"] if new else ["participant", "kommune"]
    return {"document": "declaration" if new else "contract", "missing_signatures": [who for who in wanted if who not in given["signatures"]]}


# --- the benefit --------------------------------------------------------------------------------------------------------

def _base(basis: Given, day: str) -> Fraction | None:
    try:
        return Fraction(rate(basis, "base_amount", day))
    except ValueError:   # the amount for that day is not known yet
        return None


def _year(basis: Given, base: Fraction, share: str) -> Fraction:
    return base * _number(basis, "full_benefit") * Fraction(share)


def benefit(basis: Given, given: Given) -> Answer:
    """The share, and the benefit for a year, a month, a day and an hour."""
    young, partner = given["age"] < _number(basis, "young_age"), given["partner"]
    couple = False
    if partner == "in_program":
        waits = _missing(given, "children_to_support", "start_date")
        if waits:
            return waits
        couple = not given["children_to_support"] and _from(basis, "couple", given["start_date"])
    if young and given["with_parents"] and partner != "none" and not couple:
        return {"share": "person_judges"}
    share = Fraction(1)
    if young:
        share = Fraction(1, 3) if given["with_parents"] and not couple else Fraction(2, 3)
    if couple:
        share *= Fraction(5, 6)
    base = _base(basis, given["on"])
    if base is None:
        return {"waits_for": ["base_amount"]}
    year = _year(basis, base, str(share))
    month = year / 12
    return {"share": str(share), "year": _money(year), "month": _money(month), "day": _money(month / int(_number(basis, "days_in_month"))),
            "hour": _money(year / int(_number(basis, "hours_in_year")))}


def other_benefit(basis: Given, given: Given) -> Answer:
    """What another benefit takes off the benefit in a year (§ 22)."""
    effect = _rows(basis, "other_benefits")[given["other_benefit"]]["effect"]
    if effect == "not_together":
        return {"allowed_together": False}
    base, amount = _base(basis, given["on"]), Fraction(str(given["amount_year"]))
    if base is None:
        return {"waits_for": ["base_amount"]}
    if effect == "full_if_earned_before":
        waits = _missing(given, "earned_before_start")
        if waits:
            return waits
    counts = {"none": Fraction(0), "full": amount, "full_if_earned_before": amount if given.get("earned_before_start") else Fraction(0),
              "transition": max(Fraction(0), amount - base / 2) * _number(basis, "transition_share") / 100}[effect]
    year = _year(basis, base, given["share"])
    taken = min(year, counts)
    return {"allowed_together": True, "reduction_year": _money(taken), "left_year": _money(year - taken)}


def month_payment(basis: Given, given: Given) -> Answer:
    """What is paid for one month: the benefit less absence, other benefits and paid work, and never below zero."""
    waits = None if given["whole_month"] else _missing(given, "days_in_program")
    base = _base(basis, given["on"])
    if waits or base is None:
        return waits or {"waits_for": ["base_amount"]}
    month, thirty = _year(basis, base, given["share"]) / 12, int(_number(basis, "days_in_month"))
    part = Fraction(1) if given["whole_month"] else min(Fraction(1), Fraction(given["days_in_program"], thirty))
    benefit_, other = month * part, Fraction(str(given["reduction_year"])) / 12 * part
    paid = benefit_ - other - Fraction(str(given["absence_deduct"])) - Fraction(str(given["work_deduct"]))
    return {"before_deductions": _money(benefit_), "other_benefits": _money(other), "payment": _money(max(Fraction(0), paid))}


def paid_work(basis: Given, given: Given) -> Answer:
    """Paid work in the programme: by the hour or krone for krone, whichever takes less."""
    if not given["part_of_program"]:
        return {"deduct": 0}
    waits = _missing(given, "hours", "pay")
    base = _base(basis, given["on"])
    if waits or base is None:
        return waits or {"waits_for": ["base_amount"]}
    by_hours = _year(basis, base, given["share"]) / int(_number(basis, "hours_in_year")) * Fraction(str(given["hours"]))
    by_pay = Fraction(str(given["pay"]))
    return {"by_hours": _money(by_hours), "by_pay": _money(by_pay), "deduct": _money(min(by_hours, by_pay))}


def absence(basis: Given, given: Given) -> Answer:
    """Absence without a valid reason: a day rate for a whole day, minutes for part of one, and never more than the day rate for one day."""
    if given["valid_reason"]:
        return {"deduct": 0}
    base = _base(basis, given["on"])
    if base is None:
        return {"waits_for": ["base_amount"]}
    year = _year(basis, base, given["share"])
    day, minute = year / 12 / int(_number(basis, "days_in_month")), year / int(_number(basis, "hours_in_year")) / 60
    return {"deduct": _money(day * given["whole_days"] + sum((min(day, minute * m) for m in given["part_day_minutes"]), Fraction(0)))}


def overpaid(basis: Given, given: Given) -> Answer:
    """Which ways are open when too much was paid. Whether to use one, and who was to blame, is a person's judgement."""
    ways = ["deduct_later"] if given["more_payments"] else []
    if given["fault"] in ("intent", "grossly_negligent"):
        waits = _missing(given, "caused_the_payment")
        if waits:
            return waits
        ways += ["claim_back"] if given["caused_the_payment"] else []
    return {"ways": ways}


def is_decision(basis: Given, given: Given) -> Answer:
    """Whether something is a decision with a right to complain. A deduction is one only when both limits are reached."""
    row = _rows(basis, "decisions")[given["about"]]
    if row["is_decision"] != "by_amount":
        return {"is_decision": row["is_decision"], "may_complain": row["complain"]}
    waits = _missing(given, "on", "payment", "deduct")
    if waits:
        return waits
    taken = Fraction(str(given["deduct"]))
    large = taken * 100 >= Fraction(str(given["payment"])) * _number(basis, "decision_share")
    base = _base(basis, given["on"])
    if large and base is None:   # below half of the payment the base amount cannot change the answer
        return {"waits_for": ["base_amount"]}
    large = large and taken >= base / 12
    return {"is_decision": "yes" if large else "no", "may_complain": large}


# --- away from the programme --------------------------------------------------------------------------------------------

def self_certificate(basis: Given, given: Given) -> Answer:
    """Three calendar days at a time without a doctor. Longer without a doctor's note loses the whole period, but only days with a programme are deducted."""
    limit = _number(basis, "selfcert_days")
    if given["doctor_note"] == "yes":
        return {"keeps_benefit": "yes", "deduct_days": 0, "days_left": 0 if given["right_lost"] else max(0, limit - given["earlier_days"])}
    waits = _missing(given, "weeks_in_program") if given["who_is_ill"] == "participant" else None
    if waits:
        return waits
    may = not given["right_lost"] and (given["who_is_ill"] == "child" or given["weeks_in_program"] >= _number(basis, "selfcert_weeks"))
    used = given["earlier_days"] + given["days"]
    if may and used <= limit:
        return {"keeps_benefit": "yes", "deduct_days": 0, "days_left": limit - used}
    if given["doctor_note"] == "could_not_reach_doctor":
        return {"keeps_benefit": "person_judges"}
    return {"keeps_benefit": "no", "deduct_days": given["program_days"], "days_left": 0}


def self_certificate_right(basis: Given, given: Given) -> Answer:
    """Whether a person may consider taking the right away. The answer is theirs."""
    return {"may_consider": given["times_without_note"] >= _number(basis, "selfcert_times") or given["reason_to_doubt"]}


def sick_child(basis: Given, given: Given) -> Answer:
    """Working days with benefit in the last twelve months."""
    row = _rows(basis, "child_sick_days")["chronic" if given["chronic"] else "more_than_two" if given["children"] > 2 else "up_to_two"]
    most = 0 if given["child_turns"] > row["until_age"] else row["days_alone" if given["alone"] else "days"]
    used = given["used_days"] + given["days"]
    return {"most": most, "days_left": max(0, most - used), "covered": used <= most, "covered_days": min(given["days"], max(0, most - given["used_days"]))}


def leave(basis: Given, given: Given) -> Answer:
    """Time off with benefit. Whether a welfare reason is good enough is a person's judgement."""
    row, stops = _rows(basis, "leaves")[given["leave_type"]], []
    left, exact = [], lambda name: Fraction(str(given[name]))
    most = Fraction(row["most"])
    if given["leave_type"] == "holiday":
        waits = _missing(given, "program_months")
        if waits:
            return waits
        most = most * min(12, given["program_months"]) / 12
    left.append(most - exact("used_days") - exact("days"))
    if left[0] < 0:
        stops.append("too_many_days")
    if row["shared_most"] is not None:
        waits = _missing(given, "used_welfare_days")
        if waits:
            return waits
        left.append(row["shared_most"] - exact("used_welfare_days") - exact("days"))
        if left[1] < 0:
            stops.append("too_many_welfare_days")
    if given["leave_type"] == "religious":
        waits = _missing(given, "notice_days")
        if waits:
            return waits
        if given["notice_days"] < _number(basis, "notice_holy_days"):
            stops.append("notice_too_short")
    return {"most": _plain(most), "days_left": _plain(max(Fraction(0), min(left))), "stops": stops, "decided_by": row["by"], "adds_time": row["adds_time"]}


def long_leave(basis: Given, given: Given) -> Answer:
    """Leave without benefit: illness, birth or adoption."""
    kind, start = given["long_leave_type"], _day(given["start"])
    waits = _missing(given, {"illness": "doctor_note", "birth": "event_day", "adoption": "child_age"}[kind])
    if waits:
        return waits
    end = _months(start, max(0, _number(basis, "illness_leave" if kind == "illness" else "birth_leave") - given["used_months"]))
    stops = []
    if kind == "illness" and given["doctor_note"] != "yes":
        stops.append("doctor_note")
    if kind == "birth":
        end = min(end, _months(_day(given["event_day"]), 12))
    if kind == "adoption" and given["child_age"] >= _number(basis, "adoption_age"):
        stops.append("child_too_old")
    if _months(start, given["months"]) > end:
        stops.append("too_long")
    found: Answer = {"may_have": not stops, "stops": stops, "latest_end": end.isoformat()}
    return found if kind == "illness" else {**found, "offer_from": _months(start, _number(basis, "offer_after")).isoformat()}


def reserved_days(basis: Given, given: Given) -> Answer:
    """Two parents in the programme: 75 working days for each, one after the other, and the rest to share."""
    eve, count = _day(given["start"]) - timedelta(days=1), _number(basis, "reserved_days")
    return {"first_until": _add_working_days(eve, count).isoformat(), "second_until": _add_working_days(eve, 2 * count).isoformat(),
            "shared_until": _months(_day(given["start"]), _number(basis, "birth_leave")).isoformat()}


def more_time(basis: Given, given: Given) -> Answer:
    """Valid absence, time off and leave: nothing up to ten working days in all, and every one of them when there are more."""
    total = given["absence_days"] + given["free_days"] + given["leave_days"]
    added = total if total > _number(basis, "extra_time_over") else 0
    if given.get("latest_end") is None:   # the number of days is of use before the end is set
        return {"added_days": added}
    return {"added_days": added, "new_end": _add_working_days(_day(given["latest_end"]), added).isoformat()}


def stop_ready(basis: Given, given: Given) -> Answer:
    """What must be done before a person may decide to stop a programme. Whether to stop it is never proposed."""
    if given["wants_to_quit"] or given["goal_reached"]:
        return {"may_decide": False, "stops": ["use_quit" if given["wants_to_quit"] else "use_end"]}
    needs = {"illness": ("adaptation_considered",), "face_covering": ("written_warning", "permanent")}.get(given["reason"], ())
    waits = _missing(given, *needs)
    if waits:
        return waits
    stops = [] if given["warned"] else ["warn"]
    if given["heard"] == "not_yet":
        stops.append("hear")
    if given["reason"] == "illness" and not given["adaptation_considered"]:
        stops.append("consider_adaptation")
    if given["reason"] == "face_covering":
        stops += [] if given["written_warning"] else ["written_warning"]
        stops += ["only_for_a_time"] if given["permanent"] else []
    return {"may_decide": not stops, "stops": stops}


def ends(basis: Given, given: Given) -> Answer:
    """When the programme is over. A person has confirmed that the goal is reached."""
    why = "goal" if given["goal_reached"] else "interrupted" if given["interrupted"] else "time" if _day(given["today"]) > _day(given["latest_end"]) else "not_yet"
    return {"ends": why, "give_certificate": why != "not_yet"}


# --- time limits and complaints -----------------------------------------------------------------------------------------

def _limit(basis: Given, what: str, start: str) -> date:
    row = _rows(basis, "deadlines")[what]
    count, day = _number(basis, row["parameter"]), _day(start)
    day = _months(day, count) if row["unit"] == "months" else day + timedelta(weeks=count)
    return _working_day(day) if row["moves"] else day


def deadline(basis: Given, given: Given) -> Answer:
    """The last day. The table says which ones move when they end on a day off."""
    return {"by": _limit(basis, given["what"], given["from"]).isoformat()}


def complaint(basis: Given, given: Given) -> Answer:
    """Where a complaint goes. A late one is never turned away by the system."""
    if not _rows(basis, "decisions")[given["about"]]["complain"]:
        return {"goes_to": "cannot_complain"}
    waits = _missing(given, "decided", "arrived", "sent", "names_decision", "says_what_to_change", "signed")
    if waits:
        return waits
    missing = [n for n in ("names_decision", "says_what_to_change", "signed") if not given[n]]
    sent = _day(given["sent"])
    if sent <= _limit(basis, "complaint", given["arrived"]):
        return {"in_time": "yes", "goes_to": "kommune", "missing_parts": missing}
    too_old = sent > _months(_day(given["decided"]), 12 * _number(basis, "latest_complaint"))
    return {"in_time": "no", "goes_to": "not_as_a_complaint" if too_old else "person_judges", "missing_parts": missing}


def second_look(basis: Given, given: Given) -> Answer:
    """Where the case goes after the kommune has looked at its own decision again."""
    return {"goes_to": {"full": "closed", "part": "ask_participant", "none": "state_administrator"}[given["participant_was_right"]]}


KINDS: dict[str, Callable[[Given, Given], Answer]] = {
    f.__name__: f for f in (which_rules, target_group, job_ended, look_again, change, leaves_programme, before_plan, goals, length, extension, norwegian_goal, contents, life_skills, parent_guidance, work_hours,
                            document, declaration, benefit, other_benefit, paid_work, absence, month_payment, overpaid, is_decision, self_certificate, self_certificate_right, sick_child,
                            leave, long_leave, reserved_days, more_time, stop_ready, ends, deadline, complaint, second_look)}


def answer(basis: Given, test: Given) -> Answer:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind not in KINDS:
        raise ValueError(f"unknown kind of test: {kind}")
    return _missing(given, *_rows(basis, "needed_facts")[kind]["needs"]) or KINDS[kind](basis, given)
