"""What SIM Norge starts from, and its model held against figures it was not given. No network.

``fixtures/simulator_start.json`` has SSB's own figures and the adopted budgets, so that the model is tested on Norway and not on made-up numbers. The build's step is run on
the same figures, and the model in node on the file the step gives.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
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
DRAFTS = [json.loads(line) for line in (ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl").read_text("utf-8").splitlines() if '"kind": "simulator_assumption"' in line]
SOURCE = ROOT / "site" / "portal" / "src" / "sim_model.js"


def ssb_records() -> list[dict]:
    where = {"provenance": {"source_url": "https://data.ssb.no/api/pxwebapi/v2/tables"}}
    records = [{"type": "simulation_figure", "line": line, "table": f["table"], "years": f["years"], **where} for line, f in START["figures"].items()]
    for alternative, ages in START["ages"].items():
        years = simulator.EARLIER + (2025,) if alternative == "registered" else range(simulator.BASE, simulator.LAST + 1)
        records += [{"type": "simulation_age", "alternative": None if alternative == "registered" else alternative, "age": int(age), "years": {str(y): n for y, n in zip(years, row, strict=True)}, **where} for age, row in ages.items()]
    return records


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


def test_every_figure_has_a_source_and_says_what_kind_it_is(data, assumed):
    assert all(f["publisher"] and f["links"] and all(link["url"].startswith("https://") and link["words"] for link in f["links"]) for f in data["figures"])
    assert {f["kind"] for f in data["figures"]} == {"read", "reckoned", "known"} and all(bool(f["how"]) == (f["kind"] == "reckoned") for f in data["figures"])
    assert not {f["key"] for f in data["figures"]} & set(assumed), "a figure is read or assumed, never both"
    held = {f["key"]: f for f in data["figures"]}
    assert held["value_2025"]["value"] == 4439.839 and held["growth_per_hour"]["value"] == 1.0 and held["aid"]["value"] == pytest.approx(50.24 / 1.0609, abs=.01)


def test_every_assumption_is_marked_as_an_ais_with_what_each_number_is(data):
    assert len(data["assumptions"]) == len(DRAFTS)
    for a in data["assumptions"]:
        assert a["review_status"] == "unreviewed" and a["generated_by"]["model"] and a["mark"].startswith("Antakelse foreslått av KI") and a["mark"].endswith("Ikke validert.") and a["text"]
        assert all(v["what"] for v in a["values"])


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
    assert wrong(values=[{**first, "rests_on": "source"}]) == ["work_tax: rests on a source the assumption does not link to"]
    assert wrong(links=[{"words": "Riksrevisjonen", "url": "https://www.riksrevisjonen.no/"}]) == ["simulator-skatt: a link to a site's front page and not to the page itself"]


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
