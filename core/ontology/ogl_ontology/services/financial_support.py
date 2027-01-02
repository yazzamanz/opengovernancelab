"""The rules around financial assistance (økonomisk stønad, "sosialhjelp"), as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/oekonomisk-stoenad.json`` can be run and
give the answers its test cases state. It is no case handling system, and no lawyer has read it.

Whether a person gets help, and how much, is an individual judgement (R18), so no function here says yes, no or an amount to
pay. The guiding rates give a figure to start from, and that figure always goes to a person. What can be computed is what
surrounds the judgement: what is urgent, what is kept out of the income, what may be asked for, which reasons and conditions the
law or Nav's circular rules out, what is missing before a decision, the letter, the deadlines and the most the kommune may claim back.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from .build_basis import rate
from .fees import _day_off, _month

KEPT_OUT = ("child_benefit", "extended_child_benefit", "child_work_spare_time", "child_work_school_holiday")   # R14, V6
COUNTED = ("work",)   # R15: everything else is for a person to look at
INSIDE = ("food", "clothes", "hygiene", "household_articles", "telephone", "leisure_adult")   # R17
OUTSIDE = ("rent", "power", "transport", "child_activity", "contents_insurance", "internet", "furniture_and_equipment")   # R17
NEVER_A_REASON = ("income_over_guide", "kommune_has_no_money", "child_benefit", "no_valid_id_card", "would_not_sign_consent",
                  "broke_a_condition", "charity_can_help", "could_take_up_a_loan")   # R05, R09, R14, R15, R18, R25
NEVER_WHEN_URGENT = ("family_can_help", "own_fault", "belongs_to_other_kommune")   # R03
FORBIDDEN_CONDITIONS = ("health_treatment", "pay_back_from_other_income", "give_up_confidentiality", "nav_handles_all_money", "something_criminal", "punishment")   # R24
A_MACHINE_MAY = ("receive", "remind", "keep_child_benefit_out", "find_guide_figure", "stop_incomplete_decision", "count_deadline")   # R20
A_MACHINE_MAY_NOT = ("refuse", "set_amount", "reduce_for_many_children", "reduce_after_breach", "score_applicant", "judge_child", "report_to_child_welfare")   # R20, R39
BANK_CLOSED = ((12, 24), (12, 31))   # V11


def _add_months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month (domstolloven § 148)."""
    first, after = _month(day, count), _month(day, count + 1)
    return first.replace(day=min(day.day, (after - timedelta(days=1)).day))


def _working_day(day: date) -> date:
    while _day_off(day):
        day += timedelta(days=1)
    return day


# --- the application comes in -------------------------------------------------------------------------------------------

def contact(given: Mapping[str, Any]) -> dict[str, Any]:
    """R01: every request is registered, also an oral one. Under 18 without a guardian's yes, or a protected home, goes to a person."""
    alone = given["age"] < 18 and not given.get("guardian_agrees")
    return {"registered": True, "written_down_by_office": given["how"] == "oral", "goes_to": "person" if alone or given.get("protected_home") else "system"}


def queue(given: Mapping[str, Any]) -> dict[str, Any]:
    """R02: one sign is enough, whatever it is, and a person looks at it the same day. A sign nobody foresaw is never sorted away."""
    urgent = len(given["signs"]) > 0
    return {"urgent": urgent, "someone_looks_by": given["received"] if urgent else None}


def refusal_reason(given: Mapping[str, Any]) -> dict[str, Any]:
    """R03, R05, R18: reasons that can never carry a refusal. Any other reason is for a person to judge, never for the system."""
    if given["reason"] in NEVER_A_REASON or given["urgent"] and given["reason"] in NEVER_WHEN_URGENT:
        return {"allowed": False}
    return {"goes_to": "person"}


def kommune(given: Mapping[str, Any]) -> dict[str, Any]:
    """R04: the kommune where someone stays helps. In an institution it is the kommune from before. In doubt nobody waits (V3)."""
    if given.get("urgent"):
        return {"kommune": given["stays_in"], "goes_to": "person"}
    if given.get("disputed"):
        return {"kommune": given["stays_in"], "goes_to": "county_governor"}
    return {"kommune": given["lived_in_before"] if given["in_institution"] else given["stays_in"], "goes_to": "system"}


def rights(given: Mapping[str, Any]) -> dict[str, Any]:
    """R05: which part of the law applies. Only the clear, full right passes without a person: the ground of an EEA citizen's stay must be assessed."""
    services = {
        "norwegian": "all", "lawful_and_lives_here": "all", "eea_lawful": "all", "permit_pending": "all", "trafficking_reflection_period": "all",
        "lawful_not_living_here": "money_and_housing_for_a_while", "eea_first_months_not_living_here": "money_and_housing_for_a_while",
        "state_reception": "advice", "no_lawful_stay": "emergency_only_for_a_short_time",
        "moved_without_agreement": "may_be_referred_back", "permit_granted_left_reception": "may_be_referred_back",
    }.get(given["status"])
    plain = given["status"] in ("norwegian", "lawful_and_lives_here") and given["shown_likely"]
    return {"services": services, "goes_to": "system" if plain else "person"}


def meeting(given: Mapping[str, Any]) -> dict[str, Any]:
    """R07: how people are met."""
    what = given["what"]
    if what == "home_visit":
        return {"allowed": bool(given.get("applicant_agrees"))}
    if what in ("child_interprets", "private_talk_where_others_hear"):
        return {"allowed": False}
    if what == "banned_from_the_office":
        return {"allowed": bool(given.get("warned_first") and given.get("other_way_to_get_help"))}
    raise ValueError(f"no rule for {what}")


# --- facts --------------------------------------------------------------------------------------------------------------

def ask_for(given: Mapping[str, Any]) -> dict[str, Any]:
    """R08: only what is needed here, with the reason. A bank statement is the last way out, and lines may be struck over."""
    allowed = bool(given.get("needed_in_this_case") and given.get("told_why"))
    if given["what"] == "bank_statement":
        allowed = allowed and given.get("can_be_shown_otherwise") is False and bool(given.get("may_strike_out"))
    return {"allowed": allowed}


def fetch(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R09: a valid consent, the population register, or a public body when the applicant knows and the facts decide the case."""
    if given["source"] == "population_register":
        return {"allowed": True, "goes_to": "system"}
    consent = given["consent"]
    if consent and consent["informed"] and consent["freely_given"]:
        to = consent["valid_to"] or _add_months(date.fromisoformat(consent["given_on"]), int(rate(basis, "consent_months", given["day"]))).isoformat()   # V4
        if consent["given_on"] <= given["day"] <= to:
            return {"allowed": True, "goes_to": "system"}
    if given["source"] == "private" or not given["applicant_knows"] or not given["decides_the_case"]:
        return {"allowed": False, "goes_to": "person"}
    return {"goes_to": "person"}   # without a consent a person decides


def missing_facts(given: Mapping[str, Any]) -> dict[str, Any]:
    """R10: ask, find out whether the applicant is able to, and then judge on what is likely. A gap never closes a case by itself."""
    if given["urgent"]:
        return {"next": "person_judges_on_what_is_known"}
    if not given["asked"]:
        return {"next": "ask"}
    if not given["asked_if_able"]:
        return {"next": "ask_if_able"}
    return {"next": "person_judges_on_what_is_known"}


def hearing(given: Mapping[str, Any]) -> dict[str, Any]:
    """R11: who must be able to answer before the decision."""
    must = []
    if given["facts_from_others"] and not given["applicant_has_seen_them"] or given["office_acts_against_applicant"] and not given["applicant_warned"]:
        must.append("applicant")
    if given.get("spouse_is_part") and not given.get("spouse_heard"):
        must.append("spouse")
    if given.get("young_party_age") is not None and given["young_party_age"] >= 15 and not given.get("young_party_heard"):   # V5
        must.append("young_party")
    if given.get("young_party_age") is not None and given["young_party_age"] < 15 and not given.get("young_party_view_asked"):
        must.append("young_party_view")
    return {"must_be_heard": must, "may_be_decided": not must}


# --- the household, the income and the guiding rates --------------------------------------------------------------------

def household(given: Mapping[str, Any]) -> dict[str, Any]:
    """R13: spouses are looked at together, other adults one by one, and what is not plain goes to a person."""
    relation = given["relation"]
    if relation == "married":
        return {"assessed": "together", "goes_to": "system"} if given["supported_by_spouse"] else {"assessed": "not_settled", "goes_to": "person"}
    if relation == "cohabitant" and given["children_together"]:
        return {"assessed": "not_settled", "goes_to": "person"}
    return {"assessed": "alone", "goes_to": "system"}   # single, cohabitant without children together, shared home, adult child at home


def income(given: Mapping[str, Any]) -> dict[str, Any]:
    """R14, R15: what is kept out, what counts, and what a person must look at. It gives no sum the applicant "should" live on."""
    kept_out = sum(i["amount"] or 0 for i in given["incomes"] if i["kind"] in KEPT_OUT)
    counted = [i for i in given["incomes"] if i["kind"] in COUNTED and i["amount"] is not None]
    left = [i["kind"] for i in given["incomes"] if i["kind"] not in KEPT_OUT and i not in counted]
    return {"kept_out": kept_out, "counted": sum(i["amount"] for i in counted), "for_judgement": left}


def guide(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R16: the state's guiding figure for one month. It is a start for a person, never an answer. A year without rates gives none."""
    names = ["guide_" + given["adults"]]
    for age in given["child_ages"]:
        if age < 18:   # R13: a child over 18 is assessed alone
            names.append("guide_child_0_5" if age <= 5 else "guide_child_6_10" if age <= 10 else "guide_child_11_17")
    try:
        total = sum(int(rate(basis, name, given["day"])) for name in names)
    except ValueError:
        total = None
    return {"guide": total, "assessed_alone": sum(1 for age in given["child_ages"] if age >= 18), "goes_to": "person"}


def expenses(given: Mapping[str, Any]) -> dict[str, Any]:
    """R17: which expenses the guiding figure is meant to cover, and which must be asked about and assessed beside it."""
    asked = given["expenses"]
    return {"in_the_guide": [e for e in asked if e in INSIDE], "beside_the_guide": [e for e in asked if e in OUTSIDE],
            "for_judgement": [e for e in asked if e not in INSIDE + OUTSIDE]}


def automatic(given: Mapping[str, Any]) -> dict[str, Any]:
    """R20: what a system may do without a person, and what it never may."""
    if given["what"] not in A_MACHINE_MAY + A_MACHINE_MAY_NOT:
        raise ValueError(f"no rule for {given['what']}")
    return {"allowed": given["what"] in A_MACHINE_MAY}


# --- conditions ---------------------------------------------------------------------------------------------------------

def activity(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R21, R22: must, may or must not a condition about activity be set? Age counts on the day of the decision (V8)."""
    if given["urgent"]:
        return {"activity": "no_condition", "offer_first": None}
    years = int(rate(basis, "activity_age", given["decided_on"]))
    first = "qualification_programme" if given["qualifies_for_programme"] else None
    if _add_months(date.fromisoformat(given["turned_18_on"]), 12 * (years - 18)) <= date.fromisoformat(given["decided_on"]):
        return {"activity": "may_be_set", "offer_first": first}
    if given["weighty_reasons"] is None:
        return {"activity": "a_person_must_look_for_weighty_reasons", "offer_first": first}
    return {"activity": "no_condition" if given["weighty_reasons"] else "must_be_set", "offer_first": first}


def language(given: Mapping[str, Any]) -> dict[str, Any]:
    """R23: training in Norwegian or Sami, for someone under 30 whose language is the reason."""
    if not given["language_is_the_reason"]:
        return {"training": "not_for_this_reason"}
    if given["programme_right_in_register"] and not given["speaks_sami"]:
        return {"training": "must_be_set"}
    return {"training": "must_be_considered"}


def condition(given: Mapping[str, Any]) -> dict[str, Any]:
    """R24: conditions that are ruled out. Whether another one is close to the decision and not too heavy, a person judges."""
    return {"allowed": False} if given["condition"] in FORBIDDEN_CONDITIONS else {"goes_to": "person"}


def breach(given: Mapping[str, Any]) -> dict[str, Any]:
    """R25: what must be there before a person may decide to reduce."""
    needed = ["told_in_the_decision", "applicant_heard", "same_decision", "in_proportion", "enough_left_for_essentials", "new_decision_written"]
    if given["has_children"]:
        needed.append("children_considered")
    missing = [n for n in needed if n not in given["in_place"]]
    return {"may_be_decided": not missing, "missing": missing}


# --- the decision and the money -----------------------------------------------------------------------------------------

def form(given: Mapping[str, Any]) -> dict[str, Any]:
    """R26: a grant is the main form. The others need their own ground."""
    needed = {
        "grant": [],
        "loan": ["has_money_that_is_locked_now", "able_to_pay_back", "interest_in_decision", "due_dates_in_decision"],
        "deposit_loan": ["able_to_pay_back", "interest_in_decision", "due_dates_in_decision"],
        "deposit_guarantee": ["able_to_pay_back", "terms_in_decision", "applicant_knows_landlord_learns_of_nav"],
        "goods": ["condition_set_under_section_20", "concrete_signs_money_is_used_otherwise", "least_exposing_way"],
    }[given["form"]]
    missing = [n for n in needed if n not in given["in_place"]]
    return {"may_be_decided": not missing, "missing": missing}


def payment(given: Mapping[str, Any]) -> dict[str, Any]:
    """R27: to the applicant, or to others with a written yes (V10). A day the bank is closed moves the payment forward."""
    day = date.fromisoformat(given["planned_on"])
    while _day_off(day) or (day.month, day.day) in BANK_CLOSED:
        day -= timedelta(days=1)
    return {"allowed": given["to"] == "applicant" or given["given_as_goods"] or given["written_consent"], "pay_on": day.isoformat()}


def ready(given: Mapping[str, Any]) -> dict[str, Any]:
    """R12, R18, R19, R28: may the case be decided? The answer names what is missing and what has not been answered."""
    needed = ["facts_are_clear_enough", "everyone_heard", "individual_assessment_by_a_person", "applicants_view", "authority_to_decide"]
    if given["has_children"]:
        needed += ["each_childs_needs", "childrens_view", "childrens_best_interests"]
    if given["result"] != "granted":
        needed.append("special_help_considered")
    missing = [n for n in needed if n not in given["done"]]
    if given.get("elected_members") is not None and not 3 <= given["elected_members"] <= 5:
        missing.append("three_to_five_members")   # counted here, never taken from the list of what is done
    unanswered = [item for item in given["asked_for"] if item not in given["answered"]]
    return {"may_be_decided": not missing and not unanswered, "missing": missing, "unanswered": unanswered}


def amount(given: Mapping[str, Any]) -> dict[str, Any]:
    """R41: the sum of what a person has accepted, so that the applicant can follow it. It never proposes an amount."""
    paid = given["emergency_paid"]
    if paid and given["deduct_emergency"] is None:
        return {"amount": None, "for_judgement_first": ["emergency_paid"], "goes_to": "person"}
    total = sum(i["amount"] for i in given["accepted"]) - sum(i["amount"] for i in given["counted_income"]) - (paid if given["deduct_emergency"] else 0)
    return {"amount": round(max(0, total), 2), "for_judgement_first": [], "goes_to": "person"}


def letter(given: Mapping[str, Any]) -> dict[str, Any]:
    """R29: what the letter must say."""
    needed = ["answer_to_each_item", "rules", "facts", "reasons", "how_to_complain", "see_the_documents", "appeal_body", "deadline_to_complain"]
    if given.get("takes_something_away"):
        needed.append("may_ask_to_wait")
    if given["result"] != "refused":
        needed += ["how_the_amount_was_set", "period_and_payment_day"]
    if given["result"] != "granted":
        needed += ["special_help_assessed", "advice_and_other_schemes"]
    if given["has_children"]:
        needed.append("childrens_best_interests")
    if given["has_conditions"]:
        needed += ["what_the_condition_means", "what_a_breach_may_lead_to"]
    if given["waits_for_other_benefit"]:
        needed.append("may_be_claimed_back_from_benefit")
    return {"missing": [n for n in needed if n not in given["says"]]}


# --- time limits and complaints -----------------------------------------------------------------------------------------

def deadline(basis: Mapping[str, Any], what: str, start: str) -> dict[str, str]:
    """R30, R31, R33, R37. The deadlines of the applicant move past days off. For the first answer the earliest day is used (V16)."""
    day = date.fromisoformat(start)
    if what == "first_answer":
        return {"by": _add_months(day, 1).isoformat()}
    if what == "claim_on_unemployment_benefit":
        return {"by": day.isoformat()}
    if what == "claim_on_other_benefit":
        return {"by": (day + timedelta(weeks=int(rate(basis, "claim_back_weeks", start)))).isoformat()}   # V12
    if what not in ("complain", "claim_costs"):
        raise ValueError(f"no deadline for {what}")
    return {"by": _working_day(day + timedelta(weeks=int(rate(basis, "complaint_weeks", start)))).isoformat()}


def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R31: in time, late or too late. Late goes to a person, who should ask for little. After a year it is no longer a complaint."""
    if given["decided_on"] is None:   # nobody can say whether a year has gone
        return {"in_time": None, "handled_as": "a_person_decides"}
    came = given["letter_came_on"]   # None: nobody knows when the time began
    in_time = None if came is None else given["sent_on"] <= max(deadline(basis, "complain", came)["by"], given.get("extended_to") or "")
    if date.fromisoformat(given["sent_on"]) > _add_months(date.fromisoformat(given["decided_on"]), 12):
        return {"in_time": in_time, "handled_as": "a_person_decides" if in_time else "wish_to_change_an_old_decision"}   # the letter came very late
    return {"in_time": in_time, "handled_as": "complaint" if in_time else "a_person_decides"}


def after_complaint(given: Mapping[str, Any]) -> dict[str, Any]:
    """R32: the office has looked again. Help goes on all the while."""
    following = {"agrees": ["new_decision"], "agrees_in_part": ["new_decision", "ask_if_the_rest_goes_on"],
                 "disagrees": ["send_to_county_governor", "copy_of_statement_to_applicant"]}[given["office"]]
    return {"next": following, "needs_are_met_meanwhile": True}


# --- afterwards ---------------------------------------------------------------------------------------------------------

def change(given: Mapping[str, Any]) -> dict[str, Any]:
    """R34: a change or the end of a period gives a new look by a person, never a stop or a cut by itself."""
    return {"stopped_by_itself": False, "goes_to": "person", "remind_the_applicant": given["what"] == "period_ends_soon"}


def pay_back(given: Mapping[str, Any]) -> dict[str, Any]:
    """R35: only wrong facts given on purpose or with gross negligence, only what they led to, and never by a cut in later help."""
    ground = given["fault"] in ("on_purpose", "gross_negligence") and given["led_to_payment"]
    return {"may_be_considered": ground and not given["by_cutting_later_help"], "goes_to": "person" if ground else "nobody"}


def claim_back(given: Mapping[str, Any]) -> dict[str, Any]:
    """R36: the most the kommune may ask of a benefit paid for earlier months. Each month stands alone. Whether to ask is R37."""
    if given["benefit_of"] == "cohabitant" or given["benefit_of"] == "spouse" and not given["help_was_for_both"]:
        return {"at_most": 0}
    return {"at_most": sum(max(0, min(m["grant"] - m["emergency_part"], m["back_payment"])) for m in given["months"] if m["same_purpose"])}


def claim_ready(given: Mapping[str, Any]) -> dict[str, Any]:
    """R37: what must be there before a person may decide to claim."""
    needed = ("told_in_the_decision", "applicant_warned_with_time_to_answer", "overview_by_month_and_purpose", "applicants_economy_considered")
    missing = [n for n in needed if n not in given["in_place"]]
    return {"may_be_decided": not missing, "missing": missing}


def share(given: Mapping[str, Any]) -> dict[str, Any]:
    """R38: who may see or get what. Nobody outside learns even that there is a case, unless there is a ground."""
    to = given["to"]
    if to == "employee":
        return {"allowed": bool(given.get("needs_it_for_the_work"))}
    if to in ("family", "landlord", "press"):
        return {"allowed": bool(given.get("applicant_agrees"))}
    if to in ("police", "correctional_service", "other_public_body"):
        return {"allowed": True} if given.get("applicant_agrees") else {"goes_to": "person"}
    raise ValueError(f"no rule for {to}")


def child_welfare(given: Mapping[str, Any]) -> dict[str, Any]:
    """R39: the worry is an employee's own. The system shows the rule and never holds a message back, judges or sends."""
    return {"system_sends": False, "goes_to": "employee_at_once" if given["employee_is_worried"] else "nobody"}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind == "deadline":
        return deadline(basis, given["what"], given["from"])
    with_rates = {"fetch": fetch, "guide": guide, "activity": activity, "complaint": complaint}
    if kind in with_rates:
        return with_rates[kind](basis, given)
    by_kind = {
        "contact": contact, "queue": queue, "refusal_reason": refusal_reason, "kommune": kommune, "rights": rights, "meeting": meeting,
        "ask_for": ask_for, "missing_facts": missing_facts, "hearing": hearing, "household": household, "income": income, "expenses": expenses,
        "automatic": automatic, "language": language, "condition": condition, "breach": breach, "form": form, "payment": payment,
        "ready": ready, "amount": amount, "letter": letter, "after_complaint": after_complaint, "change": change, "pay_back": pay_back,
        "claim_back": claim_back, "claim_ready": claim_ready, "share": share, "child_welfare": child_welfare,
    }
    if kind not in by_kind:
        raise ValueError(f"unknown kind of test: {kind}")
    return by_kind[kind](given)
