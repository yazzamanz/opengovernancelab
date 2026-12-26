"""The groups of people and organisations round the pyramid (the owner, 26 December 2026): the gate, the route and the file, and what the page shows."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from ogl_publish import groups
from ogl_publish.api import NORWEGIAN, NORWEGIAN_SHORT, PYRAMID_GROUPS_ARE, Api
from ogl_publish.export import export
from ogl_publish.ministry import LINES
from ogl_publish.steps import groups as step
from ogl_publish.store import load
from test_accessibility_check import NODE
from test_kommune_brief import with_briefs
from test_portal_reader import run_reader
from test_publish import LAW, R1, S1, get

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/portal/src/pyramid_groups.js").read_text("utf-8")
PYRAMID = (ROOT / "site/portal/src/pyramid.js").read_text("utf-8")
WORDS = "Loven skal sikre prøving."
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


def tie(**change) -> dict:
    return {"id": "tie-prove", "kind": groups.KIND, "written_on": "2026-12-26", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed",
            "about": LAW, "group_id": "pupils", "role": "receives", "section_id": S1, "quote": WORDS, **change}


def built(folder: Path, *ties: dict):
    build = with_briefs(folder, *ties)
    step.run(build, {})
    return build


def test_the_route_and_the_file_carry_the_tie_with_its_words_and_its_mark(tmp_path: Path):
    (tmp_path / "first").mkdir()
    service = built(tmp_path / "first").rows("service_type")[0]
    build = built(tmp_path, tie(), tie(id="tie-service", about=service["id"], section_id=None, quote=groups.plain(service["recipients"])))
    assert {c["check"]: c["passed"] for c in build.checks}[step.MARKING] is True and build.notes[groups.KIND]["shown"] == 2
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/pyramid")
    found, nodes = body["data"]["groups"], body["data"]["nodes"]
    at = {nodes[t[1]]["id"]: t for t in found["ties"]}
    pupils = [g["id"] for g in found["list"]].index("pupils")
    assert at[LAW] == [pupils, at[LAW][1], groups.ROLES.index("receives"), S1, "1", WORDS] and at[service["id"]][3:5] == [None, None]
    assert found["laws_read"] == 1 and found["marks"] == ["Lest av KI (Prøvemodell 1, 2026-12-26). Ikke validert."] and found["review_status"] == "unreviewed"
    assert PYRAMID_GROUPS_ARE in body["caveats"] and PYRAMID_GROUPS_ARE in NORWEGIAN and PYRAMID_GROUPS_ARE in NORWEGIAN_SHORT
    assert json.loads((tmp_path / "dist/data/pyramid.json").read_text("utf-8"))["groups"] == found
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/pyramid", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_build_without_ties_has_no_groups(tmp_path: Path):
    body = get(Api(load(built(tmp_path).write(tmp_path / "builds"), tmp_path / "served")), "/v1/pyramid")
    assert body["data"]["groups"] is None and PYRAMID_GROUPS_ARE not in body["caveats"]


@pytest.mark.parametrize(("change", "reason"), [
    ({"quote": "Loven gir alle prøving."}, "words_not_there"), ({"quote": " "}, "tie_not_read"), ({"score": 5}, "tie_not_read"), ({"group_id": "voters"}, "group_not_known"),
    ({"role": "harmed"}, "role_not_known"), ({"section_id": R1}, "section_not_in_the_law"), ({"section_id": None}, "section_not_in_the_law"), ({"about": "law:nowhere"}, "not_in_build")])
def test_a_tie_whose_words_are_not_there_is_left_out(tmp_path: Path, change: dict, reason: str):
    build = built(tmp_path, tie(**change))
    assert not build.rows(groups.KIND) and reason in build.notes[groups.KIND]["refused"][0]["reasons"]


def test_a_service_gives_something_or_checks_the_group_and_names_no_section():
    assert groups.check(tie(about="s", section_id=None, quote="Barn"), {}, {}, {"s": "Barn fra ett år"}) == []
    assert groups.check(tie(about="s", section_id=None, quote="Barn", role="regulated"), {}, {}, {"s": "Barn fra ett år"}) == []
    assert groups.check(tie(about="s", quote="Barn"), {}, {}, {"s": "Barn fra ett år"}) == ["a_service_has_no_section"]


def test_a_repealed_section_carries_no_tie():
    assert groups.check(tie(), {LAW: {}}, {S1: {"document_id": LAW, "status": "repealed", "text": WORDS}}, {}) == ["section_repealed"]


@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"generated_by": {"model": "", "version": "1"}}])
def test_a_tie_without_its_mark_stops_the_build(tmp_path: Path, change: dict):
    build = built(tmp_path, tie(**change))
    assert not build.rows(groups.KIND) and any(not c["passed"] for c in build.checks if c["check"].startswith("group ties"))


def test_the_counts_are_figures_the_ministries_pages_already_show():
    known = {line["id"] for line in LINES} | {groups.KOMMUNER}
    assert {c for g in groups.GROUPS for c in g["counts"]} <= known and len(groups.IDS) == len(groups.GROUPS)


def test_the_ties_in_the_repository_are_whole_and_each_stands_once():
    ties = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == groups.KIND]
    assert ties and all(set(t) == groups.FIELDS and t["group_id"] in groups.IDS and t["role"] in groups.ROLES and t["review_status"] == "unreviewed" for t in ties)
    assert len({(t["about"], t["group_id"], t["role"]) for t in ties}) == len(ties) == len({t["id"] for t in ties})


@needs_node
def test_a_bubble_is_split_by_duties_and_the_groups_stand_on_each_side():
    found = {"list": [{"of": "people", "name": "Elever", "short": "Elever", "counts": [{"value": 600000}]}, {"of": "people", "name": "Ansatte", "short": "Ansatte", "counts": []},
                      {"of": "organisations", "name": "Kommuner", "short": "Kommuner", "counts": [{"value": 357}]}, {"of": "organisations", "name": "Ingen", "short": "Ingen", "counts": []}],
             "ties": [[0, 0, 0, "s", "1", "a"], [0, 0, 1, "s", "1", "b"], [0, 1, 1, None, None, "c"], [1, 0, 0, "s", "1", "d"], [2, 0, 0, "s", "1", "e"]]}
    code = JS + f"""pyramidGroups.read({json.dumps(found)}, [{{id: "l", t: "law"}}, {{id: "t", t: "service"}}]);
      const at = pyramidGroups.layout({{ W: 1000, small: false, outline: [[[500, 0], [200, 600], [800, 600], [500, 0]]], from: 50, to: 550 }});
      console.log(JSON.stringify(at.map(p => ({{ short: p.g.short, part: p.g.part, x: p.x, r: p.r, left: p.left }}))));"""
    at = {p["short"]: p for p in json.loads(subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True).stdout)}
    assert set(at) == {"Elever", "Ansatte", "Kommuner"}   # a group nothing is tied to has no bubble
    assert at["Elever"]["part"] == pytest.approx(1 / 3) and at["Kommuner"]["part"] == 1
    assert at["Elever"]["left"] and at["Elever"]["x"] < 500 < at["Kommuner"]["x"] and at["Elever"]["r"] > at["Kommuner"]["r"]


def test_the_page_says_that_ai_read_it_and_what_the_bubbles_do_not_say():
    assert "data.marks.join" in JS and "notReviewed()" in JS and "Listene er ikke komplette." in JS and "Den kan gjelde noen likevel." in JS
    assert "Vi har ikke noe tall på hvor mange de er." in JS and "striped" in JS   # the two do not rest on colour alone
    assert "De sier ikke hvor viktig gruppen er, eller hvor mye pliktene eller rettene betyr for den." in JS
    assert "xp-pgroups" in PYRAMID and "data-pg" in JS
