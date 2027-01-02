"""The measured figures and the trade the game on the map starts from (issue #1181, part 3). No network: ``fixtures/simulator_map_figures.json`` has SSB's own answers of 29 December 2026."""

from __future__ import annotations

import copy
import json

import pytest

from ogl_publish import mapfigures, simulator
from ogl_publish.export import export
from ogl_publish.store import load

from test_bill_remarks import failed
from test_simulator import DRAFTS, HELD, built, ssb_records

ON_MAP = [line for line in DRAFTS if line["kind"] == simulator.MAP]


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    folder = tmp_path_factory.mktemp("figures")
    build = built(folder)
    assert failed(build) == []
    export(load(build.write(folder / "builds"), folder / "served"), folder / "dist")
    file = json.loads((folder / "dist" / "data" / "simulator_map.json").read_text("utf-8"))
    return build, file, {f["key"]: f for f in file["figures"]}


def test_every_figure_says_whose_it_is_how_it_came_about_and_where_it_belongs(made):
    build, file, figures = made
    assert build.notes["simulator"]["map_figures"] == len(figures) and build.notes["simulator"]["map_figures_missing"] == ["kommuner_fewer_working"], "the small build has no kommuner"
    assert all(f["publisher"] and f["links"] and (f["value"] is not None or f["series"]) for f in figures.values())
    assert all((f["how"] is not None) == (f["kind"] == "reckoned") for f in figures.values())
    parts = {r["key"] for k in ("challenges", "measures", "choices") for r in file[k]}
    assert {k for f in figures.values() for k in f["belongs_to"]} <= parts
    assert not {k for f in figures.values() for k in f} & {"generated_by", "review_status", "mark"}, "a measured figure has no mark of an AI"


def test_what_is_reckoned_is_what_the_tables_give(made):
    _, _, figures = made
    value = lambda key: figures[key]["value"]  # noqa: E731
    assert (value("homes_finished"), figures["homes_finished"]["series"]["2018"]) == (19498, 32844)
    assert value("care_place_year") == pytest.approx(5545 * 365 / 1e6, abs=.01) and value("office_public") == 91160 + 47829
    assert value("school_cost") == pytest.approx(102.86, abs=.01) and value("social_help") == pytest.approx(12.37, abs=.01)
    per_old = figures["working_per_old"]["series"]
    assert (per_old["2026"], per_old["2050"]) == (12.03, 6.03) and list(per_old) == [str(y) for y in range(2026, 2061)]
    assert (value("oil_share_sold"), value("trade_without_oil")) == (60.8, -419.9)
    assert (value("gases_goal_2030_tonnes"), value("gases_goal_2035_tonnes")) == (23.0, 15.4) and figures["gases_by_year"]["series"]["1990"] == pytest.approx(51.2, abs=.05)
    assert figures["oil_path"]["series"]["2025"] == 239.2 and figures["oil_path"]["series"]["2035"] == 158.8


def test_the_kommuner_with_fewer_of_working_age_are_counted_among_those_with_both_figures():
    row = lambda code, series, year, n: {"region_code": code, "group_id": mapfigures.KOMMUNE_WORKING, "series": series, "year": year, "residents": n}  # noqa: E731
    kommuner = [row("1", "registered", "2026", 10), row("1", "MMMM", "2030", 11), row("1", "MMMM", "2040", 9), row("2", "registered", "2026", 10), row("2", "MMMM", "2040", 12), row("3", "registered", "2026", 5), row("2", "LLML", "2040", 1)]
    simple = [{"key": k, "value": 1, "year": 2025, "unit": "", "links": [], "publisher": "p", "note": None, "read_on": None, "series": {}} for k in ("oil_2025", "oil_forecast")]
    rows, _ = mapfigures.figure_rows([], {}, [{"year": 2026, "age": 30, "residents": 4}, {"year": 2026, "age": 90, "residents": 2}], simple, [], kommuner)
    found = next(r for r in rows if r["key"] == "kommuner_fewer_working")
    assert (found["value"], found["unit"], found["year"]) == (1, "av 2 kommuner", 2040)


def test_the_trade_adds_up_to_ssbs_own_total_and_the_rest_of_the_world_is_what_is_left(made):
    trade = made[1]["trade"]
    abroad = [r for r in trade if r["kind"] != "county"]
    assert len([r for r in trade if r["kind"] == "country"]) == 11 and {r["title"] for r in trade if r["kind"] == "rest"} == set(mapfigures.REST.values())
    for way, total in (("sold", 1778.79), ("bought", 1117.94)):
        assert sum(sum(r[way].values()) for r in abroad) == pytest.approx(total, abs=.5)
    counties = {r["title"]: r for r in trade if r["kind"] == "county"}
    assert counties["Vestland"]["bought"] is None and counties["Vestland"]["sold"]["Varer i alt"] == 138.234 and "Hele landet" not in counties


def test_every_two_digit_group_is_in_one_group_of_the_game():
    codes = {code for r in ssb_records() if r["type"] == "map_trade" for code in r["goods"] if len(code) == 2}
    assert len(codes) > 60 and sum(mapfigures.goods_of(dict.fromkeys(codes, 1e6)).values()) == len(codes)


def test_goods_that_do_not_add_up_are_left_out_and_said_and_nothing_else_stops(tmp_path):
    records = copy.deepcopy(ssb_records())
    next(r for r in records if r["type"] == "map_trade" and (r["way"], r["place"]) == ("sold", "00"))["goods"]["33"] = None
    build = built(tmp_path, records)
    assert failed(build) == [] and build.rows(mapfigures.TRADE) == []
    assert "the goods sold for 00 do not add up to SSB's total" in build.notes["simulator"]["map_figures_missing"]
    assert not {"oil_share_sold", "trade_without_oil"} & {f["key"] for f in build.rows(mapfigures.FIGURE)}


def test_a_build_with_an_earlier_answer_from_ssb_has_the_game_without_the_figures_that_are_not_there(tmp_path):
    build = built(tmp_path, [r for r in ssb_records() if not r["type"].startswith("map_")])
    assert failed(build) == [] and "homes_finished" in build.notes["simulator"]["map_figures_missing"]
    assert {"working_per_old", "care_work_main"} <= {f["key"] for f in build.rows(mapfigures.FIGURE)} and build.rows(simulator.MAP)


@pytest.mark.parametrize("change, said", [
    ({"value": 6.3}, "6.3 is not in the source's words"),
    ({"passages": ["noe helt annet 6,2"]}, "is not among what is known in the game"),
    ({"passages": []}, "is not among what is known in the game"),
    ({"url": "http://example.org"}, "no address, publisher or day"),
])
def test_a_figure_read_by_hand_stands_in_words_that_are_looked_up_each_week(change, said):
    assert mapfigures.held_faults(HELD, ON_MAP) == []
    held = copy.deepcopy(HELD)
    next(f for f in held["map"] if f["key"] == "budget_gap").update(change)
    assert any(said in fault for fault in mapfigures.held_faults(held, ON_MAP))
