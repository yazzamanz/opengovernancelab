"""The rules around a building application in a kommune, as code (issue #191).

A reference like ``fees.py``: it shows that the draft rules in ``data/build_basis/byggesaksbehandling.json`` can be run and
give the answers its test cases state. It is no case handling system, and no lawyer has read it.

Whether a building fits its place, whether a plan is broken and whether a dispensation may be given is judged by people
(R20, R21, R24, R27, R29), so no function here says yes or no to an application. What can be computed is what surrounds
the judgement: what may be built without asking, who may apply alone, what is missing, whom to hear, and above all the
deadlines, since a late kommune loses its fee or finds that the permit counts as given.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction
from typing import Any

from .build_basis import rate
from .fees import _day_off

# --- the limits: field, how it is measured, and the parameter or the value it must have ---------------------------------

Limit = tuple[str, str, Any]
SHED: tuple[Limit, ...] = (("built_property", "is", True), ("dwelling_use", "is", False), ("area", "max", "exempt_shed_area"),
                           ("ridge", "max", "exempt_shed_ridge"), ("eaves", "max", "exempt_shed_eaves"), ("storeys", "max", "exempt_shed_storeys"),
                           ("basement", "is", False), ("border", "min", "exempt_near_border"), ("other_building", "min", "exempt_shed_other_building"),
                           ("over_pipes", "is", False))
EXEMPT: dict[str, tuple[tuple[Limit, ...], ...]] = {   # R02: one tuple for each way to be exempt
    "shed": (SHED,),
    "extension": ((("area", "max", "exempt_extension_area"), ("supported", "is", True), ("storeys", "max", "exempt_extension_storeys"),
                   ("border", "min", "distance_minimum")),),   # V2
    "farm_building": ((("area", "max", "exempt_farm_area"), ("storeys", "max", "exempt_farm_storeys"), ("basement", "is", False),
                       ("border", "min", "distance_minimum")),),   # V2
    "terrace": ((("attached", "is", True), ("height", "max", "terrace_height"), ("out", "max", "terrace_out"), ("railing", "max", "terrace_railing"),
                 ("roofed", "is", False), ("border", "min", "exempt_near_border")),
                (("height", "max", "terrace_ground_height"), ("roofed", "is", False))),   # V16
    "screen": ((("height", "max", "screen_height"), ("length", "max", "screen_long"), ("several", "is", False), ("border", "min", "exempt_near_border")),
               (("height", "max", "screen_height"), ("length", "max", "screen_short"), ("several", "is", False))),
    "road_fence": ((("height", "max", "road_fence_height"), ("solid", "is", False)),),
    "sign": ((("area", "max", "exempt_sign_area"), ("flat_on_wall", "is", True), ("several", "is", False)),),
    "antenna": ((("height", "max", "antenna_height"), ("several", "is", False), ("danger", "is", False)),),
    "retaining_wall": ((("height", "max", "low_wall_height"), ("border", "min", "exempt_near_border")),
                       (("height", "max", "high_wall_height"), ("border", "min", "high_wall_border"))),
    "driveway": ((("border", "min", "exempt_near_border"), ("large_terrain_change", "is", False)),),
    "inside_work": ((("within_unit", "is", True), ("load_bearing", "is", False)),),
    "solar_roof": ((("small_house", "is", True), ("follows_roof", "is", True), ("breaks_fire_wall", "is", False), ("border", "min", "solar_border")),),
    "solar_wall": ((("small_house", "is", True), ("area", "max", "solar_wall_area"), ("flat_on_wall", "is", True), ("breaks_fire_wall", "is", False),
                    ("border", "min", "solar_border")),),
    "insulation": ((("small_house", "is", True), ("centimetres", "max", "insulation_thickness"), ("load_bearing", "is", False), ("changes_character", "is", False),
                    ("breaks_fire_wall", "is", False), ("distance_still_kept", "is", True)),),
    "charging": ((("area", "max", "charging_area"), ("area_set_aside", "is", True)),),
}
BY_AREA_TYPE: dict[str, tuple[Limit, ...]] = {   # R02: the limit that follows the kind of area stands as "*", and is found in TYPE_LIMITS
    "fill": (("area_type", "known", None), ("change", "max", "*"), ("border", "min", "exempt_near_border"), ("large_terrain_change", "is", False)),
    "solar_ground": (("area_type", "known", None), ("area", "max", "*"), ("height", "max", "solar_ground_height"), ("border", "min", "solar_border"),
                     ("built_property", "is", True), ("fixed", "is", True)),
}
TYPE_LIMITS = {"fill": {"spread": "fill_spread", "dense": "fill_dense", "terraced": "fill_terraced"},
               "solar_ground": {"spread": "solar_ground_spread", "dense": "solar_ground_dense", "terraced": "solar_ground_dense"}}
ALONE: dict[str, tuple[tuple[Limit, ...], ...]] = {   # R05: what the owner may apply for without firms
    "shed": ((("built_property", "is", True), ("dwelling_use", "is", False), ("area", "max", "alone_shed_area"), ("storeys", "max", "alone_shed_storeys")),),
    "extension": ((("built_property", "is", True), ("area", "max", "alone_extension_area")),),
    "farm_building": ((("area", "max", "alone_farm_area"),),),
    "sign": ((("built_property", "is", True), ("area", "max", "alone_sign_area"), ("flat_on_wall", "is", True), ("several", "is", False), ("danger", "is", False)),
             (("built_property", "is", True), ("flat_on_wall", "is", False), ("height", "max", "alone_sign_height"), ("width", "max", "alone_sign_width"), ("several", "is", False),
              ("danger", "is", False))),
    "change_of_use": ((("within_unit", "is", True),),),
    "small_dwelling": ((("built_property", "is", True), ("area", "max", "small_dwelling_area"), ("units", "max", "small_dwelling_units"),
                        ("storeys", "max", "small_dwelling_storeys"), ("basement", "is", False), ("height", "max", "small_dwelling_height"),
                        ("chimney", "is", False)),),   # V3
}
FIRMS = ("new_dwelling", "chimney", "structural_change")   # R06
REPORTED = ("shed", "extension", "farm_building")   # R04


def _number(basis: Mapping[str, Any], name: str) -> Fraction:
    """A limit in the law that has one value for every day."""
    return Fraction(str(rate(basis, name, "2026-12-24")))


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _weeks(basis: Mapping[str, Any], name: str) -> timedelta:
    return timedelta(weeks=int(_number(basis, name)))


def _days(basis: Mapping[str, Any], name: str) -> timedelta:
    return timedelta(days=int(_number(basis, name)))


def _months(day: date, count: int) -> date:
    """The same day number ``count`` months later, or the last day of that month."""
    month = day.month - 1 + count
    first = date(day.year + month // 12, month % 12 + 1, 1)
    following = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return first.replace(day=min(day.day, (following - timedelta(days=1)).day))


def _working_day(day: date) -> date:
    """The day itself, or the next working day when it is a Saturday, a Sunday or a public holiday (V7)."""
    while _day_off(day):
        day += timedelta(days=1)
    return day


def _try(basis: Mapping[str, Any], given: Mapping[str, Any], ways: tuple[tuple[Limit, ...], ...]) -> tuple[list[str], list[str]]:
    """What is over the limit and what is not known, for the way that lies nearest."""
    found = []
    for limits in ways:
        over, unknown = [], []
        for field, how, bound in limits:
            value = given.get(field)
            if value is None:
                unknown.append(field)
            elif how == "known":
                continue
            elif how == "is":
                if value is not bound:
                    over.append(field)
            else:
                size, limit = Fraction(str(value)), _number(basis, bound)
                if (size > limit) if how == "max" else (size < limit):
                    over.append(field)
        found.append((over, unknown))
    return min(found, key=lambda way: (len(way[0]), len(way[1])))


# --- before the application ---------------------------------------------------------------------------------------------

def route(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R01 to R06: exempt, the owner alone, firms, or a person must say. The plan still counts for what is exempt."""
    what = given["what"]
    over: list[str] = []
    unknown: list[str] = []
    way: str | None = None
    exempt = EXEMPT.get(what)
    if what in BY_AREA_TYPE:   # not told what kind of area: too much for the widest limit is too much everywhere
        limit = TYPE_LIMITS[what][given.get("area_type") or "spread"]
        exempt = (tuple((field, how, limit if bound == "*" else bound) for field, how, bound in BY_AREA_TYPE[what]),)
    if what == "temporary" and (given["from"] is None or given["to"] is None):
        unknown = [field for field in ("from", "to") if given[field] is None]
    elif what == "temporary":
        start, end = _day(given["from"]), _day(given["to"])
        if end <= _months(start, int(_number(basis, "temporary_exempt_months"))):
            way = "exempt"
        else:
            way = "alone" if end <= _months(start, 12 * int(_number(basis, "temporary_alone_years"))) else "firms"
    elif what in FIRMS:
        way = "firms"
    elif what == "property":
        way = "alone"
    if way is None and exempt:
        over, unknown = _try(basis, given, exempt)
        way = None if unknown and not over else ("exempt" if not over else "next")
    if way == "next" or (way is None and not exempt and not unknown):
        if what in ALONE:
            too_big, unknown = _try(basis, given, ALONE[what])
            way = None if unknown and not too_big else ("alone" if not too_big else "firms")
            over = over or too_big
        else:
            way, unknown = "person", []   # R05: other small works, by the kommune's judgement
    if way in ("exempt", "alone", "firms", "person"):
        unknown = []
    needs = None if given["plan"] == "unclear" else given["plan"] in ("not_in_line", "only_utilisation")
    if given["plan"] == "only_utilisation" and what == "insulation" and way == "exempt":   # § 4-4 frees this from the plan's limit on how much may be built
        needs = False
    return {"route": way, "over": over, "missing": unknown, "needs_dispensation": needs, "report_when_finished": way == "exempt" and what in REPORTED,
            "handled_by": "person" if way == "person" or needs is None else "system"}


def neighbour_notice(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R08, R09: must the neighbours be told, how long may they answer, and is the notice still fresh when the application is sent."""
    sent, ready = given["sent"] and _day(given["sent"]), given["material_ready"] and _day(given["material_ready"])
    unsent = given["application_sent"] is None   # the notice goes out before the application: the day asked about is then the day of the notice
    applied = _day(given["application_sent"] or given["sent"] or given["told_with_plan"] or "9999-12-31")
    by_plan = given["told_with_plan"] is not None and given["plan_is_detailed"] and applied <= _months(_day(given["told_with_plan"]), 12 * int(_number(basis, "plan_notice_years")))
    needed = not (given["only_inside"] or given["after_accident"] or given["all_agreed_in_writing"] or given["part"] == "start" or by_plan)
    if needed and given["little_affected"]:
        return {"needed": None, "reply_by": None, "must_wait": False, "new_notice": False, "handled_by": "person"}
    if not needed:
        return {"needed": False, "reply_by": None, "must_wait": False, "new_notice": False, "handled_by": "system"}
    old = bool(sent) and applied > _months(sent, 12 * int(_number(basis, "notice_years")))
    if not sent or not ready:
        return {"needed": True, "reply_by": None, "must_wait": True, "new_notice": old, "handled_by": "system"}
    reply_by = max(sent, ready) + _weeks(basis, "neighbour_weeks")
    return {"needed": True, "reply_by": reply_by.isoformat(), "must_wait": None if unsent else applied <= reply_by, "new_notice": old, "handled_by": "system"}


# --- is everything there ------------------------------------------------------------------------------------------------

FUNDAMENTAL = ("site_plan", "drawings", "neighbour_receipts", "responsibility_declarations")   # R11, V5


def completeness(given: Mapping[str, Any]) -> dict[str, Any]:
    """R10, R11: the list for this kind of application, and whether the clock starts with what is there."""
    needed = ["owner_named", "property", "description", "signature", "site_plan"]
    if given["work"] == "property":
        needed += ["new_borders"]
    else:
        needed += ["drawings", "size", "distances", "plan_statement", "hazard_statement"]
    if not given["notice_not_needed"]:
        needed += ["neighbour_receipts"]
    if given["remarks"]:
        needed += ["answer_to_remarks"]
    if given["dispensation"]:
        needed += ["dispensation_reason"]
    if given["by_firms"]:
        needed += ["implementation_plan", "responsibility_declarations"]
    if given["work"] == "demolition":
        needed += ["creditors_told"]
    if given["work"] == "temporary":
        needed += ["duration"]
    if given["foreign_language"]:
        needed += ["translation"]
    missing = [name for name in needed if name not in given["has"]]
    if not missing:
        clock = "starts"
    else:
        clock = "does_not_start" if set(missing) & set(FUNDAMENTAL) else "starts_and_pauses"
    return {"complete": not missing, "missing": missing, "clock": clock}


def waste_plan(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R34: works that need a waste plan now and a report at the end."""
    area = _number(basis, "waste_new_area" if given["work"] == "new" else "waste_change_area")
    return {"waste_plan": Fraction(str(given["area"])) > area or Fraction(str(given["tonnes"])) > _number(basis, "waste_tonnes")}


# --- the clock ----------------------------------------------------------------------------------------------------------

def clock(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R13: three or twelve weeks, and what a late kommune loses."""
    long, short = int(_number(basis, "long_weeks")), int(_number(basis, "short_weeks"))
    asked = given["application"]
    if asked == "start":
        return {"weeks": short, "if_late": "may_start", "handled_by": "system"}
    if asked == "completion":
        return {"weeks": short, "if_late": "may_use", "handled_by": "system"}
    if asked == "temporary_use":
        return {"weeks": short, "if_late": "nothing_stated", "handled_by": "system"}
    if asked in ("frame", "dispensation_only"):
        return {"weeks": long, "if_late": "fee_back", "handled_by": "system"}
    remarks_count = given["by_firms"] and given["remarks"]   # remarks do not matter when the owner applies alone
    if given["in_line"] is False or given["other_authority"] or remarks_count:
        return {"weeks": long, "if_late": "fee_back", "handled_by": "system"}
    if given["in_line"] is None:
        return {"weeks": None, "if_late": None, "handled_by": "person"}
    return {"weeks": short, "if_late": "permit_counts_as_given", "handled_by": "system"}


def _run(due: date, given: Mapping[str, Any], told_on: date | None = None) -> date | None:
    """The day the clock ends when the stops are added, or None while it stands still. After ``told_on`` only later stops count."""
    counted_to = date.min
    for stop in sorted(given["stops"], key=lambda s: (s["from"], s["to"] or "9999-12-31")):
        begins = _day(stop["from"])
        if stop["why"] == "authorities" and not given["plan_dispensation"]:
            continue
        if begins > _working_day(due):   # a question sent after the deadline saves nothing
            continue
        if stop["to"] is None:
            return None
        ends = _day(stop["to"])
        if told_on is None or begins > told_on:
            if begins > due:   # the clock was still running, on the days off the deadline is moved past (V6)
                due = _working_day(due)
            due += max(ends - max(begins, counted_to), timedelta(0))
        counted_to = max(counted_to, ends)
    return _working_day(due)


def due_day(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R14, R15: the last day to decide. Days the applicant, the authorities in a plan dispensation or the fee take are added once."""
    if not given["clock_starts"] or given["complete_on"] is None:
        return {"due": None, "state": "not_started"}
    due = _run(_day(given["complete_on"]) + timedelta(weeks=given["weeks"]), given)
    agreed, longer = given["agreed_day"], given["extended"]
    state = "running"
    if due and longer and _day(longer["told_on"]) <= due and _day(longer["to"]) > due:   # V8, V15
        due, state = _run(_day(longer["to"]), given, _day(longer["told_on"])), "extended"
    if agreed and (due is None or _day(agreed) > due):   # V15: an agreement can only give more time
        return {"due": agreed, "state": "agreed"}
    return {"due": due and due.isoformat(), "state": state if due else "paused"}


def refund(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R16: a quarter of the whole fee for each week begun, and never more than the fee."""
    late = (_day(given["decided"]) - _day(given["due"])).days
    weeks = -(-late // 7) if late > 0 and given["if_late"] == "fee_back" else 0
    share = min(_number(basis, "refund_percent") * weeks, Fraction(100))
    back = Fraction(str(given["fee"])) * share / 100
    return {"weeks_begun": weeks, "refund": int(back) if back.denominator == 1 else float(back)}


def other_authority(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R17: four weeks to answer. Silence is no consent where the law asks for one."""
    answer_by = _working_day(_day(given["sent"]) + _weeks(basis, "authority_weeks"))   # V7
    longer = given["extended"]
    if longer and _day(longer["told_on"]) <= answer_by:
        answer_by = max(answer_by, _working_day(_day(longer["to"])))
    answered = given["answered"] is not None and given["answered"] <= given["day"]
    return {"answer_by": answer_by.isoformat(), "may_be_decided": answered or (not given["consent_needed"] and _day(given["day"]) > answer_by)}


def old_building(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R18: a building from before 1850 that is to be torn down or changed much."""
    must = given["built"] < _number(basis, "old_building_year") and given["work"] in ("demolition", "large_change")
    if not must:
        return {"send_to_heritage": False, "earliest_decision": None}
    return {"send_to_heritage": True, "earliest_decision": (_day(given["sent"]) + _weeks(basis, "heritage_weeks")).isoformat()}


# --- what the assessment rests on ---------------------------------------------------------------------------------------

def rights(given: Mapping[str, Any]) -> dict[str, Any]:
    """R20: the kommune turns an application away only when it is obvious that the right is missing."""
    if given["right_to_build"] == "obviously_missing" and not given["before_land_court"]:
        return {"then": "propose_rejection", "handled_by": "person"}
    return {"then": "go_on", "handled_by": "system"}


def plan_in_use(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R21: a late kommune is held to the plan of the day the deadline ran out. An old private plan must be looked through."""
    late = _day(given["day"]) > _day(given["due"])
    held = late and not given["ban_in_time"] and not given["state_or_regional_plan"]
    old = given["private_plan_adopted"] is not None and not given["plan_work_started"]
    old = old and _day(given["day"]) > _months(_day(given["private_plan_adopted"]), 12 * int(_number(basis, "old_plan_years")))
    return {"use_plan_of": given["due"] if held else given["day"], "check_that_plan_is_updated": old}


def shore(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R22: the ban within 100 metres of the sea, or within the line a plan has set."""
    line = _number(basis, "shore_metres") if given["plan_line"] is None else Fraction(str(given["plan_line"]))
    free = given["only_facade"] or given["allowed_in_plan_for_farm_or_fishing"]
    return {"banned": not free and Fraction(str(given["metres_from_sea"])) < line}


def placement(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R23: half the height and at least four metres to the border, and when the height needs a plan."""
    half = Fraction(str(given["height_to_border"])) / 2
    required = Fraction(str(given["plan_distance"])) if given["plan_distance"] is not None else max(half, _number(basis, "distance_minimum"))
    if Fraction(str(given["border"])) >= required:
        distance = "ok"
    elif given["plan_distance"] is not None:
        distance = "needs_dispensation"
    elif given["written_consent"]:
        distance = "may_be_approved_by_consent"
    elif given["garage_or_shed"] and Fraction(str(given["area"])) <= _number(basis, "near_border_area"):
        distance = "may_be_approved_as_small"
    else:
        distance = "needs_dispensation"
    high = [Fraction(str(given["eaves"])) > _number(basis, "plan_eaves"), Fraction(str(given["ridge"])) > _number(basis, "plan_ridge")]
    height = "ok" if not any(high) or given["plan_allows_height"] else ("needs_plan" if all(high) else "person")   # V9
    return {"required_metres": float(required), "distance": distance, "height": height}


def dispensation(given: Mapping[str, Any]) -> dict[str, Any]:
    """R26, R27: what must be in place, and the law's two conditions as a person has judged them. The kommune may still say no."""
    if given["from"] in ("procedure", "chapter_17", "chapter_12a"):
        return {"missing": [], "may_be_given": False}
    missing = [] if given["reasoned"] else ["reason"]
    if given["neighbours"] == "not_told":
        missing.append("neighbours")
    if given["from"] in ("plan", "plan_duty", "shore") and given["touches_authority"] and not given["authority_had_its_say"]:
        missing.append("authorities")
    judged = (given["purpose_much_set_aside"], given["gains_clearly_greater"])
    if missing or None in judged:
        return {"missing": missing, "may_be_given": None}
    return {"missing": [], "may_be_given": judged == (False, True)}


def ban(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R28: a ban stops an application only if the applicant was warned before the deadline and the ban came within eight weeks."""
    due = _day(given["due"])
    warned = given["warned"] is not None and _day(given["warned"]) <= due
    return {"stops_the_application": warned and _day(given["adopted"]) <= due + _weeks(basis, "ban_weeks")}


# --- the decision and after ---------------------------------------------------------------------------------------------

def letter(given: Mapping[str, Any]) -> dict[str, Any]:
    """R30: what the letter must say."""
    needed = ["decision", "rules_used", "facts", "how_to_complain", "deadline_to_complain", "who_decides_complaint", "right_to_see_documents", "right_to_ask_for_delay", "fee", "checked_by_machine"]
    if given["remarks"]:
        needed += ["view_on_remarks"]
    if given["dispensation"]:
        needed += ["dispensation_reasons"]
    if given["outcome"] == "yes":
        needed += ["conditions", "how_long_it_lasts"]
    return {"missing": [part for part in needed if part not in given["has"]]}


def start(given: Mapping[str, Any]) -> dict[str, Any]:
    """R31: what must be in place before the work may begin."""
    needed = ("frame_conditions_met", "responsibility_in_place", "control_decided", "other_permits_in_place")
    missing = [name for name in needed if not given[name]]
    return {"may_get_start_permit": not missing, "missing": missing}


def validity(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R33: three years to begin, no pause of more than two, and no longer deadline."""
    begin_by = _months(_day(given["permit"]), 12 * int(_number(basis, "start_years")))
    begun = given["survey_ordered"] if given["work"] == "property" else given["started"]
    if begun is None or _day(begun) > begin_by:
        return {"last_day": begin_by.isoformat(), "valid": begun is None and _day(given["day"]) <= begin_by}
    if given["stopped_since"] is None or given["work"] == "property":
        return {"last_day": None, "valid": True}
    pause_to = _months(_day(given["stopped_since"]), 12 * int(_number(basis, "pause_years")))
    return {"last_day": pause_to.isoformat(), "valid": _day(given["day"]) <= pause_to}


def completion(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R34: the final certificate. The climate account came with the change on 1 January 2027."""
    if given["work"] in ("property", "short_temporary", "time_limited_sign"):
        return {"answer": "not_used", "missing": []}
    if given["permit_applied"] < "1998-01-01":
        return {"answer": "not_issued", "missing": []}
    needed = ["declaration_finished", "papers_handed_to_owner"]
    if given["by_firms"]:
        needed.append("implementation_plan")
    if given["independent_control"]:
        needed.append("control_done")
    if given["waste_plan"]:
        needed.append("waste_report")
    if given["adjusted"]:
        needed.append("as_built")
    old_rules = given["chose_old_rules"] and given["permit_applied"] < "2027-07-01"
    if given["climate_account"] and given["day"] >= "2027-01-01" and not old_rules:
        needed.append("climate_account_handed_over")
    missing = [name for name in needed if name not in given["has"]]
    if given["work_left"]:
        return {"answer": "temporary_use_instead", "missing": missing}
    return {"answer": "missing_papers" if missing else "issue", "missing": missing}


def temporary_use(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R35: what must be there before a person judges whether the building may be used while a little is left."""
    missing = [name for name in ("work_left_listed", "finish_day") if name not in given["has"]]
    if given["by_firms"] and "implementation_plan" not in given["has"]:
        missing.append("implementation_plan")
    if given["safe_on"] is None or _day(given["safe_on"]) > _day(given["applied"]) + _days(basis, "safety_days"):
        missing.append("safe_within_the_deadline")
    return {"missing": missing, "handled_by": "system" if missing else "person"}


# --- complaints and other deadlines -------------------------------------------------------------------------------------

def complaint(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R36: three weeks from when the letter came. Others than the applicant can never go past three months after a yes."""
    decided, sent = _day(given["decided"]), _day(given["complained"])
    last = _day(given["told_or_knew"]) + _weeks(basis, "complaint_weeks")
    if given["who"] == "other" and given["outcome"] == "yes":
        last = min(last, _months(decided, int(_number(basis, "others_months"))))
    last = _working_day(last)
    if sent <= last:
        then = "person" if sent > _months(decided, 12) else "handle"   # the letter came very late
    else:
        then = "reject" if sent > _months(decided, 12) else "person"
    return {"last_day": last.isoformat(), "then": then}


def appeal_result(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """R41: what the kommune does when the state administrator has answered. A decision that is annulled gives twelve new weeks."""
    if given["outcome"] == "annulled":
        return {"then": "decide_again", "new_due": _working_day(_day(given["returned_on"]) + _weeks(basis, "long_weeks")).isoformat()}
    return {"then": "follow_new_decision" if given["outcome"] == "changed" else "decision_stands", "new_due": None}


def deadline(basis: Mapping[str, Any], given: Mapping[str, Any]) -> dict[str, Any]:
    """The last day of a deadline that starts on one day. The public bodies' own time for a case moves past days off (V7)."""
    day = _day(given["start"])
    ends = {
        "hold_conference": lambda: _working_day(day + _days(basis, "conference_days")),   # R07
        "hold_conference_after_fire": lambda: _working_day(day + _days(basis, "conference_fire_days")),   # R07
        "report_exempt_building": lambda: day + _weeks(basis, "report_weeks"),   # R04
        "interim_reply": lambda: _months(day, int(_number(basis, "interim_months"))),   # R12
        "send_complaint_on": lambda: _working_day(day + _weeks(basis, "complaint_prepare_weeks")),   # R37
        "decide_complaint": lambda: _working_day(day + _weeks(basis, "appeal_weeks")),   # R37
        "decide_complaint_work_on_hold": lambda: _working_day(day + _weeks(basis, "appeal_hold_weeks")),   # R37
        "answer_loss_of_responsibility": lambda: day + _weeks(basis, "firm_answer_weeks"),   # R39
    }
    return {"last_day": ends[given["what"]]().isoformat()}


def answer(basis: Mapping[str, Any], test: Mapping[str, Any]) -> dict[str, Any]:
    """The answer to one test case, in the shape of its ``expect``."""
    given = test["given"]
    with_rates = {"route": route, "neighbour": neighbour_notice, "waste": waste_plan, "clock": clock, "due": due_day, "refund": refund, "authority": other_authority,
                  "old_building": old_building, "plan": plan_in_use, "shore": shore, "placement": placement, "ban": ban, "validity": validity,
                  "completion": completion, "temporary_use": temporary_use, "complaint": complaint, "appeal_result": appeal_result, "deadline": deadline}
    without = {"application": completeness, "rights": rights, "dispensation": dispensation, "letter": letter, "start": start}
    kind = test["kind"]
    return with_rates[kind](basis, given) if kind in with_rates else without[kind](given)
