"""What SIM Norge starts from, and its model held against figures it was not given. No network.

``fixtures/simulator_start.json`` has SSB's own figures and the adopted budgets, so that the model is tested on Norway and not on made-up numbers. The build's step is run on
the same figures, and the model in node on the file the step gives.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish import simulator, statebudget
from ogl_publish.api import Api
from ogl_publish.build import OPEN_DOCUMENTS, Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import ministries, modeltext
from ogl_publish.steps import simulator as step
from ogl_publish.store import load

from test_portal_reader import run_reader
from test_bill_remarks import failed
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
START = json.loads((ROOT / "tests" / "fixtures" / "simulator_start.json").read_text("utf-8"))
HELD = json.loads(step.FILE.read_text("utf-8"))
DRAFTS = [json.loads(line) for line in (ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl").read_text("utf-8").splitlines() if '"kind": "simulator_' in line]
SOURCE = ROOT / "site" / "portal" / "src" / "sim_model.js"


def ssb_records() -> list[dict]:
    where = {"provenance": {"source_url": "https://data.ssb.no/api/pxwebapi/v2/tables"}}
    records = [{"type": "simulation_figure", "line": line, "table": f["table"], "years": f["years"], **where} for line, f in START["figures"].items()]
    for alternative, ages in START["ages"].items():
        years = simulator.EARLIER + (2025,) if alternative == "registered" else range(simulator.BASE, simulator.LAST + 1)
        records += [{"type": "simulation_age", "alternative": None if alternative == "registered" else alternative, "age": int(age), "years": {str(y): n for y, n in zip(years, row, strict=True)}, **where} for age, row in ages.items()]
    return records + json.loads((ROOT / "tests" / "fixtures" / "simulator_map_figures.json").read_text("utf-8"))


def budget_posts() -> list[dict]:
    """The fixture's sums as rows of ``state_budget_post``, one chapter for each group."""
    rows = []
    for year, column in ((2026, "before"), (2027, "now")):
        for n, line in enumerate([*START["spending"], *START["income"]]):
            income = "income_group" in line
            rows.append({"year": year, "chapter": f"{4000 + n}" if income else line["chapter"], "post": 1 if income else line["post"], "side": statebudget.INCOME if income else statebudget.SPENDING, "chapter_title": "Kapittel", "post_title": "Post",
                         "post_group": None if income else "operations", "ministry": None, "income_group": line.get("income_group"), "part": line["part"], "amount": line[column], "source": "stortinget", "source_url": "https://www.stortinget.no/vedtak"})
    return rows


def built(folder: Path, records: list[dict] | None = None, drafts: list[dict] | None = None, posts: list[dict] | None = None):
    build = make_build(folder)

    def put(name: str, rows: list[dict]) -> None:
        path = folder / ("drafts.jsonl" if name == modeltext.INPUT else f"{name}.jsonl")
        kept = path.read_text("utf-8") if name == modeltext.INPUT and path.exists() else ""
        path.write_text(kept + "".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        if not any(i.name == name for i in build.inputs):
            build.inputs.append(Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve"))
        build.input_sha256[name] = sha256_of(path)

    put(modeltext.INPUT, DRAFTS if drafts is None else drafts)
    put(ministries.SSB, ssb_records() if records is None else records)
    put(ministries.BUDGET, [])
    put(ministries.DECISIONS, [])
    build.inputs.append(Input(name=step.INPUT, path=str(step.FILE), source=step.SOURCE, licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS, attribution=step.ATTRIBUTION))
    build.input_sha256[step.INPUT] = sha256_of(step.FILE)
    build.add(ministries.STATE_BUDGET_POST, budget_posts() if posts is None else posts)
    step.run(build, {})
    modeltext.guard(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("simulator")
    build = built(folder)
    assert failed(build) == [] and build.notes["simulator"]["made"], (failed(build), build.notes["simulator"])
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


@pytest.fixture(scope="module")
def data(served) -> dict:
    return json.loads((served[0] / "data" / "simulator.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def values(data) -> dict:
    return {f["key"]: f["value"] for f in data["figures"] if f["value"] is not None}


@pytest.fixture(scope="module")
def assumed(data) -> dict:
    return {v["key"]: v["value"] for a in data["assumptions"] for v in a["values"]}


@pytest.fixture(scope="module")
def groups(data) -> dict:
    return {g["id"]: (g["before"], g["now"]) for g in data["budget"]["groups"]}


@pytest.fixture(scope="module")
def told(served, data, tmp_path_factory) -> dict:
    if NODE is None and not os.environ.get("CI"):
        pytest.skip("node is needed to run the model")
    path = tmp_path_factory.mktemp("model") / "simulator.json"
    path.write_text(json.dumps({**data, "main_2040": [START["ages"]["MMM"][str(a)][2040 - simulator.BASE] for a in range(106)]}), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "sim_model_run.js"), str(path), str(SOURCE)], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


# --- the figures --------------------------------------------------------------------------------------------------------

def test_both_budgets_balance_to_the_krone_in_the_simulators_own_parts(data, groups):
    assert data["budget"]["left_over_kroner"] == [0, 0]
    assert [round(sum(groups[k][n] for k in simulator.BUDGET_GROUPS if k != "oil"), 1) for n in (0, 1)] == [2174.1, 2296.4]
    assert [round(groups["fund"][n], 1) for n in (0, 1)] == [456.8, 569.0] and all(g["title"] for g in data["budget"]["groups"])


@pytest.mark.parametrize("chapter, post, group", [("0571", 60, "kom"), ("0225", 60, "kom"), ("2670", 70, "pens"), ("2655", 70, "sick"), ("0845", 70, "sick"), ("0732", 72, "hosp"), ("2711", 70, "hosp"), ("1720", 1, "def"), ("0260", 50, "edu"), ("1320", 30, "road"), ("0440", 1, "rest")])
def test_where_an_expense_is_sorted(chapter, post, group):
    assert simulator.budget_group({"chapter": chapter, "post": post}) == group


def test_each_part_of_the_expenses_lists_the_chapters_the_rule_sends_to_it(data):
    """Issue #1030: «Alderspensjon» held two more chapters than old-age pensions, and the page said only that the sorting was ours."""
    parts = {g["id"]: g for g in data["budget"]["groups"]}
    spending = [k for k in simulator.BUDGET_GROUPS if k != "oil"]
    assert {k for k, g in parts.items() if g["chapters"]} == set(spending)
    for k in spending:
        held = parts[k]["chapters"]
        assert sum(c["now"] for c in held) == pytest.approx(parts[k]["now"], abs=1e-6) and all(c["title"] and c["now"] for c in held), k
        assert [c["now"] for c in held] == sorted((c["now"] for c in held), reverse=True), k
        assert k == "kom" or {simulator.budget_group({"chapter": c["chapter"], "post": 1}) for c in held} == {k}
    assert all(parts[k]["chapters"] is None for k in parts if k not in spending)


def test_every_figure_has_a_source_and_says_what_kind_it_is(data, assumed):
    assert all(f["publisher"] and f["links"] and all(link["url"].startswith("https://") and link["words"] for link in f["links"]) for f in data["figures"])
    assert {f["kind"] for f in data["figures"]} == {"read", "reckoned", "known"} and all(bool(f["how"]) == (f["kind"] == "reckoned") for f in data["figures"])
    assert not {f["key"] for f in data["figures"]} & set(assumed), "a figure is read or assumed, never both"
    held = {f["key"]: f for f in data["figures"]}
    assert held["value_2025"]["value"] == 4439.839 and held["growth_per_hour"]["value"] == 1.0 and held["aid"]["value"] == pytest.approx(50.24 / 1.0609, abs=.01)


def test_every_assumption_is_marked_as_an_ais_with_what_each_number_is(data):
    assert len(data["assumptions"]) == sum(d["kind"] == "simulator_assumption" for d in DRAFTS)
    for a in data["assumptions"]:
        assert a["review_status"] == "unreviewed" and a["generated_by"]["model"] and a["mark"].startswith("Antakelse foreslått av KI") and a["mark"].endswith("Ikke validert.") and a["text"]
        assert all(v["what"] for v in a["values"])


def test_a_text_changed_after_it_was_written_says_so_in_its_mark(data):
    """Issue #1491: another model changed words in rows it had not written, and the mark named only the first one's day."""
    from ogl_publish.modeltext import day_nb
    for part, table in (("assumptions", "simulator_assumption"), ("plans", "simulator_plan"), ("events", "simulator_event"), ("floor", "simulator_floor")):
        edited, rows = {d["id"]: d["edited_on"] for d in DRAFTS if d["kind"] == table and d.get("edited_on")}, data[part]      # an event and its assumption share an id
        for r in rows:
            assert r["edited_on"] == edited.get(r["id"]) and ("endret av KI" in r["mark"]) == (r["id"] in edited)
            assert r["id"] not in edited or r["mark"].endswith(f", endret av KI {day_nb(edited[r['id']])}. Ikke validert."), r["mark"]
    assert any(r["edited_on"] for part in ("assumptions", "floor") for r in data[part])


def test_the_sums_that_are_split_come_back_whole(values):
    v, y = values, {k: f["years"].get("2025") for k, f in START["figures"].items()}
    assert sum(v[k] for k in ("spent_pensions", "spent_sickness", "spent_young", "spent_care", "spent_rest")) == pytest.approx(y["spent"] / 1e3)
    assert sum(v[k] for k in ("bought_food", "bought_goods", "bought_input", "bought_other")) == pytest.approx(y["bought"] / 1e6)
    assert sum(v[k] for k in ("sold_oil", "sold_power", "sold_farmed", "sold_wild", "sold_land")) == pytest.approx(y["sold"] / 1e6)
    assert sum(v[k] for k in ("gases_oil", "gases_farms", "gases_rest")) == pytest.approx(y["gases"] / 1e3)


def test_cod_and_herring_pass_on_the_years_the_model_was_not_fitted_to(data):
    assert data["fish"]["cod"]["error"] == {"spawners": .34, "landed": .122} and data["fish"]["her"]["error"] == {"spawners": .173, "landed": .149}


def test_the_route_the_file_and_the_page_have_the_same(served, data):
    body = get(served[1], "/v1/simulator")
    assert body["data"] == data and {"ssb_state_services", "simulator_figures"} <= {p["input"] for p in body["provenance"]}
    assert all(nb != c for c, nb in zip(body["caveats"], body["caveats_nb"])) and len(body["caveats_nb_short"]) == len(body["caveats"])
    answers, outside = run_reader(served[0], [("/simulator", {})])
    assert outside == [] and answers[0]["body"]["data"] == data and any("ikke en prognose" in c for c in answers[0]["body"]["caveats_nb"])


# --- when something is missing or wrong ---------------------------------------------------------------------------------

def test_a_figure_that_is_gone_leaves_the_simulator_out_and_the_rest_stands(tmp_path):
    build = built(tmp_path, records=[r for r in ssb_records() if r.get("line") != "water_power"])
    assert failed(build) == [] and simulator.FIGURE not in build.tables and build.notes["simulator"] == {"made": False, "missing": "SSB's figure for water_power in 2016"}
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist", ROOT / "site" / "portal")
    assert not (tmp_path / "dist" / "data" / "simulator.json").exists()


def test_a_file_from_before_the_figures_were_fetched_leaves_it_out(tmp_path):
    build = built(tmp_path, records=[])
    assert failed(build) == [] and build.notes["simulator"]["made"] is False


def test_a_budget_that_does_not_balance_leaves_it_out(tmp_path):
    posts = budget_posts()
    posts[0]["amount"] += 1
    build = built(tmp_path, posts=posts)
    assert failed(build) == [] and build.notes["simulator"] == {"made": False, "missing": "a state budget that balances to the krone", "left_over_kroner": [-1, 0]}


def test_an_assumption_that_is_not_marked_or_gives_no_reason_stops_the_build(tmp_path):
    for n, (field, value) in enumerate((("review_status", "reviewed"), ("text", ""), ("values", [{"key": "care_67", "value": 2, "what": ""}]))):
        drafts = copy.deepcopy(DRAFTS)
        drafts[0][field] = value
        folder = tmp_path / str(n)
        folder.mkdir()
        assert any(name.startswith("simulator: every") for name in failed(built(folder, drafts=drafts))), field


def test_the_file_read_by_hand_is_checked():
    assert simulator.faults(HELD) == []
    broken = copy.deepcopy(HELD)
    broken["figures"][0]["url"], broken["figures"][1]["value"] = "", None
    broken["figures"].append(broken["figures"][2])
    del broken["fish"]["cod"]["years"][3]
    assert len(simulator.faults(broken)) == 4


# --- the model ----------------------------------------------------------------------------------------------------------

def test_the_people_follow_ssbs_projection_and_the_one_without_moves(told, data):
    assert told["first"]["pop"] == sum(data["ages"]["start"]) and told["last"]["pop"] == pytest.approx(data["projection"]["residents"], rel=.001)
    assert told["no_moves"] == pytest.approx(data["projection"]["without_moves"], rel=.015), "this alternative's births were not given to the model"


def test_workers_and_care_in_earlier_years_come_out_of_the_ages_alone(told, data):
    known = {f["key"]: f["series"] for f in data["figures"] if f["kind"] == "known"}
    for year in ("2010", "2016", "2019"):
        assert told["work"][year] / told["work"]["2025"] == pytest.approx(known["workers"][year] / known["workers"]["2025"], rel=.05), year
        assert told["need"][year] / told["need"]["2025"] == pytest.approx(known["care_workers"][year] / known["care_workers"]["2025"], rel=.07), year
    assert told["need_2040"] / told["need"]["2019"] == pytest.approx(1 + known["care_2040"]["2040"] / 100, abs=.02)


def test_the_2027_budget_power_in_2035_and_the_directorates_scenarios_are_met(told, values, groups):
    assert told["y2027"]["deficit"] * values["prices_2027"] == pytest.approx(groups["fund"][1], abs=.5)
    assert told["y2035"]["bal"] == pytest.approx(20, abs=1.5) and told["y2035"]["oil"] == pytest.approx(158.8, abs=.1)
    assert [told["oil"][o] for o in ("0", "1", "2")] == pytest.approx([.03, 1 / 3, .5], abs=.005)


def test_the_gap_in_2060_is_of_the_size_the_government_has_published(told):
    assert 3 < told["last"]["gap"] < 8   # Perspektivmeldingen 2024: 6.2 per cent; the model is not fitted to it


def test_the_budget_of_any_year_balances_and_the_first_two_are_the_adopted_ones(told, groups):
    for year in told["budgets"]:
        assert year["in"] == pytest.approx(year["out"], abs=1e-6) and all(v is not None and v >= 0 for v in year["b"].values())
    for n in (0, 1):
        assert all(told["budgets"][n]["b"][k] == pytest.approx(groups[k][n], abs=.5) for k in groups)


def test_the_budget_says_what_is_missing_and_never_takes_more_from_the_fund_than_there_is(told):
    """Issue #1092: the line for the fund held the whole deficit, so the table went up where the headline said that money was missing."""
    split = told["split"]
    assert split["off"] < 1e-6 and split["sums"] < 1e-6 and split["least"] >= 0 and split["noise"] == 0, "what is beyond the rule and what nobody pays are together the gap, and 0 when there is none"
    assert split["above"] < 1e-6, "what comes from the fund is never more than the fund and that year's oil money"
    assert split["short"] and split["unpaid"] and split["spare"], "the paths have years beyond the rule, years with an empty fund and years with money to spare"
    assert split["course"] and split["course"] == list(range(split["course"][0], 2061)), "today's course is short every year from the first one on"


def test_every_figure_and_assumption_is_used_and_none_is_made_up_in_the_model(told, data, values, assumed):
    left = {"value_2025", "gases_1990"} | {f["key"] for f in data["figures"] if f["value"] is None}
    unused = (set(values) | set(assumed)) - set(told["asked"])
    assert unused <= left and set(told["asked"]) <= set(values) | set(assumed)
    assert told["missing"] == "SIM Norge mangler tallet «fund»"


def test_every_assumption_is_marked_where_it_stands_and_says_what_it_rests_on(data):
    """The ruling on PR 860, 26 December 2026."""
    for a in data["assumptions"]:
        assert a["mark"].startswith("Antakelse foreslått av KI (") and a["mark"].endswith("Ikke validert.") and a["review_status"] == "unreviewed"
        assert all(v["rests_on"] in simulator.RESTS_ON for v in a["values"])
    line = next(d for d in DRAFTS if d["id"] == "simulator-skatt")
    wrong = lambda **more: simulator.assumption_faults([{**line, **more}])  # noqa: E731
    first = line["values"][0]
    assert wrong(values=[{k: v for k, v in first.items() if k != "rests_on"}]) == ["work_tax: does not say what it rests on"]
    bare = {k: v for k, v in first.items() if k not in ("links", "how", "low", "high")}
    assert wrong(values=[{**bare, "rests_on": "reckoned"}]) == ["work_tax: rests on a source the assumption does not link to", "work_tax: does not say how it is reckoned"]
    assert wrong(values=[{**first, "low": 3}]) == ["work_tax: outside its own range"] and wrong(values=[{**first, "links": [{"words": "SSB", "url": "https://www.ssb.no/"}]}]) == ["simulator-skatt: a link to a site's front page and not to the page itself"]
    assert wrong(values=[{**bare, "rests_on": "source"}]) == ["work_tax: rests on a source the assumption does not link to"]
    assert wrong(links=[{"words": "Riksrevisjonen", "url": "https://www.riksrevisjonen.no/"}]) == ["simulator-skatt: a link to a site's front page and not to the page itself"]


def test_a_number_without_a_source_says_what_was_found_instead(data):
    values = [v for a in data["assumptions"] for v in a["values"]]
    assert all(v.get("how") for v in values if v["rests_on"] in ("reckoned", "judgement"))
    assert all(v["rests_on"] == "choice" for a in data["assumptions"] if a["id"] in ("simulator-malene", "simulator-grensene") for v in a["values"]), "a weight or a limit is a rule of the game"


def test_cutting_faster_costs_every_year_after_and_a_new_field_takes_years(told):
    """What SSB, Miljødirektoratet and Menon say about each, where the first version of the model said otherwise."""
    assert 10 < told["way"]["cut_cost_2035"] < 60, "billion kroner a year; SSB has 45 for 15 million tonnes in 2035"
    assert told["way"]["oil_2036"] == pytest.approx(told["way"]["oil_2036_today"]) and told["way"]["oil_2045"] > told["way"]["oil_2045_today"] * 1.1
    assert told["way"]["robots_2060"] <= .5


def test_new_industry_adds_to_what_the_country_makes(told):
    none, much = told["way"]["industry"]
    assert much > none + 5


def test_power_beyond_what_fits_on_land_is_wind_at_sea_that_the_state_pays_for(told, assumed):
    assert assumed["power_land"] == 3   # the run builds 3 and 4 TWh a year from 2027, so 8 TWh stand at sea in 2035
    land, sea = told["way"]["sea"]
    assert sea - land == pytest.approx(8 * assumed["sea_power"], rel=.01)


def test_tools_free_work_only_in_the_part_they_are_put_to_use_in(told, assumed):
    """SSB, Rapporter 2026/18, table 2.1: work years in hospitals and in the kommuner's care, of all in health and care."""
    assert assumed["hospital_part"] == pytest.approx(137683 / 540200, abs=.005) and assumed["care_part"] == pytest.approx(162053 / 540200, abs=.005)
    freed = told["way"]["freed"]
    assert 0 < freed["health"] < assumed["hospital_part"] * .1 and freed["health"] / freed["tech"] == pytest.approx(assumed["hospital_part"] / assumed["care_part"], rel=.05)


def test_the_agreed_rules_for_fishing_come_from_their_sources_and_are_followed(told, data):
    cod, herring = told["fished"]["cod"], told["fished"]["her"]      # at .3, .5, .9, 1, 1.5, 2.5 and 4 times the safe level
    assert cod == pytest.approx([.12, .2, .36, .4, .4, .5, .6])
    slope = lambda x: .05 + .09 * (x * 3177000 - 2286000) / (3177000 - 2286000)  # noqa: E731
    assert herring == pytest.approx([.05, .05, slope(.9), .14, .14, .14, .14]), "0.05 also below the critical level, as point 7 of the strategy says"
    assert all(f["rule"]["url"].startswith("https://") and f["rule"]["text"] and f["rule"]["read_on"] for f in data["fish"].values())
    broken = copy.deepcopy(HELD)
    del broken["fish"]["her"]["rule"]["lowest"]
    assert simulator.faults(broken) == ["her: the agreed rule for fishing lacks a number, its words or its source"]


def test_the_shape_of_the_fish_is_the_best_the_fitting_script_finds():
    spec = importlib.util.spec_from_file_location("fit_fish", ROOT / "scripts" / "fit_fish.py")
    fit_fish = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fit_fish)
    for stock in HELD["fish"].values():
        for name, last in (("fitted_to_2008", 2008), ("fitted", 2026)):
            held = fit_fish.miss(stock, stock[name], last)
            for i in range(5):
                for times in (.97, 1.03):
                    assert held <= fit_fish.miss(stock, [x * (times if j == i else 1) for j, x in enumerate(stock[name])], last) + 1e-5


def test_no_choice_or_bad_luck_breaks_it_and_a_seed_gives_the_same_future(told):
    assert told["finite"] and not told["below_zero"] and told["same_seed"] and not told["other_seed"] and told["start"] == []
    assert all(0 <= v <= 100 for v in told["goals"].values()) and list(told["goals"]) == ["needs", "resources", "environment", "trade", "value"]


def test_choices_pull_the_way_they_say(told):
    way = told["way"]
    assert way["tax"] < 0 < way["climate"] and way["fishing"] < 0 < way["robots"] and way["ai_fails"] > 0, "AI tools that deliver nothing leave the state poorer than none"


# --- the plans, and the line a path is written as --------------------------------------------------------------------------

def test_office_work_is_what_the_occupations_add_up_to_without_leaders(data):
    row = {v["key"]: v for a in data["assumptions"] for v in a["values"] if v["key"].startswith("office_")}
    # SSB table 11418 for 2025: advisers and case workers, and clerks, finance, personnel and IT. With leaders it is what "high" says.
    assert row["office_jobs"]["value"] == round((93760 + 45518) / 1000) and row["office_jobs"]["high"] == round((93760 + 45518 + 49358) / 1000)
    assert row["office_work"]["value"] == round(93.8 + 42.2) and row["office_work"]["high"] == round(93.8 + 42.2 + 65.0)
    assert all("11418" in row[k]["links"][0]["url"] and "ikke med" in row[k]["how"] for k in ("office_jobs", "office_work"))


def test_every_plan_is_one_the_rules_of_the_game_allow_and_says_whose_it_is(told, data):
    assert {p["about"] for p in data["plans"]} == {"player", "way"} and len({p["question"] for p in data["plans"] if p["question"]}) == 3
    assert all(p["generated_by"]["model"] and p["review_status"] == "unreviewed" and "KI" in p["mark"] for p in data["plans"])
    assert [p["id"] for p in told["plans"] if not p["same"]] == []   # what is outside the rules is brought inside them, and the line would then read otherwise
    searched = {p["id"] for p in data["plans"] if p["title"].startswith("Søkeprogrammet")}
    assert searched and all(p["end"]["gap"] < 0.05 for p in told["plans"] if p["id"] in searched) and not any("migration=" in p["code"] for p in data["plans"] if p["id"] in searched)   # as its text says


def test_every_question_has_more_than_one_answer_with_what_speaks_for_and_against(data):
    ways = [p for p in data["plans"] if p["about"] == "way"]
    assert all(sum(p["question"] == q for p in ways) >= 2 for q in {p["question"] for p in ways}) and all(p["text"].startswith("For: ") and " Mot: " in p["text"] for p in ways)


def test_a_line_that_is_no_path_gives_none_and_one_that_goes_too_far_is_brought_inside(told):
    assert told["codes"] == {"none": "n1:", "back": "n1:", "bad": [None] * 7, "far": "n1:pension=1.5_3_4_4_4_4_4_4"}


@pytest.mark.parametrize("wrong", [{"code": "n1:gull=1"}, {"code": "oil=1"}, {"question": None}, {"about": "noe"}, {"review_status": "reviewed"}])
def test_a_plan_the_model_cannot_read_or_that_is_not_marked_stops_the_build(tmp_path, wrong):
    lines = copy.deepcopy(DRAFTS)
    next(d for d in lines if d.get("about") == "way").update(wrong)
    assert failed(built(tmp_path, drafts=lines))


def test_nothing_changes_before_an_event_comes_and_a_price_surge_ends(told, data):
    assert sorted(told["event_names"]) == sorted(simulator.EVENTS) == sorted(e["event"] for e in data["events"])
    assert all(e["before"] for e in told["met"].values())
    prices = told["met"]["prices"]
    assert prices["with"]["interest"] > 100 and prices["end"]["interest"] == 0 and prices["with"]["room"] < prices["without"]["room"] and prices["with"]["gdpc"] < prices["without"]["gdpc"]
    assert told["nominal"] == [1, pytest.approx(1.02 ** 33)]


def test_each_event_pulls_the_way_its_words_say(told):
    met = told["met"]
    assert met["robots"]["with"]["share"] < met["robots"]["without"]["share"] and met["robots"]["with"]["gdpc"] > met["robots"]["without"]["gdpc"]
    assert met["office"]["with"]["freed"] > met["office"]["without"]["freed"]
    assert met["energy"]["with"]["bal"] > met["energy"]["without"]["bal"] and met["energy"]["with"]["oilP"] < met["energy"]["without"]["oilP"] and met["energy"]["with"]["fund"] < met["energy"]["without"]["fund"]
    assert met["medicine"]["with"]["share"] < met["medicine"]["without"]["share"] and met["medicine"]["with"]["pop"] > met["medicine"]["without"]["pop"]
    assert met["medicine"]["patented"]["costs"] > met["medicine"]["with"]["costs"], "medicines with a patent cost more"
    assert met["school"]["with"]["gdpc"] > met["school"]["without"]["gdpc"]


def test_a_country_that_is_ready_takes_more_of_the_gain(told):
    met = told["met"]
    assert met["robots"]["ready"]["share"] < met["robots"]["with"]["share"] and met["office"]["ready"]["freed"] > met["office"]["with"]["freed"] and met["school"]["ready"]["gdpc"] > met["school"]["with"]["gdpc"]


def test_events_stand_in_an_address_and_are_kept_within_the_rules(told):
    assert told["event_code"] and told["event_bad"] == [None] * 3
    assert told["event_far"] == {"robots": {"year": 2028, "strength": 1.5, "spread": 20}}


def test_every_event_says_what_is_known_and_which_law_is_touched_and_whose_words_it_is(data):
    held = {a["id"] for a in data["assumptions"]}
    for e in data["events"]:
        assert e["review_status"] == "unreviewed" and "Claude Opus 5.6" in e["mark"] and e["assumption"] in held
        assert all(k["links"] for k in e["known"]) and e["laws"] and e["decide"]
        assert all(law["url"].startswith("https://lovdata.no/lov/") and "/§" in law["url"] and " " not in law["url"] for law in e["laws"])


def test_a_law_is_shown_only_while_its_words_stand_there():
    """The build has the section: the event leads to it. The words are gone: the law is left out and named. The act is not in the build: the address alone."""
    class Held:
        tables = {"document": None, "section": None}

        def rows(self, name):
            return {"document": [{"id": "law:1"}, {"id": "law:2"}], "section": [{"id": "law:1/4a", "document_id": "law:1", "number": "4 a", "text": "Maskinen kan avgjøre saken."}, {"id": "law:2/1", "document_id": "law:2", "number": "1", "text": "Noe annet."}]}[name]

    laws = [{"document_id": f"law:{n}", "place": place, "quote": "kan avgjøre saken", "title": f"Lov {n}", "why": "Prøve"} for n, place in ((1, "§ 4 a"), (2, "§ 1"), (3, "§ 1"))]
    kept, changed = step._laws(Held(), [{"id": "e", "laws": laws}])
    assert [(law["title"], law["section_id"]) for law in kept["e"]] == [("Lov 1", "law:1/4a"), ("Lov 3", None)] and changed == ["Lov 2"]
    assert kept["e"][0]["url"] == "https://lovdata.no/lov/1/§4a"


@pytest.mark.parametrize("wrong", [{"event": "ufo"}, {"known": [{"text": "Uten kilde", "links": []}]}, {"laws": [{"document_id": "law:1", "place": "§ 1"}]}, {"assumption": "finnes-ikke"}, {"year": 2020}, {"also": ["gull"]}, {"review_status": "reviewed"}])
def test_an_event_that_lacks_a_source_a_law_or_its_mark_stops_the_build(tmp_path, wrong):
    lines = copy.deepcopy(DRAFTS)
    next(line for line in lines if line["kind"] == simulator.EVENT).update(wrong)
    assert failed(built(tmp_path, drafts=lines))


def test_a_press_release_read_at_ntb_is_said_to_be_a_copy_there():
    """AGENTS.md rule 2: a copy published somewhere else names the copy."""
    links = re.findall(r'"words": "([^"]*)", "url": "https://kommunikasjon\.ntb\.no', json.dumps(DRAFTS, ensure_ascii=False))
    assert links and all("NTB" in words for words in links)
