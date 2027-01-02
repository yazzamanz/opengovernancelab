"""SIM Norge on the map: the challenges and what may happen, as rows an AI wrote with a source behind what is known (issue #1181, part 2)."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from ogl_publish import simulator
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.steps import simulator as step
from ogl_publish.steps.pastyear import CONSTITUTION
from ogl_publish.store import load

from test_bill_remarks import failed
from test_publish import get
from test_simulator import DRAFTS, built

ROOT = Path(__file__).resolve().parents[1]
ROWS = [line for line in DRAFTS if line["kind"] == simulator.MAP]
FLOOR = {line["key"] for line in DRAFTS if line["kind"] == simulator.FLOOR and line["about"] == "project"}


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    folder = tmp_path_factory.mktemp("map")
    build = built(folder)
    assert failed(build) == []
    store = load(build.write(folder / "builds"), folder / "served")
    export(store, folder / "dist")
    return Api(store), json.loads((folder / "dist" / "data" / "simulator_map.json").read_text("utf-8")), json.loads((folder / "dist" / "data" / "simulator.json").read_text("utf-8"))


def test_the_file_and_the_route_say_the_same_and_the_other_pages_do_not_fetch_it(served):
    api, file, other = served
    body = get(api, "/v1/simulator-map")
    assert body["data"] == file and body["caveats"][0].startswith("The challenges, what may happen and what can be done are written by a language model")
    assert [len(file[k]) for k in ("challenges", "happenings", "measures", "choices")] == [12, 18, 107, 16]
    assert "challenges" not in other and "happenings" not in other


def test_every_row_is_marked_and_no_private_page_is_linked(served):
    rows = [r for k in ("challenges", "happenings", "measures", "choices") for r in served[1][k]]
    assert all(r["review_status"] == "unreviewed" and "Claude Opus 5.6" in r["mark"] and r["mark"].endswith("Ikke validert.") for r in rows)
    edited = {d["id"] for d in DRAFTS if d["kind"] == simulator.MAP and d.get("edited_on")}
    assert {r["id"] for r in rows} & edited and all(("endret av KI" in r["mark"]) == bool(r["edited_on"]) == (r["id"] in edited) for r in rows)      # issue #1491
    assert "claude.ai" not in json.dumps(ROWS)


def test_a_challenge_shows_what_is_known_with_the_words_of_the_source(served):
    for row in served[1]["challenges"]:
        assert row["known"] and all(k["links"] and k["passages"] for k in row["known"]), row["key"]


def test_every_law_a_happening_touches_has_an_address(served):
    assert all(law["url"].startswith("https://lovdata.no/lov/") for k in ("happenings", "measures") for r in served[1][k] for law in r["laws"])


def test_every_effect_has_a_unit_and_every_event_is_one_the_model_has(served):
    file = served[1]
    assert {k for r in file["happenings"] for k in r["shape"].get("effects", {})} <= set(file["effects"])
    assert {k for r in file["measures"] for k in r["shape"].get("effects", {})} <= set(file["measure_effects"])
    assert {r["shape"]["event"] for r in file["happenings"] if "event" in r["shape"]} == set(simulator.EVENTS)


def test_a_measure_moves_only_what_the_model_has_and_builds_only_on_what_the_floor_has(served):
    _, file, other = served
    steps = re.search(r"const STEPS = \{(.*?)\};", (ROOT / "site" / "portal" / "src" / "sim_model.js").read_text("utf-8"), re.S)[1]
    assert set(simulator.MAP_LEVERS) <= set(re.findall(r"(\w+):", steps))
    projects = {r["key"] for r in other["floor"] if r["about"] == "project"}
    assert {k for r in file["measures"] for k in r["shape"].get("builds_on", [])} <= projects


def test_a_number_reckoned_from_a_source_links_to_it(served):
    values = [v for r in served[1]["measures"] for v in r["shape"].get("values", [])]
    assert values and all(v["links"] for v in values if v["rests_on"] in ("source", "reckoned"))
    assert not [v for v in values if "Se analysen" in v["how"]]


def test_a_lower_figure_is_never_called_a_saving():
    assert not [r["key"] for r in ROWS if any(word in json.dumps({**r, "known": [k["text"] for k in r["known"]]}, ensure_ascii=False).lower() for word in ("besparelse", "innsparing", "staten sparer"))]


def _first(rows: list[dict], about: str, has: str | None = None) -> dict:
    return next(r for r in rows if r["about"] == about and (has is None or has in r["shape"]))


@pytest.mark.parametrize("change, said", [
    (lambda rows: rows.append(copy.deepcopy(rows[0])), "is there twice"),
    (lambda rows: _first(rows, "challenge").update(about="gull"), "about nothing the game has"),
    (lambda rows: _first(rows, "challenge")["known"][0].update(links=[]), "known without a source"),
    (lambda rows: _first(rows, "challenge")["known"][0].update(passages=[]), "known without a source"),
    (lambda rows: _first(rows, "challenge").update(known=[]), "does not say what is known"),
    (lambda rows: _first(rows, "challenge")["shape"].pop("unsure"), "does not say what is known"),
    (lambda rows: _first(rows, "challenge")["shape"].update(decide=[2050, 2030]), "does not say when to decide"),
    (lambda rows: _first(rows, "challenge")["shape"]["ways"][0].update(against=""), "what speaks for and against"),
    (lambda rows: _first(rows, "challenge").update(text="Det koster 987 milliarder kroner."), "987 has neither a source"),
    (lambda rows: _first(rows, "challenge")["shape"]["numbers"][0].update(how=""), "does not say what it rests on"),
    (lambda rows: _first(rows, "happening").update(laws=[]), "which law it touches"),
    (lambda rows: _first(rows, "happening")["shape"].update(span=[2020, 2030]), "a year the model cannot use"),
    (lambda rows: _first(rows, "happening")["shape"].update(touches=["gull"]), "gull is no challenge"),
    (lambda rows: _first(rows, "happening", "event")["shape"].update(event="gull"), "nothing the model can reckon with"),
    (lambda rows: _first(rows, "happening", "event")["shape"].update(effects={"cost": 1}), "or two things at once"),
    (lambda rows: _first(rows, "happening", "effects")["shape"]["effects"].update(gull=1), "gull is no effect"),
    (lambda rows: _first(rows, "happening")["shape"]["ways"][0]["effects"].update(gull=1), "gull is no effect of an answer"),
    (lambda rows: _first(rows, "happening")["shape"]["ways"][0].pop("after"), "does not say what follows"),
    (lambda rows: _first(rows, "measure").update(against=""), "what speaks for and against it"),
    (lambda rows: _first(rows, "choice").update(gains=""), "what speaks for and against it"),
    (lambda rows: _first(rows, "measure")["shape"].update(how="Det virker."), "does not say what the AI assumes"),
    (lambda rows: _first(rows, "measure")["shape"].update(effects={}), "does not say what the AI assumes"),
    (lambda rows: _first(rows, "measure")["shape"]["effects"].update(gull=1), "gull is no effect of a measure"),
    (lambda rows: _first(rows, "measure")["shape"].update(answers=[]), "is no challenge in the game"),
    (lambda rows: _first(rows, "measure")["shape"].update(answers=[{"challenge": "strom", "way": 9}]), "has no such way"),
    (lambda rows: _first(rows, "measure").update(gains="Gir 987 arbeidsplasser."), "987 has neither a source"),
    (lambda rows: _first(rows, "measure", "lever")["shape"]["lever"].update(key="gull"), "gull is no choice the model has"),
    (lambda rows: _first(rows, "measure", "lever")["shape"].update(builds_on=["warm"]), "says what it does in two ways"),
    (lambda rows: _first(rows, "measure", "values")["shape"]["values"][0].update(rests_on="judgement", links=[{"words": "Et sted", "url": "https://www.ssb.no/"}]), "has a link that leads to no page"),
    (lambda rows: _first(rows, "measure", "builds_on")["shape"].update(builds_on=["gull"]), "gull is no project on the floor"),
    (lambda rows: _first(rows, "measure", "effects")["shape"].update(reckoned_by="gull"), "gull is no rule of the game"),
    (lambda rows: _first(rows, "measure", "values")["shape"]["values"][0].pop("unit"), "does not say what it is, its unit"),
    (lambda rows: _first(rows, "measure", "values")["shape"]["values"][0].update(value="mye"), "does not say what it is, its unit"),
    (lambda rows: _first(rows, "measure", "values")["shape"]["values"][0].update(rests_on="reckoned", links=[]), "does not link to it"),
    (lambda rows: _first(rows, "measure", "values")["shape"]["values"].append(_first(rows, "measure", "values")["shape"]["values"][0]), "is there twice"),
    (lambda rows: _first(rows, "happening")["shape"].update(ready=["gull"]), "gull is no measure or choice"),
    (lambda rows: _first(rows, "measure", "with")["shape"].update(**{"with": ["gull"]}), "gull is no measure or choice"),
    (lambda rows: _first(rows, "measure", "cheaper")["shape"]["cheaper"].update(measure="gull"), "gull is no measure or choice"),
    (lambda rows: next(w for r in rows for w in r["shape"].get("ways", []) if "gives" in w)["gives"].update(measure="gull"), "gull is no measure or choice"),
    (lambda rows: _first(rows, "choice").update(key="pension"), "is named with L:"),
    (lambda rows: _first(rows, "choice")["shape"].pop("step"), "a choice without a step"),
])
def test_a_row_that_lacks_what_the_page_must_say_is_named(change, said):
    rows = copy.deepcopy(ROWS)
    change(rows)
    assert simulator.map_faults(ROWS, FLOOR) == [] and any(said in fault for fault in simulator.map_faults(rows, FLOOR))


@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"text": "Det koster 987 milliarder kroner."}])
def test_a_row_without_its_mark_or_a_number_nobody_can_trace_stops_the_build(tmp_path, change):
    lines = copy.deepcopy(DRAFTS)
    next(r for r in lines if r["kind"] == simulator.MAP).update(change)
    assert failed(built(tmp_path, drafts=lines))


def test_a_measure_that_builds_on_no_project_of_the_floor_stops_the_build(tmp_path):
    lines = copy.deepcopy(DRAFTS)
    _first([r for r in lines if r["kind"] == simulator.MAP], "measure", "builds_on")["shape"].update(builds_on=["gull"])
    assert failed(built(tmp_path, drafts=lines))


def test_a_build_without_the_rows_still_has_the_simulator(tmp_path):
    build = built(tmp_path, drafts=[r for r in DRAFTS if r["kind"] != simulator.MAP])
    assert failed(build) == []
    store = load(build.write(tmp_path / "builds"), tmp_path / "served")
    assert get(Api(store), "/v1/simulator")["data"]["figures"]
    export(store, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "simulator_map.json").exists()


@pytest.mark.parametrize("text, passages, missing", [
    ("Rundt 300 000 flere soldater.", ["Europe could need 300,000 more troops"], set()),
    ("Produksjonen var 239,2 millioner.", ["Norway produced 239.2 million"], set()),
    ("SSB sier 369 544 i 2040 og 361 455 i 2060.", ["369 544 361 455"], set()),
    ("Produksjonen er 159 millioner i 2035, 34 prosent mindre.", ["Norway produced 239.2 million"], {"159", "34"}),
    ("1X og DHIS2 lager 10 000 deler med 3D-print.", ["capacity for 10,000 units"], set()),
    ("Det er 15 prosent.", ["Det er 115 prosent, eller 15,5."], {"15"}),
])
def test_a_figure_said_to_be_known_stands_in_the_words_of_the_source(text, passages, missing):
    rows = copy.deepcopy(ROWS)
    row = _first(rows, "challenge")
    row["known"].append({**row["known"][0], "text": text, "passages": passages})
    row["shape"]["numbers"] = [n for n in row["shape"]["numbers"] if n["number"] not in ("159", "34", "15")]
    assert {f.split(": ")[1].split(" ")[0] for f in simulator.map_faults(rows) if "is said to be known" in f} == missing


def test_a_front_page_is_a_source_only_where_its_own_words_are_given():
    known = {**_first(ROWS, "challenge")["known"][0], "links": [{"words": "Et firma", "url": "https://example.org/"}]}
    link = known["links"][0]
    assert simulator._linked(link, front=True) and not simulator._linked(link)
    rows = copy.deepcopy(ROWS)
    row = _first(rows, "challenge")
    row["known"][0] = known
    assert not [f for f in simulator.map_faults(rows) if f.startswith(row["id"])]
    known["passages"] = []
    assert any("known without a source" in f for f in simulator.map_faults(rows))


class Whole:
    """The two tables the laws are looked up in, with the Constitution as every whole build has it."""

    def __init__(self, words: dict[str, str], ids: tuple[str, ...] = (CONSTITUTION,)):
        self.tables = {"document": [{"id": i} for i in ids], "section": [{"id": f"s{place}", "document_id": CONSTITUTION, "number": place, "text": text} for place, text in words.items()]}

    def rows(self, name: str) -> list[dict]:
        return self.tables[name]


def test_the_constitutions_words_are_looked_up_and_an_act_a_whole_build_lacks_is_named():
    grounded = [{"id": r["key"], "laws": [law for law in r["laws"] if law["document_id"] == CONSTITUTION]} for r in ROWS]
    grounded = [r for r in grounded if r["laws"]]
    words = {law["place"]: law["quote"] for r in grounded for law in r["laws"]}
    assert {r["id"] for r in grounded} == {"usa", "hav", "uniai", "kind1", "cash1"} and not [law for r in ROWS for law in r["laws"] if law["document_id"] == "law:1814-05-17"]

    kept, changed = step._laws(Whole(words), grounded)
    assert changed == [] and all(law["section_id"] for laws in kept.values() for law in laws)
    assert {law["url"] for laws in kept.values() for law in laws} == {f"https://lovdata.no/lov/1814-05-17/§{n}" for n in (26, 109, 110, 112)}

    kept, changed = step._laws(Whole(dict.fromkeys(words, "Andre ord.")), grounded)
    assert len(changed) == 5 and not any(kept.values())



@pytest.mark.parametrize("kind", [simulator.EVENT, simulator.FLOOR, simulator.MAP])
def test_any_act_a_simulator_row_names_and_a_whole_build_lacks_is_found(kind):
    rows = [r for r in DRAFTS if r["kind"] in (simulator.EVENT, simulator.FLOOR, simulator.MAP)]
    acts = tuple(sorted({law["document_id"] for r in rows for law in r["laws"]} | {CONSTITUTION}))
    assert step._unknown_acts(Whole({}, ids=acts), rows) == []
    row = copy.deepcopy(next(r for r in rows if r["kind"] == kind and r["laws"]))
    row["laws"][0]["document_id"] = "law:1814-05-17"
    assert step._unknown_acts(Whole({}, ids=acts), [row]) == [(row["id"], "law:1814-05-17")]
    assert step._unknown_acts(Whole({}, ids=("law:2001-01-01-1",)), [row]) == []      # a small build cannot tell


def test_every_act_a_simulator_row_names_is_written_as_the_build_writes_ids():
    """Without Lovdata's packs: an id with no number at the end, as the Grunnlov had in one row, names no document."""
    ids = {(r["id"], law["document_id"]) for r in DRAFTS for law in r.get("laws", [])}
    assert not [(row, act) for row, act in ids if not re.fullmatch(r"(law|forskrift):\d{4}-\d{2}-\d{2}-\d+", act)]


def test_a_whole_build_stops_on_an_act_it_lacks(tmp_path, monkeypatch):
    monkeypatch.setattr(step, "CONSTITUTION", "law:2001-01-01-1")      # an act make_build has stands in for the sign of a whole build
    assert "simulator: every act a row names is a document in the build" in failed(built(tmp_path))
