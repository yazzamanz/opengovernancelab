"""A law not in force says so in the Explore view and in the duty list too (issue #295, after #255 and #283).

The law of the test build is given the field "Kongen bestemmer", and in one build a decree besides. Neither is a real law
or a real decree. The slice of the Explore view and the duty list then carry its state, in the API and the files alike.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from ogl_publish.api import DECREES_ARE, Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import inforcedecrees, origin
from ogl_publish.store import load

from test_citation_search import text, view
from test_in_force import get
from test_in_force_decrees import decree
from test_portal_reader import run_reader
from test_publish import LAW, LOVTIDEND, REG, S1, make_build, small_graph

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
needs_node = pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")


def served(tmp: Path, *decrees: dict) -> tuple[Path, Api]:
    graph = small_graph()
    graph["meta"]["pack_dates"] = {"laws": "2026-12-19T02:31:33Z", "regulations": "2026-12-19T02:31:47Z"}
    next(n for n in graph["nodes"] if n["id"] == LAW)["date_in_force_raw"] = "Kongen bestemmer"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(origin, "SMALLEST_SHARE", 0)
        build = make_build(tmp, graph)
    if decrees:
        path = tmp / "in_force_decrees.jsonl"
        path.write_text("".join(json.dumps(d) + "\n" for d in decrees), "utf-8")
        build.inputs.append(Input(name=inforcedecrees.INPUT, path=str(path), **LOVTIDEND, content_sha256=inforcedecrees.records_sha256(path), sha256_covers=inforcedecrees.COVERS))
        build.input_sha256[inforcedecrees.INPUT] = build.inputs[-1].content_sha256
        inforcedecrees.run(build, {"fewest_in_force_decrees": 1})
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


@pytest.fixture(scope="module")
def waiting(tmp_path_factory):
    return served(tmp_path_factory.mktemp("waiting"))


@pytest.fixture(scope="module")
def decreed(tmp_path_factory):
    return served(tmp_path_factory.mktemp("decreed"), decree("2026-10-01-1", ["2026-12-01"], in_part=True, laws=(LAW,)))


def test_the_explore_slice_gives_the_state_of_each_law_and_regulation(waiting, decreed):
    for (_, api), said in ((waiting, None), (decreed, {"state": "set", "date": "2026-12-01", "in_part": True})):
        body = get(api, "/explore")
        nodes = {n["id"]: n for n in body["data"]["nodes"]}
        assert (nodes[LAW]["in_force_state"], nodes[LAW]["in_force_next"], nodes[LAW]["in_force_decree"]) == ("not_in_force", None, said)
        assert nodes[REG]["in_force_state"] != "not_in_force" and nodes[REG]["in_force_decree"] is None
        assert "in_force_state" not in nodes[S1] and nodes[S1]["doc"] == LAW   # a section has its law's state, and the view reads it there
        assert (DECREES_ARE in body["caveats"]) == ("in_force_decrees" in {p["input"] for p in body["provenance"]}) == bool(said)


def test_the_duty_list_gives_what_a_decree_says_of_each_law(waiting, decreed):
    assert [(r["document_id"], r["in_force_state"], r["in_force_decree"]) for r in get(waiting[1], "/duties")["data"]] == [(LAW, "not_in_force", None)]
    body = get(decreed[1], "/duties")
    assert body["data"][0]["in_force_decree"] == {"state": "set", "date": "2026-12-01", "in_part": True} and DECREES_ARE in body["caveats"]
    assert DECREES_ARE not in get(decreed[1], "/duties", kind="forskrift")["caveats"]


@needs_node
@pytest.mark.parametrize("which", ["waiting", "decreed"])
def test_the_static_reader_answers_as_the_api_does(which, request):
    folder, api = request.getfixturevalue(which)
    requests = [("/explore", {}), ("/duties", {}), ("/duties", {"kind": "forskrift"})]
    answers, outside = run_reader(folder, requests)
    assert outside == [] and all(a["ok"] for a in answers), answers
    for (route, params), answer in zip(requests, answers):
        theirs = get(api, route, **params)
        assert all(answer["body"][k] == theirs[k] for k in ("data", "caveats", "caveats_nb", "provenance", "statements")), (route, params)


@needs_node
def test_the_duty_list_shows_the_tag(waiting, decreed):
    row = text(view("dutyRow", get(waiting[1], "/duties")["data"][0]))
    assert "Vedtatt, ikke i kraft" in row
    row = text(view("dutyRow", get(decreed[1], "/duties")["data"][0]))
    assert "Delvis satt i kraft ved forskrift fra 1.12.2026" in row and "ikke i kraft" not in row
    # The page of one law's candidates reads the short answer in a folder and the whole one from a server.
    assert "d.in_force_decree || d.in_force_decrees" in (SRC / "lists.js").read_text("utf-8")


def test_the_explore_view_marks_a_law_not_in_force_wherever_it_is_named():
    script = (SRC / "explore.js").read_text("utf-8")
    assert 'n.t === "section" ? N[n.doc] : n' in script and "inForceWords(d.in_force_state, d.in_force_next, d.t, d.in_force_decree)" in script
    assert script.count("marks(n)") - script.count("remarks(n)") == 4                       # the lists, a table in the window, the details and the table below the graph
    assert '" · " + waits(n).toLowerCase()' in script          # the label in the graph
    assert script.count('waits(n) ? " · " + waits(n)') == 2    # the keyboard's hint and the search
    assert "const remarks = n => [note(n), waits(n)]" in script and script.count("remarks(n)") == 2   # what is copied and what is saved
