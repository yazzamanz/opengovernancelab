"""The rules around the parking permit for disabled people (parkeringstillatelse for forflytningshemmede), as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in the build basis can be run and give the answers its test
cases state. It is no case handling system, and no lawyer has read it.

Whether a person can walk, needs the permit at the places they go to, or needs help outside the car is always a person's
judgement (R07, R10, R14, R19). No function here proposes an answer to it, gives a score or compares applicants. What is
computed is what surrounds the judgement: what is missing, reasons that may not be used, dates, the card's number, and where
a complaint goes.

A missing fact is never read as no or as zero (R05): the answer is then only ``waits_for`` with the names of the facts.
Which facts each question needs, and which papers, reasons, places and letters there are, is read from the tables of the
basis (``lookups``).
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Callable, Iterable, Mapping
from datetime import date, timedelta
from typing import Any

from .build_basis import rate
from .fees import _day_off

Answer = dict[str, Any]


def _rows(basis: Mapping[str, Any], table: str) -> dict[str, Mapping[str, Any]]:
    return {row["value"]: row for row in next(x for x in basis["lookups"] if x["id"] == table)["groups"]}


def _number(basis: Mapping[str, Any], name: str) -> int:
    """An age, a length or a time limit from the basis. None of those used here has more than one value, so any day will do."""
    return int(rate(basis, name, "2027-01-04"))


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later or earlier, or the last day of that month (domstolloven § 148)."""
    years, month = divmod(day.month - 1 + count, 12)
    return date(day.year + years, month + 1, min(day.day, monthrange(day.year + years, month + 1)[1]))


def _last_day(first: date, months: int) -> date:
    """V1: the last day of a period of whole months that includes its first day."""
    same = _months(first, months)
    return same if same.day != first.day else same - timedelta(days=1)


def _working_day(day: date) -> date:
    while _day_off(day):
        day += timedelta(days=1)
    return day


def _missing(given: Mapping[str, Any], *names: str) -> Answer | None:
    """R05: what must be known before the question can be answered, or ``None`` when all of it is."""
    waits_for = [n for n in names if given.get(n) is None or (n == "reasons" and not given[n])]   # a refusal with an empty list of reasons has none
    return {"waits_for": waits_for} if waits_for else None


def _without(wanted: Iterable[str], held: Iterable[str]) -> list[str]:
    return [part for part in dict.fromkeys(wanted) if part not in held]


# --- the application ----------------------------------------------------------------------------------------------------

def track(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R01: which kind of application it is, and its conditions."""
    row = _rows(basis, "tracks")[given["applies_as"]]
    return {"apply_as": row["apply_as"], "conditions": row["conditions"]}


def kommune(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R02: the kommune where the person lives. Doubt is for a person."""
    if given["lives"] == "this_kommune":
        return _missing(given, "register_agrees") or {"next": "go_on" if given["register_agrees"] else "person_judges"}
    if given["lives"] == "other_kommune":
        return _missing(given, "agrees_to_send_on") or {"next": "send_on" if given["agrees_to_send_on"] else "explain_where"}
    return {"next": {"abroad": "explain_where", "unsure": "person_judges"}[given["lives"]]}


def signer(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R03: whether the one who signed may do so."""
    by, adult = given["signs_as"], given["age"] >= _number(basis, "adult_age")
    if by in ("legal_guardian", "representative"):
        return _missing(given, "proof") or {"may_sign": given["proof"], "missing_parts": [] if given["proof"] else ["proof"]}
    if by == "lawyer":
        return {"may_sign": True, "missing_parts": []}
    if adult:
        return {"may_sign": by == "applicant", "missing_parts": [] if by == "applicant" else ["proof"]}
    return {"may_sign": by == "parent", "missing_parts": [] if by == "parent" else ["parent_signature"]}


def papers(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R04, R33: what is missing before a person can assess the case, and what only the card needs."""
    kind = _rows(basis, "tracks")[given["applies_as"]]["apply_as"]
    asks = [] if kind == "institution" else ["renewal"]
    waits = _missing(given, *asks)
    if waits:
        return waits
    asks = [*(["statement_waived"] if given.get("renewal") and kind != "institution" else []), *(["wheelchair_driver"] if kind == "driver" else [])]
    waits = _missing(given, *asks)
    if waits:
        return waits
    spared = {name for name in asks if given[name]}
    missing = {before: [name for name, row in _rows(basis, "papers").items() if kind in row["who"] and row["before"] == before
                        and row["not_when"] not in spared and name not in given["has"]] for before in ("decision", "card")}
    return {"may_assess": not missing["decision"], "missing_before_decision": missing["decision"], "missing_before_card": missing["card"]}


def follow_up(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R05: when something is missing. Silence never becomes a refusal by itself."""
    if not given["asked"]:
        return {"next": "ask"}
    waits = _missing(given, "answered")
    if waits:
        return waits
    if given["answered"]:
        return {"next": "go_on"}
    return _missing(given, "answer_by", "today") or {"next": "wait" if _day(given["today"]) <= _day(given["answer_by"]) else "person_decides"}


def ask_doctor(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R09, R28: the applicant's own doctor is asked only with consent. The kommune pays for what it asks for."""
    if given["asks"] == "own_doctor":
        return _missing(given, "consent") or {"may_ask": given["consent"], "paid_by": "kommune"}
    return {"may_ask": True, "paid_by": "kommune"}


def other_kommune(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R12: a need in another kommune counts only with that kommune's statement."""
    if given["need_in"] == "home":
        return {"home_counts": True, "other_counts": False, "ask_other_kommune": False}
    waits = _missing(given, "statement")
    if waits:
        return waits
    counts = given["statement"] in ("new", "earlier_and_unchanged")
    return {"home_counts": given["need_in"] == "both", "other_counts": counts, "ask_other_kommune": not counts}


def licence(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R13: a driver needs a valid driving licence. One that ends first is no obstacle, but the holder is told."""
    if _rows(basis, "tracks")[given["applies_as"]]["apply_as"] != "driver":
        return {"needs_licence": False}
    waits = _missing(given, "licence_valid")
    if waits:
        return waits
    if not given["licence_valid"]:
        return {"needs_licence": True, "may_go_on": False}
    return _missing(given, "licence_until", "permit_until") or {
        "needs_licence": True, "may_go_on": True, "tell_about_licence": _day(given["licence_until"]) < _day(given["permit_until"])}


# --- the decision -------------------------------------------------------------------------------------------------------

def ready(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R17, R18, R19: whether a person may decide now. Each condition has been judged by a person; the answer is theirs too."""
    conditions = _rows(basis, "tracks")[given["applies_as"]]["conditions"]
    person = given["applies_as"] != "institution"
    waits = _missing(given, *conditions, *(["age"] if person else []))
    if waits:
        return waits
    child = person and given["age"] < _number(basis, "adult_age")
    waits = _missing(given, "child_heard") if child else None
    if waits:
        return waits
    stops = [] if given["new_facts_shown"] else ["new_facts_not_shown"]
    if child and given["child_heard"] == "not_asked":
        stops.append("child_not_asked")
    return {"may_decide": not stops, "stops": stops, "all_met": all(given[c] for c in conditions)}


def _parts(row: Mapping[str, Any], kind: str) -> list[str]:
    return [*row["parts"], *(row["passenger_parts"] if kind == "passenger" else [])]


def refusal(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R11, R16, R23: reasons that may not be used, and what the reasons must explain."""
    kind = _rows(basis, "tracks")[given["applies_as"]]["apply_as"]
    waits = _missing(given, "situation_same") if given["had_permit_before"] else None
    if waits:
        return waits
    table = _rows(basis, "refusal_reasons")
    stands = any(table[name]["use"] == "yes" and kind in table[name]["who"] for name in given["reasons"])
    not_allowed = [n for n in given["reasons"] if table[n]["use"] == "never" or kind not in table[n]["who"] or (table[n]["use"] == "not_alone" and not stands)]
    wanted = [*_rows(basis, "letter_parts")["reasons_in_a_refusal"]["parts"], *(part for name in given["reasons"] for part in _parts(table[name], kind))]
    if given["had_permit_before"] and given["situation_same"]:
        wanted.append("what_is_different_now")
    missing = _without(wanted, given["contains"])
    return {"may_send": not not_allowed and not missing, "not_allowed": not_allowed, "missing_parts": missing}


def duration(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R20, R21: the first and last day that are allowed. How long within them is a person's choice."""
    first, last, kind = _day(given["from"]), _day(given["to"]), given["permit_kind"]
    latest = _last_day(first, 12 * _number(basis, f"{kind}_max"))
    shortest = _last_day(first, 12 * _number(basis, f"{kind}_min"))
    stops = ["too_long"] if last > latest else ["ends_before_it_begins"] if last < first else []
    if first <= last < shortest:
        waits = _missing(given, "periodic") if kind == "person" else None
        if waits:
            return waits
        if kind == "institution" or not given["periodic"]:
            stops.append("too_short")
    asked = {"less_than_asked": last < _day(given["wanted_until"])} if given.get("wanted_until") else {}   # less is a decision the applicant may complain about
    return {"allowed": not stops, "stops": stops, "latest": latest.isoformat(), "shortest": shortest.isoformat(), **asked}


def decision(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R22: which parts the letter lacks for this answer."""
    table = _rows(basis, "letter_parts")
    missing = _without([*table["every_letter"]["parts"], *table[given["answer"]]["parts"]], given["contains"])
    return {"complete": not missing, "missing_parts": missing}


def letters(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R24: who has the letter. A minor from 15 has it too, whoever acts for them."""
    adult = given["age"] >= _number(basis, "adult_age")
    own = not adult and given["age"] >= _number(basis, "own_notice_age")
    party = ["applicant"] if adult else ["guardian" if given.get("guardian") else "parents"]
    if adult and given.get("guardian"):
        party.append("guardian")
    if not given["representative"]:
        return {"sent_to": [*(["applicant"] if own else []), *party]}
    waits = _missing(given, "party_asks")
    if waits:
        return waits
    return {"sent_to": [*(["applicant"] if own else []), *(party if given["party_asks"] != "nothing" else []),
                        *(["representative"] if given["party_asks"] != "instead" else [])]}


# --- the card -----------------------------------------------------------------------------------------------------------

def serial(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R25: the number of a card (the regulation §§ 4 and 5)."""
    digits = {"person": 5, "institution": 3}[given["permit_kind"]]
    place = given["kommune_number"]
    if len(place) != 4 or not place.isdigit() or not 1 <= given["number"] < 10 ** digits:
        return {"stops": ["number_not_possible"]}
    start = f"{place} {given['number']:0{digits}d}"
    if given["permit_kind"] == "institution":
        return {"serial": start}
    return _missing(given, "year_on_card", "letter_on_card", "role") or {
        "serial": f"{start} {given['year_on_card'] % 100:02d} {given['letter_on_card']} {'F' if given['role'] == 'driver' else 'P'}"}


def issue(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R04, R26, R30, R36: whether a card may be made. Only a person's card has a photo. There is one valid card at a time, and none while the case waits."""
    person = given["permit_kind"] == "person"
    asks = [*(["photo"] if person else []), *{"valid": ["new_from", "earlier_until"], "lost": ["recorded_lost"]}.get(given["earlier_card"], [])]
    asks += [name for name in ("new_from", "pause_until") if given["pause"] and name not in asks]
    waits = _missing(given, *asks)
    if waits:
        return waits
    checks = (("not_decided", not given["decided"]), ("no_photo", person and not given["photo"]),
              ("overlaps", given["earlier_card"] == "valid" and _day(given["new_from"]) <= _day(given["earlier_until"])),
              ("not_recorded_lost", given["earlier_card"] == "lost" and not given["recorded_lost"]),
              ("pause_not_over", given["pause"] and _day(given["new_from"]) <= _day(given["pause_until"])))
    stops = [name for name, stop in checks if stop]
    held = {"send_from": (_day(given["pause_until"]) + timedelta(days=1)).isoformat()} if given["pause"] and not stops else {}   # V9: made, but not sent yet
    return {"may_issue": not stops, "stops": stops, **held}


def register(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R27: the status in the national register, and who enters it."""
    row = _rows(basis, "register_status")[given["event"]]
    return {"code": row["code"], "entered_by": row["entered_by"]}


def parking(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R29, R30: what a card gives at a place."""
    row, institution = _rows(basis, "places")[given["place"]], given["permit"] == "institution"
    checks = (("not_valid", not given["valid"]), ("not_visible", not given["visible"]), ("holder_not_along", not given["holder_along"]),
              ("place", not row["institution_card" if institution else "holder_card"]))
    why = [name for name, stop in checks if stop]
    if why:
        return {"rights": "no", "why": why}
    if given["permit"] == "driver":
        waits = _missing(given, "holder_drives")
        if waits:
            return waits
        if not given["holder_drives"]:   # C2: the sources disagree
            return {"rights": "unclear"}
    minutes, pays = given["signed_minutes"], given["payment"] == "private_signed"
    if institution:   # the exemption in parkeringsforskriften § 33 is for persons with a permit
        pays = given["payment"] != "none"
    if row["double"] and minutes >= _number(basis, "double_from"):
        minutes *= _number(basis, "double_times")
    return {"rights": "yes", "pays": pays, "minutes": minutes or "no_limit"}


def foreign_card(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R31: what a card from another country must have."""
    names = ["symbol", "name_or_plate", "valid", *(["expiry_shown"] if given["eea"] else [])]
    waits = _missing(given, *names)
    if waits:
        return waits
    missing = [n for n in names if not given[n]]
    return {"accepted": not missing, "missing_parts": missing}


# --- while the card is valid --------------------------------------------------------------------------------------------

def renewal(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R32: when to remind, the last day to apply, and whether there may be a time with no card."""
    expires, today = _day(given["expires"]), _day(given["today"])
    remind_on = _months(expires, -_number(basis, "remind_before"))
    apply_by = expires - timedelta(weeks=given["case_weeks"] + given["complaint_weeks"])
    if today > expires:
        gap = "already_expired"
    elif today + timedelta(weeks=given["case_weeks"]) > expires:
        gap = "likely"
    else:
        gap = "if_complaint" if today > apply_by else "no"
    return {"remind_on": remind_on.isoformat(), "remind": today >= remind_on, "apply_by": apply_by.isoformat(), "gap": gap}


def change(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R34: what a change leads to. No card is taken by the system."""
    row = _rows(basis, "changes")[given["change"]]
    if not row["only_driver"]:
        return {"next": row["next"]}
    return _missing(given, "role") or {"next": row["next"] if given["role"] == "driver" else "nothing"}


def withdrawal(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R17, R35: the two grounds, and what must be done first. Whether to withdraw is a person's judgement."""
    ground = given["ground"]
    asks = {"misuse": ["holder_knew"], "changed": ["conditions_still_met"], "wrong_from_start": ["invalid_by_law"]}.get(ground, [])
    waits = _missing(given, *asks)
    if waits:
        return waits
    path = {"misuse": "section_8", "changed": "section_8", "wrong_from_start": "section_35"}.get(ground, "none")
    checks = (("no_ground", path == "none"), ("conditions_still_met", ground == "changed" and given["conditions_still_met"]),
              ("not_invalid", ground == "wrong_from_start" and not given["invalid_by_law"]), ("not_heard", not given["heard"]))
    stops = [name for name, stop in checks if stop]
    return {"path": path, "may_decide": not stops, "stops": stops, "warnings": ["holder_did_not_know"] if ground == "misuse" and not given["holder_knew"] else []}


def pause(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R36: how long a card is usually gone after misuse. Longer needs a special reason in the decision."""
    months = _number(basis, "first_pause") if given["first_time"] else 12 * _number(basis, "repeated_pause")
    usual = _last_day(_day(given["from"]), months)
    return {"usual_latest": usual.isoformat(), "needs_special_reason": _day(given["to"]) > usual}


# --- time limits and complaints -----------------------------------------------------------------------------------------

def deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R06, R37, R40: the last day. The notice of a worse result is not moved (V6)."""
    start = _day(given["from"])
    if given["what"] == "interim_reply":
        by = _working_day(_months(start, _number(basis, "interim_reply")))
    elif given["what"] == "worse_result":
        by = _months(start, _number(basis, "worse_result"))
    else:
        by = _working_day(start + timedelta(weeks=_number(basis, given["what"])))
    return {"by": by.isoformat()}


def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R37: counted from the day the letter arrived. A late complaint is never turned away by the system."""
    parts = ("names_decision", "says_what_to_change", "signed")
    missing = [n for n in parts if not given[n]]
    sent = _day(given["sent"])
    too_old = sent > _months(_day(given["decided"]), 12 * _number(basis, "latest_complaint"))
    if sent <= _working_day(_day(given["arrived"]) + timedelta(weeks=_number(basis, "complaint"))):
        return {"in_time": True, "next": "person_judges" if too_old else "look_again", "missing_parts": missing}   # the letter came very late
    return {"in_time": False, "next": "not_as_a_complaint" if too_old else "person_judges", "missing_parts": missing}


def complaint_body(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R38: who decides the complaint."""
    return {"goes_to": _rows(basis, "complaint_bodies")[given["decided_by"]]["goes_to"]}


def handler(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R39: who may work on the complaint for the body that decides it."""
    if given["task"] == "first_look":
        return {"may_work": True}
    names = ["worked_on_first", *(["boss_unable"] if given["task"] != "member" else [])]   # the rule on a boss is for employees
    return _missing(given, *names) or {"may_work": not any(given[n] for n in names)}


def second_look(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R40: what follows when the kommune has looked at its own decision again."""
    row = _rows(basis, "second_look")[given["result"]]
    return {name: row[name] for name in ("next", "copy_to_applicant", "tell_about_costs")}


def board_decision(basis: Mapping[str, Any], given: Mapping[str, Any]) -> Answer:
    """R40: what follows from the answer of the body that decides the complaint."""
    row = _rows(basis, "board_decisions")[given["board_answer"]]
    return {name: row[name] for name in ("next", "tell_about_costs", "tell_about_ombud")}


KINDS: dict[str, Callable[[Mapping[str, Any], Mapping[str, Any]], Answer]] = {
    f.__name__: f for f in (track, kommune, signer, papers, follow_up, ask_doctor, other_kommune, licence, ready, refusal, duration, decision, letters, serial, issue,
                            register, parking, foreign_card, renewal, change, withdrawal, pause, deadline, complaint, complaint_body, handler, second_look, board_decision)}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> Answer:
    """What the rules give for one test case, in the shape of its ``expect``."""
    given, kind = test["given"], test["kind"]
    if kind not in KINDS:
        raise ValueError(f"unknown kind of test: {kind}")
    return _missing(given, *_rows(basis, "needed_facts")[kind]["needs"]) or KINDS[kind](basis, given)
