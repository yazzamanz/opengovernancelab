"""A row of supervision or reporting says what a decree in Norsk Lovtidend says of its law (issue #425, after #283 and #295).

The law of the test build is given the field "Kongen bestemmer", and in one build a decree besides. Neither is a real law
or a real decree. The rows of the two lists then carry what the decree says, in the API and the files alike, and the
supervision list on the portal no longer calls the law "ikke i kraft".
"""

from __future__ import annotations

import json

import pytest

from ogl_ontology.duties import duty_statements
from ogl_publish import api as api_module
from ogl_publish.api import DECREES_ARE

from test_in_force import get
from test_in_force_decrees import decree
from test_in_force_explore_duties import needs_node, served
from test_portal_reader import run_reader
from test_publish import DUTY, LAW
from test_reporting import REPORT
from test_rundskriv_comments_portal import render, text
from test_supervision import S1, S2, S3, graph

SAID = {"state": "set", "date": "2026-12-01", "in_part": True}
LISTS = ("/supervision-powers", "/reporting-duties")


def both_lists(tmp, *decrees: dict):
    """A build with rows in both lists: S3 gives a supervision over a kommune, and S2 asks for a report."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(DUTY, "statements", DUTY["statements"] + [{**s, "paragraph": 1} for s in duty_statements(REPORT)])
        return served(tmp, *decrees, graph=graph())


@pytest.fixture(scope="module")
def waiting(tmp_path_factory):
    return both_lists(tmp_path_factory.mktemp("waiting"))


@pytest.fixture(scope="module")
def decreed(tmp_path_factory):
    return both_lists(tmp_path_factory.mktemp("decreed"), decree("2026-10-01-1", ["2026-12-01"], in_part=True, laws=(LAW,)))


def names_the_decrees(body: dict) -> bool:
    caveat, source = DECREES_ARE in body["caveats"], "in_force_decrees" in {p["input"] for p in body["provenance"]}
    assert caveat == source and (not caveat or body["caveats"][-1] == DECREES_ARE)   # after the caveats on the rows themselves
    assert len(body["caveats"]) == len(body["caveats_nb"]) == len(body["caveats_nb_short"])
    return caveat


@pytest.mark.parametrize("route", LISTS)
def test_a_row_gives_what_a_decree_says_of_its_law(route, waiting, decreed):
    rows = [r for r in get(waiting[1], route)["data"] if r["document_id"] == LAW]
    assert rows and all(r["in_force_decree"] is None for r in rows) and not names_the_decrees(get(waiting[1], route))
    body = get(decreed[1], route)
    assert LAW in {r["document_id"] for r in body["data"]} and names_the_decrees(body)
    assert all(r["in_force_decree"] == (SAID if r["document_id"] == LAW else None) for r in body["data"])


def test_an_answer_names_the_decrees_only_when_a_row_has_one(decreed):
    api = decreed[1]
    assert not names_the_decrees(get(api, "/reporting-duties", kind="forskrift"))       # the regulation's row: no decree is read for a regulation
    assert not names_the_decrees(get(api, f"/sections/{S1}/supervision-powers"))        # no row at all
    for route in (f"/sections/{S3}/supervision-powers", f"/sections/{S2}/reporting-duties"):
        body = get(api, route)
        assert [r["in_force_decree"] for r in body["data"]] == [SAID] * len(body["data"]) and names_the_decrees(body), route


@pytest.mark.parametrize("name", ["supervision_powers", "reporting_duties"])
def test_the_exported_files_have_it_too(name, waiting, decreed):
    for (folder, _), said in ((waiting, None), (decreed, SAID)):
        rows = json.loads((folder / "data" / f"{name}.json").read_text("utf-8"))
        assert LAW in {r["document_id"] for r in rows}
        assert all(r["in_force_decree"] == (said if r["document_id"] == LAW else None) for r in rows)


@needs_node
@pytest.mark.parametrize("which", ["waiting", "decreed"])
def test_the_static_reader_answers_as_the_api_does(which, request):
    folder, api = request.getfixturevalue(which)
    requests = [("/supervision-powers", {}), ("/supervision-powers", {"over": "kommune"}), ("/reporting-duties", {}), ("/reporting-duties", {"kind": "forskrift"}),
                (f"/sections/{S3}/supervision-powers", {}), (f"/sections/{S1}/supervision-powers", {}), (f"/sections/{S2}/reporting-duties", {})]
    answers, outside = run_reader(folder, requests)
    assert outside == [] and all(a["ok"] for a in answers), answers
    for (route, params), answer in zip(requests, answers):
        theirs = get(api, route, **params)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "page", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")), (route, params)


@needs_node
def test_the_supervision_list_does_not_call_a_law_set_in_force_by_a_decree_not_in_force(waiting, decreed):
    shown = lambda api: text(render("supervisionLists", {"__args": [get(api, "/supervision-powers", over="kommune")["data"]]}))
    assert "Vedtatt, ikke i kraft" in shown(waiting[1])
    assert "Delvis satt i kraft ved forskrift fra 1.12.2026" in shown(decreed[1]) and "ikke i kraft" not in shown(decreed[1])


@needs_node
def test_the_supervision_view_says_where_the_decree_is_from_only_when_a_row_has_one(waiting, decreed):
    decrees_are = api_module.NORWEGIAN[DECREES_ARE]
    said = lambda api: text(render("supervisionCaveats", get(api, "/supervision-powers", over="kommune")))
    assert decrees_are in said(decreed[1]) and decrees_are not in said(waiting[1])
    assert api_module.NORWEGIAN[api_module.CURRENT_LAW_ONLY] in said(waiting[1]) and api_module.NORWEGIAN[api_module.CURRENT_LAW_ONLY] in said(decreed[1])
