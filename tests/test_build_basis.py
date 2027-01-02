"""The build basis of a service (issue #191): the shipped files, the rules run on their test cases, and what the build makes of them."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from ogl_ontology.services import read_drafts
from ogl_ontology.services import build_basis as bases
from ogl_ontology.services.engines import ENGINES as CODE   # the code that runs the rules of each basis
from ogl_publish import buildbasis as read
from ogl_publish.export import export
from ogl_publish.modeltext import marking_faults
from ogl_publish.steps import buildbasis as step
from ogl_publish.store import load, open_readonly

from test_publish import BUILD_BASIS, BUILD_SOLUTIONS, S1, S2, SERVICE_TYPES, TYPE, TYPE_GONE, make_build, type_line

ROOT = Path(__file__).resolve().parents[1]
KNOWN = [t["id"] for t in read_drafts(ROOT / "core/publish/drafts/service_types.jsonl")["service_types"]]
LINES = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]
SHIPPED = bases.bases_of(LINES)
FIRST = SHIPPED["service_type:redusert-foreldrebetaling-i-barnehage"]


def give(tmp_path: Path, lines: list[dict]) -> None:
    """The service types of the small build and these lines as its file of drafts."""
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(line) + "\n" for line in (*map(type_line, SERVICE_TYPES), *lines)), "utf-8")


def rebuilt(tmp_path: Path, basis: dict | None, solutions: dict = BUILD_SOLUTIONS):
    build = make_build(tmp_path)
    give(tmp_path, [*(bases.basis_lines(basis) if basis else []), *bases.solution_lines(solutions)])
    for name in ("service_build_basis", "service_solution"):
        build.tables.pop(name)
    build.checks.clear()
    step.run(build, {})
    return build


# --- the shipped files ------------------------------------------------------------------------------------------

def test_the_shipped_files_follow_the_rules():
    for basis in SHIPPED.values():
        bases.check_basis(basis, KNOWN)
    bases.check_solutions(bases.solutions_of(LINES), KNOWN)


SFO = SHIPPED["service_type:redusert-foreldrebetaling-i-sfo"]
CARE_HOME, HOME_HELP, LICENCE = (SHIPPED[f"service_type:{name}"] for name in ("plass-i-sykehjem", "helse-og-omsorgstjenester-i-hjemmet", "skjenkebevilling"))


def test_every_basis_has_code_that_runs_its_rules():
    assert set(CODE) == set(SHIPPED)


@pytest.mark.parametrize(("basis", "test"), [(b, t) for b in SHIPPED.values() for t in b["tests"]], ids=lambda v: v["service_type"][-3:] if "tests" in v else v["id"])
def test_the_rules_give_the_answer_of_every_test_case(basis: dict, test: dict):
    assert CODE[basis["service_type"]].answer(basis, test) == test["expect"]


# One fault each in the code that runs the rules. An agent that built from the first version found that eight such faults
# passed every test case; a test set that lets a wrong rule through does not say that a prototype is right.
FAULTS = {
    "a child registered elsewhere is handled here": ('if not given["child_registered_here"]', "if False"),
    "the wrong parent may apply": ('"system" if given["same_home"] else "person"', '"system"'),
    "every family applies again each year": ('return {"new_decision": given["application_still_holds"]', 'return {"new_decision": False'),
    "a higher income gives a new decision": ('"income_rises": False', '"income_rises": True'),
    "the lower price of the least central kommuner is forgotten": ('"max_price_month_least_central"', '"max_price_month"'),
    "core hours are taken off the agreed hours": ("fee *= (full - free) / full", 'fee *= (_exact(child["hours"]) - free) / _exact(child["hours"])'),
    "a spouse does not count": ('"applicant", "spouse", "registered_partner"', '"applicant", "registered_partner"'),
    "a registered partner does not count": ('"applicant", "spouse", "registered_partner"', '"applicant", "spouse"'),
    "40 hours is full time": ('child["hours"] < 41', 'child["hours"] < 40'),
    "41 hours is part time": ('child["hours"] < 41', 'child["hours"] < 42'),
    "an income on the limit gives core hours": ('income < rate(basis, "core', 'income <= rate(basis, "core'),
    "core hours start a year late": ('child["turns"] >= 2', 'child["turns"] >= 3'),
    "a lasting drop is forgotten for core hours": ('income < rate(basis, "core', '(given["income"] or 0) < rate(basis, "core'),
    "a higher new income counts as a drop": ("lower < income", "lower != income"),
    "siblings are taken as they are listed": ('key=lambda n: -children[n]["turns"]', "key=lambda n: n"),
    "the third child pays as the second": ("shares[min(place, 2)]", "shares[min(place, 1)]"),
    "the year is twelve payments": ("/ months * shares", "/ 12 * shares"),
    "eleven months together is enough": (">= 12", ">= 11"),
    "a child of school age is treated as the others": ('and not c.get("postponed_start")', "and False"),
    "postponed school start is forgotten": ('and not c.get("postponed_start")', ""),
    "no income is read as a zero that is right": ("if not income:", "if income is None:"),
    "capital income is forgotten": ('("personal_income", "capital_income")', '("personal_income",)'),
    "a complaint has two weeks": ("weeks=3", "weeks=2"),
    "a late application is for a year that is over": ("date(first.year + (first.month > 7), 7, 31)", "date(start.year + 1 + (first > date(start.year + 1, 7, 31)), 7, 31)"),
    "an application on 1 August waits a month": (" else asked if (asked.month, asked.day) == (8, 1)", ""),
    "a deadline may end on a Saturday": ("day.weekday() >= 5", "day.weekday() >= 6"),
    "a deadline may end at Easter": ("(-3, -2, 1, 39, 50)", "()"),
    "a deadline may end on 17 May": ("(5, 17), ", ""),
    "a deadline may end at Christmas": (", (12, 25), (12, 26)", ""),
    "sibling discount is not covered": ('min(given["price"], given["zone_max"]) - given["family_pays"]', 'given["zone_max"] * 0.7 - given["family_pays"]'),
}


SFO_FAULTS = {
    "a private school is taken with": ('if given["private_school"]', "if False"),
    "the wrong parent may apply": ('"system" if given["same_home"] else "person"', '"system"'),
    "food is counted in the price": ('given["price"] - given["food"]', 'given["price"]'),
    "the free hours are taken off before six per cent": ("year = sum(_exact(p[\"full\"])", "year = sum(_exact(p.get(\"after_free_hours\") or p[\"full\"])"),
    "the free hours are forgotten": ("[fee * share * left,", "[fee * share,"),
    "the free hours come off as kroner": ("[fee * share * left,", "[max(Fraction(0), fee * share - full * (1 - left)),"),
    "a sibling discount is forgotten": ("[fee * share * left,", "[fee * left,"),
    "the third child pays as the second": ("shares[min(place, len(shares) - 1)]", "shares[min(place, 1, len(shares) - 1)]"),
    "siblings are taken as they are listed": ('key=lambda n: -children[n]["grade"]', "key=lambda n: n"),
    "the youngest child comes first": ('key=lambda n: -children[n]["grade"]', 'key=lambda n: children[n]["grade"]'),
    "one month is compared, not the year": ("if year > limit else full", "if full * 11 > limit else full"),
    "the year is twelve payments": ('int(rate(basis, "months_paid", ""))', "12"),
    "the amount is rounded to the nearest krone": ("fees.append(floor(", "fees.append(round("),
    "free hours on the fourth grade": ('child["grade"] <= rate(basis, "last_grade_free_hours", "")', 'child["grade"] <= 4'),
    "no free hours on the third grade": ('child["grade"] <= rate(basis, "last_grade_free_hours", "")', 'child["grade"] <= 2'),
    "the kommune's own scheme is forgotten": ("*map(_exact, own)", ""),
    "the kommune's own scheme always wins": ("floor(min([", "floor((lambda v: v[1] if len(v) > 1 else v[0])(["),
    "an income on the kommune's limit is under it": ('< s["income_below"]', '<= s["income_below"]'),
    "the old income is held against the kommune's limit": ("(lower if drop else income) < s", "income < s"),
    "a dear month costs less, a cheap month costs more": ("min(full, limit /", "(limit /"),
    "a sibling on the sixth grade does not count": ("for place, number in enumerate(sorted(range(len(children)),", "for place, number in enumerate(sorted((n for n in range(len(children)) if children[n]['grade'] <= 4),"),
    "special needs stop at the sixth grade": ("LAST_GRADE_SPECIAL_NEEDS = 7", "LAST_GRADE_SPECIAL_NEEDS = 6"),
    "older children without special needs are free": ('bool(child.get("special_needs")) and', ''),
    "a free place waits for the income": ("if _is_free(child, last, free_hours, always)", "if income is not None and _is_free(child, last, free_hours, always)"),
    "a higher new income counts as a drop": ("lower < income", "lower != income"),
    "a lasting drop is decided by the system": (' + ["R10"] * drop', ""),
    "no income is read as a zero that is right": ('given["income"] or None', 'given["income"]'),
    "a price that is missing is read as full price": ('or free_hours and p.get("after_free_hours") is None', ""),
}

CARE_HOME_FAULTS = {
    "being told the day after is in time": ('given["told"] <= given["agreed"]', "True"),
    "a child without income pays": ('"pays": given["has_own_income"]', '"pays": True'),
    "a system judges a changed income": ('"person" if given["what"] == "income_changes" else "system"', '"system"'),
    "Nav is asked for more than the benefit": ('min(given["fee"], given["benefit"])', 'given["fee"]'),
    "the kommune's lower rate is not used": ('min(given["local"], given["highest"])', 'given["highest"]'),
    "a resident with nothing is charged": ("max(Fraction(0), left - keeps)", "left - keeps"),
    "the free amount is forgotten": ("min(left, g) - free)", "min(left, g))"),
    "the lower share is used on everything": ('r("share_above") * max', 'r("share_below") * max'),
    "the resident keeps nothing": ("fee = min(fee, max(Fraction(0), left - keeps))", "pass"),
    "the cost of the stay is no limit": ('fee = min(fee, _exact(given["real_cost"]))', "pass"),
    "a double room gives no higher free amount": ('given.get("months_in_double_room", 0)', "0"),
    "the family deduction is forgotten": ('_exact(given.get("deduction", 0))', "0"),
    "a pension under a special law is left to the system": ('"person" if given.get("special_law_pension") else "system"', '"system"'),
    "relief at an institution costs something": ('in ("relief", "emergency")', 'in ("emergency",)'),
    "emergency help costs something": ('in ("relief", "emergency")', 'in ("relief",)'),
    "a day place costs as a day and night": ('"day_or_night_rate" if given.get("part_of_day")', '"short_stay_rate" if given.get("part_of_day")'),
    "days earlier in the year are forgotten": ('given["from"]), given.get("days_before_this_year", 0)', 'given["from"]), 0'),
    "the days are not counted anew at new year": ("(today.month, today.day) == (1, 1)", "False"),
    "61 days go by the rate": ('if used < rate(basis, "days_before_income_fee"', 'if used <= rate(basis, "days_before_income_fee"'),
    "a stay just before is not counted": ('given.get("straight_from_institution_since") or given["moved_in"]', 'given["moved_in"]'),
    "60 days this year give a free month": ('>= rate(basis, "days_before_income_fee", given["moved_in"])', '> rate(basis, "days_before_income_fee", given["moved_in"])'),
    "a gain on a sale is counted": ('if s["kind"] in COUNTED)', "if True)"),
    "tax is not taken off": ('total - given["tax"] - given["debt_interest"]', 'total - given["debt_interest"]'),
    "interest on debt is not taken off": ('total - given["tax"] - given["debt_interest"]', 'total - given["tax"]'),
    "a year with debt gives a negative income": ('max(0, total - given["tax"]', '(total - given["tax"]'),
    "a cohabitant is a spouse": ('if given.get("cohabitant"):', "if False:"),
    "a child of 18 always counts": ("if age < 18 or age < 20 and", "if age < 20 or age < 20 and"),
    "a child of 18 at school does not count": ("if age < 18 or age < 20 and", "if age < 18 or age < 18 and"),
    "other pensions are forgotten": ('_exact(given.get("other_pensions", 0))', "0"),
    "the spouse's own income is forgotten": ('own = _exact(spouse.get("work_income", 0)) + _exact(spouse.get("national_insurance_pension", 0))', "own = 0"),
    "the deduction for a spouse never ends": ("day >= date(moved.year + 3, moved.month, 1)", "False"),
    "a spouse of 67 still counts": ('day.year - spouse["born"] >= 67', 'day.year - spouse["born"] >= 68'),
    "a complaint has three weeks": ("FOUR_WEEKS = 4", "FOUR_WEEKS = 3"),
    "a deadline may end on a day off": ("while _day_off(day):", "while False:"),
}
HOME_HELP_FAULTS = {
    "the child pays": ('"parents" if given["because_of_child_under_18"] else "recipient"', '"recipient"'),
    "savings are counted": ('"savings_count": False', '"savings_count": True'),
    "a system judges a changed income": ('"income_changes": "person"', '"income_changes": "system"'),
    "supervision costs something": ('"supervision", "relief", "needed_alarm")', '"relief", "needed_alarm")'),
    "personal care costs something": ('v["minutes"] for v in given["visits"] if v["task"] in PAID', 'v["minutes"] for v in given["visits"]'),
    "each visit is rounded": ("minutes = sum(v[\"minutes\"] for", "minutes = sum(30 * ceil(v[\"minutes\"] / 30) for"),
    "hours are rounded up": ("ceil(Fraction(minutes, 30) - Fraction(1, 2))", "ceil(Fraction(minutes, 30))"),
    "exactly between is rounded up": ("ceil(Fraction(minutes, 30) - Fraction(1, 2))", "floor(Fraction(minutes, 30) + Fraction(1, 2))"),
    "G is the one after 1 May": ('_new_year(given["day"])', 'given["day"]'),
    "an income on 2 G has the cap": ('if income < _exact(rate(basis, "cap_limit_in_g", "")) * g:', 'if income <= _exact(rate(basis, "cap_limit_in_g", "")) * g:'),
    "the national cap is forgotten": ('limits.append(_exact(rate(basis, "cap_under_two_g", given["day"])))', "pass"),
    "an income on a step's limit is under it": ('income < _exact(s["below_g"]) * g', 'income <= _exact(s["below_g"]) * g'),
    "own cost is no limit at all": ("limits = [fee, cost * hours]", "limits = [fee]"),
    "the yearly cap is forgotten": ('[_exact(step["cap_year"]) / 12]', "[]"),
    "the monthly cap is forgotten": ('[_exact(step["cap_month"])]', "[]"),
    "someone who has too little left is not heard": ('"person" if given.get("says_too_little_left") else "system"', '"system"'),
    "a cohabitant does not count": ('("recipient", "spouse", "cohabitant")', '("recipient", "spouse")'),
    "a child always counts": ('and given.get("help_for_child", False)', ""),
    "a grown child counts": ('m["relation"] == "child" and m["under_18"]', 'm["relation"] == "child"'),
    "a spouse in a care home counts": ('or m.get("pays_for_long_stay")', ""),
    "help benefit is forgotten": ('+ m.get("help_benefit", 0)', ""),
    "care benefit is forgotten": ('- m.get("care_benefit", 0)', ""),
    "administration is forgotten": ('(1 + _exact(rate(basis, "administration_share", "")))', "1"),
    "a needed alarm costs something": ('free = given["need_assessed"] or', "free ="),
    "an alarm in a fixed package costs something": ('or not given["can_be_declined"]', ""),
    "an alarm nobody has assessed is charged": ('if given["need_assessed"] is None:', "if False:"),
}
LICENCE_FAULTS = {
    "statements are asked for before an ambulatory licence": ('if given.get("licence") == "ambulatory"', "if False"),
    "another company may hold the licence": ('{"allowed": given["runs_it_at_own_risk"]}', '{"allowed": True}'),
    "spirits alone are allowed": ("in ([1], [1, 2], [1, 2, 3])", "in ([1], [1, 2], [1, 2, 3], [3])"),
    "two companies share the premises": ('not given["hours_overlap"]', "True"),
    "one evening is put in the register": ('given["licence"] not in ONE_TIME}', "True}"),
    "licences go on without a review of the policy": ('given["council_reviewed_policy"] and ', ""),
    "licences go on without written criteria": ('(given["written_criteria"] or not given.get("only_some_places", True)) and ', ""),
    "licences go on without a decision in time": (' and given["decided_before_end"]', ""),
    "a festival may make its own beer": ('given["licence"] != "ordinary" or ', ""),
    "group 2 alone may be imported": (' or given["groups"] == [2]', ""),
    "serving goes on when the clocks go forward": ('"02:00" if given["clocks_go"] == "forward"', 'ends if given["clocks_go"] == "forward"'),
    "the clocks stop everyone at two": (' and "02:00" <= ends <= "03:00"', ""),
    "points without a warning": ('given["warned"] and ', ""),
    "points before the place could answer": (' and given["place_could_answer"]', ""),
    "a missing deputy is not seen": ('needed += ["deputy", "knowledge_test_deputy"]', "pass"),
    "an exemption from the deputy is forgotten": ('if not given.get("deputy_exemption"):', "if True:"),
    "outdoor serving needs nothing more": ('needed += ["outdoor_permission"]', "pass"),
    "a joint application needs nothing more": ('needed += ["general_manager", "establisher_test"]', "pass"),
    "spirits are served in unlawful hours": ('if not serving_hours(given)["within_the_law"]:', "if False:"),
    "a single event needs all papers": ('if given["licence"] in ONE_TIME:\n        needed', "if False:\n        needed"),
    "the police need not answer": ('needed = ["social_services", "police"]', 'needed = ["social_services"]'),
    "the social services need not answer": ('needed = ["social_services", "police"]', 'needed = ["police"]'),
    "the military are forgotten": ('["military"] if given.get("military_training_area") else []', "[]"),
    "a manager may be 19": ('given["age"] < 20', 'given["age"] < 19'),
    "a manager must be 21": ('given["age"] < 20', 'given["age"] < 21'),
    "a deputy must direct the serving": ('given["role"] == "manager" and', ""),
    "a single event needs the test": ('given["licence"] not in ONE_TIME and not given["passed_test"]', 'not given["passed_test"]'),
    "no answer from the police is no remarks": ('given["remarks"] is False', 'not given["remarks"]'),
    "a licence lasts four years whatever the election": ("min(end, _months(start, 48) - timedelta(days=1))", "(_months(start, 48) - timedelta(days=1))"),
    "the period ends in the election year": ("(0 - start.year) % 4", "(3 - start.year) % 4"),
    "the last day is not in the period": ("if start > end:", "if start >= end:"),
    "a late application keeps the licence alive": ('or date.fromisoformat(given["applied"]) > end', ""),
    "the old licence ends on the day of the decision": ("_months(decided.replace(day=1), 1) - timedelta(days=1)", "decided"),
    "the old licence may live past three months": ("min(latest, _months(decided", "max(latest, _months(decided"),
    "the kommune need not be told of a new owner": ('or not given["told_kommune"]', ""),
    "a new owner may apply after 31 days": ("timedelta(days=30):", "timedelta(days=31):"),
    "a new owner has 29 days": ("timedelta(days=30):", "timedelta(days=29):"),
    "the extra month is forgotten": ('4 if given.get("extra_month_given") else 3', "3"),
    "an estate must apply": ('if given["event"] == "death":', "if False:"),
    "a kommune may go past three at night": ("< end <= LAST", "< end"),
    "spirits may be served before one in the afternoon": ('"3": 13 * 60}', '"3": 6 * 60}'),
    "spirits may be served after wine has ended": ("legal = legal and end <= min(_minutes((local.get(g) or NORMAL[g])[1]) for g in (\"1\", \"2\"))", "pass"),
    "spirits may be served after beer has ended": ('for g in ("1", "2"))', 'for g in ("2",))'),
    "a guest staying the night may have spirits": ('and given["group"] != "3":', "and True:"),
    "a guest staying the night is as any other": ('if given.get("overnight_guest") and', "if False and"),
    "the closing hour is still open": ('_minutes(given["time"]) < _minutes(closes)', '_minutes(given["time"]) <= _minutes(closes)'),
    "the opening hour is still closed": ('_minutes(opens) <= _minutes(given["time"])', '_minutes(opens) < _minutes(given["time"])'),
    "there is no minimum fee": ('max(floor(fee), int(rate(basis, "fee_minimum", day)))', "floor(fee)"),
    "the fee is rounded up": ("max(floor(fee),", "max(-floor(-fee),"),
    "a lower fee is given by the system": ('"person" if given.get("asks_for_lower") else "system"', '"system"'),
    "a lower ambulatory fee is given by the system": ('given["day"]))), "handled_by": handled_by}', 'given["day"]))), "handled_by": "system"}'),
    "a settlement is made without a figure": ('if _unknown(given["sold"]) or', "if"),
    "licences for everyone need written criteria": (' or not given.get("only_some_places", True)', ""),
    "an ambulatory licence costs what the kommune likes": ('min(given["local_fee"], int(rate(basis, "fee_ambulatory", given["day"])))', 'given["local_fee"]'),
    "the settlement looks past the minimum": ('return max(floor(fee), int(rate(basis, "fee_minimum", day)))', 'return floor(fee) or int(rate(basis, "fee_minimum", day))'),
    "a kommune that does not settle still sends a bill": ('if not given["kommune_settles"]:', "if False:"),
    "a place nobody has visited is not seen": ("max(unseen, 3 * len(done) - sum(done), 0)", "max(3 * len(done) - sum(done), 0)"),
    "two controls for each place are enough": ("3 * len(done)", "2 * len(done)"),
    "the same breach twice in a control counts twice": ('for breach in set(control["breaches"]) - _counted_already(control))', 'for breach in control["breaches"] if breach not in _counted_already(control))'),
    "unsound operation is counted with what it rests on": ("- _counted_already(control)", ""),
    "a breach falls out though unsound operation gave no points": (' if "unsound_operation" in control["breaches"] else set()', ""),
    "a control with no breach moves the two years": ('if control["breaches"]]', "]"),
    "points never expire": ("> after", "> date.min"),
    "exactly two years is within": ("> after", ">= after"),
    "a new owner inherits the points": ('and control["on"] >= (given.get("transferred_on") or "")', ""),
    "points used in an earlier withdrawal count again": ('and control["on"] > (given.get("last_breach_in_earlier_withdrawal") or "")', ""),
    "the last breach of an earlier withdrawal counts again": ('control["on"] > (given.get("last_breach', 'control["on"] >= (given.get("last_breach'),
    "11 points are enough": ("if points < 12:", "if points < 10:"),
    "every withdrawal is a week": ("return 7 * weeks + (rest // 2 + 1 if rest else 0)", "return 7"),
    "an ambulatory licence gets points": ('if given["licence"] in ONE_TIME:\n        return {"points"', 'if False:\n        return {"points"'),
    "serving a minor gives four points": ('"served_under_18": 8', '"served_under_18": 4'),
    "the food licence has two months": ("timedelta(days=60)", "timedelta(days=61)"),
    "a complaint has four weeks": ("timedelta(weeks=3),", "timedelta(weeks=4),"),
    "a complaint may end on a day off": ('while what == "complain" and _day_off(ends):', "while False:"),
    "every deadline moves past days off": ('while what == "complain" and _day_off(ends):', "while _day_off(ends):"),
}
EVERY_FAULT = {FIRST["service_type"]: FAULTS, SFO["service_type"]: SFO_FAULTS, CARE_HOME["service_type"]: CARE_HOME_FAULTS, HOME_HELP["service_type"]: HOME_HELP_FAULTS, LICENCE["service_type"]: LICENCE_FAULTS}
EVERY_FAULT |= {f"service_type:{p.stem}": json.loads(p.read_text("utf-8")) for p in sorted((ROOT / "tests/basis_faults").glob("*.json"))}   # the later services, a file each


def test_every_basis_has_faults_that_must_be_caught():
    assert set(EVERY_FAULT) == set(SHIPPED)


@pytest.mark.parametrize(("basis", "name"), [(SHIPPED[service], n) for service, faults in EVERY_FAULT.items() for n in faults], ids=lambda v: v if isinstance(v, str) else v["service_type"][-3:])
def test_a_fault_in_a_rule_is_caught_by_a_test_case(basis: dict, name: str):
    right, wrong = EVERY_FAULT[basis["service_type"]][name]
    source = re.sub(r"^from \.", "from ogl_ontology.services.", Path(CODE[basis["service_type"]].__file__).read_text("utf-8"), flags=re.M)
    assert source.count(right) == 1, name
    broken: dict = {}
    exec(compile(source.replace(right, wrong), "broken", "exec"), broken)   # noqa: S102

    def right_answer(test: dict) -> bool:
        try:
            return broken["answer"](basis, test) == test["expect"]
        except (LookupError, TypeError, ValueError):   # a crash is caught too
            return False
    assert not all(map(right_answer, basis["tests"])), name


def test_the_first_service_has_answers_from_a_public_body():
    assert sum(t["origin"] == "official" for t in FIRST["tests"]) >= 5


def test_a_day_without_a_rate_is_an_error_and_not_the_nearest_rate():
    with pytest.raises(ValueError, match="no value for"):
        bases.rate(FIRST, "max_price_month", "2019-08-01")


# --- what a file may not do ---------------------------------------------------------------------------------------

def _changed(change) -> dict:
    basis = copy.deepcopy(BUILD_BASIS)
    change(basis)
    return basis


@pytest.mark.parametrize("change, words", [
    (lambda b: b.update(review_status="reviewed"), "unreviewed"),
    (lambda b: b.update(generated_by={}), "which model"),
    (lambda b: b.update(service_type="service_type:finnes-ikke"), "not a known"),
    (lambda b: b["rules"][0].update(basis=[]), "has no source"),
    (lambda b: b["rules"][0].update(basis=[{"source": "ukjent"}]), "not among the sources"),
    (lambda b: b["rules"][0]["basis"][0].pop("quote"), "without the section and its words"),
    (lambda b: b["rules"][0].update(kind="discretion"), "discretion is a person's"),
    (lambda b: b["process"][0].update(rules=[]), "every rule belongs to a step"),
    (lambda b: b["process"][0].pop("step"), "numbered from 1"),
    (lambda b: b.update(letter=[]), "letter is empty"),
    (lambda b: b["choices"][0].pop("who_decides"), "who decides it"),
    (lambda b: b["application"][0].update(rules=["R99"]), "names the rules it belongs to"),
    (lambda b: b["statuses"][0].update(next=["finnes-ikke"]), "every status can be reached"),
    (lambda b: b["sample_data"][0]["request"].update(child="1" * 11), "national identity number"),
    (lambda b: b["sample_data"][0]["request"].update(child="Barn 1"), "begins with SYNTETISK-"),
    (lambda b: b["sample_data"][0].update(response={"born": "2020-01-01"}), "begins with SYNTETISK-"),
    (lambda b: b["tests"][0]["given"].update(ukjent=1), "does not explain"),
    (lambda b: b["local_settings"][0].update(default=""), "until the kommune has decided"),
    (lambda b: b["local_settings"][0].update(rules=[]), "names the rules it belongs to"),
    (lambda b: b["local_settings"][0].update(basis=[]), "has no source"),
    (lambda b: b["statements"][0].pop("deadline"), "by what deadline"),
    (lambda b: b["lookups"][0].pop("as_of"), "the day it holds for"),
    (lambda b: b["lookups"][0]["groups"][0].pop("label"), "each with a value and a label"),
    (lambda b: b["rules"][0].pop("control"), "has a control"),
    (lambda b: b["tests"][0].pop("rules"), "names the rules it tries"),
    (lambda b: b["tests"][0].update(rules=["R99"]), "names the rules it tries"),
    (lambda b: b["requirements"][0].pop("quote"), "with the section and its words"),
    (lambda b: b["requirements"][1].pop("says"), "what it says otherwise"),
    (lambda b: b["requirements"][1].pop("outside"), "or a known reason to be outside"),
    (lambda b: b["requirements"][1].update(rules=["R01"]), "or a known reason to be outside"),
    (lambda b: b["requirements"][1].update(outside="glemt"), "or a known reason to be outside"),
    (lambda b: b["requirements"][1].update(words=[]), "own words as a list of sentences"),
    (lambda b: b["requirements"][0].update(words=["Loven skal sikre prøving."]), "own words as a list of sentences"),
    (lambda b: b["requirements"].pop(0), "carries no requirement"),
    (lambda b: (b["rules"].append({**b["rules"][0], "id": "R02"}), b["process"][0]["rules"].append("R02"), b["requirements"][0]["rules"].append("R02")), "no test tries it"),
    (lambda b: b["statements"][0].update(rules=["R99"]), "names the rules it belongs to"),
    (lambda b: (b["tests"][0].update(kind="event"), b.update(test_words=[{"word": "applied", "says": "søkt"}])), "does not have in Norwegian"),
    (lambda b: b["tests"][0].update(kind="licence"), "give their words in test_words"),
    (lambda b: b["sources"][1].pop("state_note"), "does not say why"),
    (lambda b: b["tests"][0].update(origin="official"), "official answer with its source"),
])
def test_a_file_that_breaks_a_rule_is_refused(change, words):
    with pytest.raises(ValueError, match=words):
        bases.check_basis(_changed(change), [TYPE])


@pytest.mark.parametrize("change, words", [
    ({"licence": None}, "open source with a licence"), ({"url": "http://example.no"}, "https"), ({"service_types": ["service_type:finnes-ikke"]}, "known service types"),
    ({"generated_by": None}, "which model"), ({"generated_by": {"model": "test-model", "version": "2026-12-22"}}, "which model"), ({"written_on": None}, "and when"), ({"review_status": "reviewed"}, "unreviewed")])
def test_a_solution_that_breaks_a_rule_is_refused(change, words):
    found = copy.deepcopy(BUILD_SOLUTIONS)
    found["solutions"][0].update(change)
    with pytest.raises(ValueError, match=words):
        bases.check_solutions(found, [TYPE])


# --- the drafts reach the build only through the option ---------------------------------------------------------------

def test_a_basis_put_in_lines_comes_back_the_same_and_every_line_is_marked():
    for basis in (*SHIPPED.values(), BUILD_BASIS):
        lines = bases.basis_lines(basis)
        assert bases.bases_of(lines) == {basis["service_type"]: basis} and list(bases.bases_of(lines)[basis["service_type"]]) == list(basis)
        assert not [line["id"] for line in lines if marking_faults(line)]
    assert not [line["id"] for line in LINES if line["kind"] in (bases.BASIS, bases.SOLUTION) and marking_faults(line)]


@pytest.mark.parametrize("change, words", [
    (lambda lines: lines.pop(), "a line is missing"), (lambda lines: lines.pop(0), "a line is missing"),
    (lambda lines: lines.append(lines[-1]), "there twice"), (lambda lines: lines[3].update(generated_by=None), "which model"),
    (lambda lines: lines[3].update(generated_by={"model": "test-model", "version": "2026-12-22"}), "which model"), (lambda lines: lines[3].update(written_on=None), "and when"),
    (lambda lines: lines[3].update(review_status="reviewed"), "unreviewed"), (lambda lines: lines[3].update(part="ukjent"), "does not count"),
    (lambda lines: lines[3].update(written_on="2026-12-23"), "another model or day"),
    (lambda lines: lines[3].update(generated_by={"model": "another", "version": "1"}), "another model or day")])
def test_a_line_that_is_lost_or_marked_otherwise_stops_the_build(change, words):
    lines = copy.deepcopy(bases.basis_lines(BUILD_BASIS))
    change(lines)
    with pytest.raises(ValueError, match=words):
        bases.bases_of(lines)


def test_no_code_names_or_packs_a_file_of_bases_or_systems():
    """Rule 7 as decided on PR #427 and #457: what a model wrote is read only from the files given with --model-drafts."""
    data = ROOT / "core/ontology/ogl_ontology/services/data"
    assert not (data / "build_basis").exists() and not (data / "solutions.json").exists()


def test_a_build_whose_drafts_hold_no_basis_and_no_systems_says_that_nobody_wrote_them(tmp_path: Path):
    build = rebuilt(tmp_path, None, {"solutions": [], "shared_parts": [], "catalogues": []})
    row = next(r for r in build.rows("service_build_basis") if r["service_type_id"] == TYPE)
    states = {p["part"]: p["state"] for p in row["parts"]}
    assert row["basis"] is None and row["generated_by"] is None and states["rules"] == states["solutions"] == "missing" and build.rows("service_solution") == []
    assert all(c["passed"] for c in build.checks)


# --- the build ----------------------------------------------------------------------------------------------------

def test_the_build_says_what_it_has_and_what_is_missing(tmp_path: Path):
    build = rebuilt(tmp_path, BUILD_BASIS)
    rows = {r["service_type_id"]: r for r in build.rows("service_build_basis")}
    states = {id_: {p["part"]: (p["state"], p["count"]) for p in r["parts"]} for id_, r in rows.items()}
    assert states[TYPE]["rules"] == ("have", 1) and states[TYPE]["solutions"] == ("have", 1) and states[TYPE]["definition"] == ("have", 1)
    assert states[TYPE_GONE]["rules"] == ("missing", 0) and states[TYPE_GONE]["solutions"] == ("none_found", 0) and states[TYPE_GONE]["sections"] == ("missing", 0)
    assert set(rows[TYPE]["section_ids"]) == {S1, S2} and rows[TYPE]["quotes"] == 2 and rows[TYPE]["quotes_not_found"] == []
    assert build.checks and all(c["passed"] for c in build.checks)


def test_a_quote_the_law_no_longer_has_is_listed_and_does_not_stop_the_build(tmp_path: Path):
    build = rebuilt(tmp_path, _changed(lambda b: b["rules"][0]["basis"][0].update(quote="Loven skal hindre prøving.")))
    row = next(r for r in build.rows("service_build_basis") if r["service_type_id"] == TYPE)
    assert [q["used_in"] for q in row["quotes_not_found"]] == ["rules R01"]
    assert all(c["passed"] for c in build.checks)
    db = open_readonly(load(build.write(tmp_path / "again"), tmp_path / "again-served"))
    assert "1 av 2 sitater" in read.whole(db, TYPE)["brief"]


def test_a_duty_that_a_requirement_holds_is_not_listed(tmp_path: Path):
    rows = {r["service_type_id"]: r for r in rebuilt(tmp_path, BUILD_BASIS).rows("service_build_basis")}
    assert rows[TYPE]["requirements_not_placed"] == []
    assert bases.duty_sentences("Kort. Loven skal sikre prøving. Alle er glade her i dag.") == ["Loven skal sikre prøving."]


def test_a_new_duty_in_a_quoted_section_is_listed(tmp_path: Path):
    build = make_build(tmp_path)
    for name in ("service_build_basis", "service_solution"):
        build.tables.pop(name)
    section = next(r for r in build.rows("section") if r["id"] == S1)
    section["text"] += " Kommunen må svare innen en uke."
    step.run(build, {})
    row = next(r for r in build.rows("service_build_basis") if r["service_type_id"] == TYPE)
    assert row["requirements_not_placed"] == [{"section_id": S1, "sentence": "Kommunen må svare innen en uke."}]


def test_a_build_without_service_types_has_no_build_basis(tmp_path: Path):
    build = make_build(tmp_path)
    for name in ("service_type", "service_build_basis", "service_solution"):
        build.tables.pop(name)
    step.run(build, {})
    assert "service_build_basis" not in build.tables


def test_every_system_and_catalogue_says_which_model_wrote_it_and_when(tmp_path: Path):
    build = rebuilt(tmp_path, BUILD_BASIS)
    assert all(r["generated_by"] == BUILD_BASIS["generated_by"] and r["written_on"] == BUILD_BASIS["written_on"] and r["review_status"] == "unreviewed" for r in build.rows("service_solution"))
    named = {c["check"]: c["passed"] for c in build.checks}
    assert named["build basis: every solution is unreviewed and says which model wrote it and when"]


# --- what an agent is given -----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def folder(tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("basis")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist")
    return tmp / "dist" / "data"


def test_the_exported_brief_holds_the_whole_basis_and_says_it_is_a_draft(folder: Path):
    text = (folder / "build_basis" / "proving.md").read_text("utf-8")
    assert "Utkast fra KI, ikke validert" in text and "Skrevet av test-model 1, 22.12.2026." in text and "Listen er skrevet av test-model 1, 22.12.2026 og" in text
    for words in ("## Oppdraget", "R01", "Loven skal sikre prøving.", "T01", "Pris for voksne.", "Prøvingssystemet", "Uklar alder", "syntetiske personer", "Regn alder ved årets slutt.", "Hvilket barn", "SYNTETISK-1", "Hva som er bestemt.", "Prøvingsrådet", "Fikk barnet prøving?", "Rådet skal møtes hvert år.", "«Rådet møtes årlig.»", "## Samsvarsloggen", "Til kommunen har bestemt: Ingen pris."):
        assert words in text, words
    assert json.loads((folder / "build_basis" / "proving.json").read_text("utf-8"))["brief"].strip() == text.strip()


@pytest.mark.parametrize("basis", SHIPPED.values(), ids=SHIPPED)
def test_the_brief_of_every_service_holds_each_table_and_each_word_of_the_tests(basis: dict):
    """Who builds from the Markdown file has only what stands in it, so every column of a table must be there, not just its names."""
    text = "\n".join(read._basis_text({"id": basis["service_type"], "basis": basis, "basis_version": "x", "sections": [], "quotes_not_found": [], "requirements_not_placed": []}))
    for table in basis["lookups"]:
        assert table["text"] in text
        for group in table["groups"]:
            assert any(f"`{group['value']}`" in line and read._cell(group["label"]) in line and all(k in ("value", "label") or all(read._cell(x if isinstance(x, str) else json.dumps(x)) in line for x in (v if isinstance(v, list) else [v])) for k, v in group.items())
                       for line in text.split("\n")), (table["id"], group["value"])
    for word in basis.get("test_words", []):
        assert f"- `{word['word']}`: {word['says']}" in text


def test_the_type_of_every_field_is_told_and_what_the_log_needs_stands_in_the_file(folder: Path):
    found = read.field_types([{"kind": "a", "given": {"x": True, "day": "2027-01-01"}, "expect": {"n": 1.5}}, {"kind": "a", "given": {"x": None}, "expect": {"n": [1]}}])
    assert found == [{"kind": "a", "side": "given", "field": "x", "types": ["boolean", "null"]}, {"kind": "a", "side": "given", "field": "day", "types": ["date"], "sometimes": True}, {"kind": "a", "side": "expect", "field": "n", "types": ["number", "list"]}]
    data = json.loads((folder / "build_basis" / "proving.json").read_text("utf-8"))
    assert data["fields"] == read.field_types(data["basis"]["tests"]) and {k["rule"] for k in data["log"]["kinds"]} == {r for t in data["basis"]["tests"] for r in t["rules"]}
    named = {s["id"] for s in data["basis"]["sources"]}
    assert data["sections"] and all(set(s["sources"]) <= named for s in data["sections"]) and any(s["sources"] for s in data["sections"])
    assert "log" not in json.loads((folder / "build_basis" / "gammel-proving.json").read_text("utf-8"))   # nothing to log where no rules are written


def test_the_words_an_answer_uses_stand_with_the_field_and_a_day_or_a_sentence_does_not():
    found = read.field_types([{"kind": "a", "given": {}, "expect": {"next": "wait", "by": "2027-01-01", "parts": ["rules", "facts"], "text": "Et svar"}}, {"kind": "a", "given": {}, "expect": {"next": "go_on"}}])
    assert {f["field"]: f.get("words") for f in found} == {"next": ["wait", "go_on"], "by": None, "parts": ["rules", "facts"], "text": None}


def test_an_answer_that_does_not_always_have_the_same_fields_says_which_it_has():
    even = [{"kind": "even", "given": {"x": 1}, "expect": {"y": 1}}]
    late = [{"kind": "late", "given": {"x": 1}, "expect": {"y": 1}}, {"kind": "late", "given": {"x": None}, "expect": {"waits_for": ["x"]}}]
    event = [{"kind": "event", "given": {"what": "a"}, "expect": {"opens": True}}, {"kind": "event", "given": {"what": "b", "day": "2027-01-01"}, "expect": {"by": "2027-02-01"}}]
    odd = [{"kind": "odd", "given": {"n": 1}, "expect": {"ok": False}}, {"kind": "odd", "given": {"n": 2}, "expect": {"ok": True, "days": 3}}]
    assert read.answer_shapes(even) == []
    assert read.answer_shapes(late) == [{"kind": "late", "waits_for_alone": True, "field": None, "rows": []}]
    assert read.answer_shapes(event) == [{"kind": "event", "waits_for_alone": False, "field": "what", "rows": [{"value": "a", "answers": ["opens"], "given": []}, {"value": "b", "answers": ["by"], "given": ["day"]}]}]
    assert [(s["field"], [r["answers"] for r in s["rows"]]) for s in read.answer_shapes(odd)] == [(None, [["ok"], ["ok", "days"]])]
    assert read._shape_lines(even) == ["Hvert svar har alltid alle feltene over, og ingen andre."]
    text = "\n".join(read._shape_lines(even + late + event + odd))
    assert "Det gjelder `late`." in text and "`what` bestemmer feltene" in text and "`b`. Gitt i tillegg: `day`. Svar: `by`." in text and "`ok`; eller `ok`, `days`" in text


def test_a_table_with_more_than_names_becomes_a_table_and_an_empty_text_no_line():
    rows = read._lookup_rows([{"value": "a", "label": "A | B", "weeks": 3, "who": ["x", "y"]}, {"value": "b", "label": "B", "weeks": None}])
    assert rows == ["| `value` | Navn | `weeks` | `who` |", "|---|---|---|---|", '| `a` | A \\| B | 3 | ["x", "y"] |', "| `b` | B | null |  |"]
    assert read._lookup_rows([{"value": "a", "label": "A", "codes": ["0301"]}, {"value": "b", "label": "B"}]) == ["- `a`: A (1). Kommunenummer: 0301", "- `b`: B"]


def test_a_service_without_rules_asks_for_the_rules_and_not_for_code(folder: Path):
    text = (folder / "build_basis" / "gammel-proving.md").read_text("utf-8")
    assert "kan ikke bygges ennå" in text and "ikke koden" in text and "Bygg regnemotoren" not in text


def test_the_overview_names_every_service_and_every_system(folder: Path):
    data = json.loads((folder / "build_basis.json").read_text("utf-8"))
    assert {s["id"]: s["has_basis"] for s in data["services"]} == {TYPE: True, TYPE_GONE: False, "service_type:legat": False}
    assert [len(data[k]) for k in ("solutions", "shared_parts", "catalogues")] == [1, 1, 1]
    assert all(s["generated_by"]["model"] == "test-model" for k in ("solutions", "shared_parts", "catalogues") for s in data[k])
    assert [s["generated_by"] and s["generated_by"]["model"] for s in data["services"]] == ["test-model" if s["has_basis"] else None for s in data["services"]]


def test_a_list_of_systems_is_marked_as_the_work_of_ai_also_where_no_rules_are_written(folder: Path):
    text = (folder / "build_basis" / "gammel-proving.md").read_text("utf-8")
    assert "Utkast fra KI, ikke validert. Listen er skrevet av test-model" in text


def test_the_page_names_the_model_and_the_day_at_every_list_of_systems():
    page = (Path(__file__).parents[1] / "site" / "portal" / "src" / "buildbasis.js").read_text("utf-8")
    assert page.count("listedByAi(") == 3 and "Listen er laget av KI (\" + writtenBy(rows)" in page and page.count("writtenBy([") == 1
