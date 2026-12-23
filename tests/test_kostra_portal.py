"""SSB's spending per KOSTRA function on the portal: the route, the export file and the page (issue #191, step 1b). No network."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ogl_publish.api import NORWEGIAN, Api
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import kostrafunctions
from ogl_publish.store import load
from ssb_pxweb import accounts

from test_kostra_functions import FUNCTIONS, _with_totals, dataset
from test_portal_reader import NODE, ROOT, run_reader
from test_publish import TYPE, get, make_build


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("kostra")
    fewest, kostrafunctions.FEWEST_ROWS = kostrafunctions.FEWEST_ROWS, 3
    try:
        # 202 has a figure larger than 201's and no service type; 304 has no figure; FGK7 is SSB's group
        records = accounts.function_totals(dataset(), "https://data.ssb.no/x", "2026-12-21T12:00:00Z")
        build = _with_totals(tmp, records)
    finally:
        kostrafunctions.FEWEST_ROWS = fewest
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def test_the_route_lists_functions_by_net_spending_with_their_service_types_and_keeps_ssbs_groups_apart(built):
    _, api = built
    body = get(api, "/v1/kostra-functions")
    data = body["data"]
    # largest net first; a function with no figure last
    assert [r["code"] for r in data["functions"]] == ["301", "202", "201", "304"]
    assert [r["code"] for r in data["groups"]] == ["FGK7"] and all(r["kind"] == "group" and r["service_types"] == [] for r in data["groups"])
    by_code = {r["code"]: r for r in data["functions"]}
    tied = by_code["201"]["service_types"]
    assert {"id": TYPE, "label": "Prøving for barn", "review_status": "unreviewed", "generated_by": {"model": "testmodell", "version": "1"}, "drafted": "2026-12-19"} in tied and all(t["label"] and t["review_status"] == "unreviewed" for t in tied)
    assert by_code["202"]["service_types"] == [] and by_code["202"]["label"] == FUNCTIONS["202"]
    assert by_code["304"]["net_operating_expenditure"] is None and by_code["304"]["ssb_marks"]["net_operating_expenditure"] == "."
    assert (by_code["201"]["net_operating_expenditure"], by_code["201"]["gross_operating_expenditure"], by_code["201"]["unit"]) == (1000, 1001, "1000 kr")
    # the build's totals, over the functions only: 1000 of 6000 on a function with a service type
    totals = data["totals"]
    assert (totals["net_operating_expenditure_1000_kr"], totals["of_which_on_functions_with_a_service_type"]) == (6000, 1000)
    assert totals["share_of_net_on_functions_with_a_service_type_pct"] == 16.7 and totals["functions_with_a_service_type"] == 1
    # what the answer says of itself: SSB's figures, the project's unreviewed draft beside them, and where each comes from
    assert body["statements"]["link_class"] == "asserted" and "unreviewed" in body["statements"]["meaning"]
    assert any("never added to the functions" in c for c in body["caveats"]) and any("not a score" in c for c in body["caveats"])
    assert all(c in NORWEGIAN for c in body["caveats"]) and len(body["caveats_nb"]) == len(body["caveats"])   # every caveat has its Norwegian sentence
    assert any("aldri lagt sammen med funksjonene" in c for c in body["caveats_nb"]) and any("ikke en poengsum" in c for c in body["caveats_nb"])
    sources = {p["input"]: p for p in body["provenance"]}
    assert sources[kostrafunctions.INPUT]["source"] == "ssb-kostra" and sources[kostrafunctions.INPUT]["licence_verified"] is False
    assert "service_types" in sources and all(len(p["sha256"]) == 64 for p in body["provenance"])
    assert set(body) >= {"data", "build", "provenance", "statements", "caveats"} and set(body["statements"]) >= {"link_class", "review_status"}


def test_a_build_without_the_table_says_so(tmp_path: Path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    status, body = api.answer("GET", "/v1/kostra-functions", "")
    assert status == 404 and "no KOSTRA functions" in body["error"]["message"]


def test_the_export_file_holds_what_the_route_gives(built):
    folder, api = built
    written = json.loads((folder / "data" / "kostra_functions.json").read_text("utf-8"))
    assert written == get(api, "/v1/kostra-functions")["data"]
    build = json.loads((folder / "data" / "build.json").read_text("utf-8"))
    assert build["has_kostra_functions"] is True and build["caveats"]["kostra_functions"] and build["caveats_nb"]["kostra_functions"]
    assert build["statements"]["kostra_functions"]["link_class"] == "asserted"
    assert {p["input"] for p in build["provenance"]["kostra_functions"]} >= {kostrafunctions.INPUT}


def test_an_export_without_the_table_writes_no_file(tmp_path: Path):
    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "kostra_functions.json").exists()
    assert json.loads((tmp_path / "dist" / "data" / "build.json").read_text("utf-8"))["has_kostra_functions"] is False


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's reader")
def test_the_pages_reader_gives_what_the_api_gives(built):
    folder, api = built
    (answer,), outside = run_reader(folder, [("/kostra-functions", {})])
    assert answer["ok"], answer
    theirs = get(api, "/v1/kostra-functions")
    assert all(answer["body"][k] == theirs[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_the_page_names_the_source_links_each_service_type_and_claims_nothing_more():
    page = portal_page(ROOT / "site" / "portal")
    start = page.index("// ---- what the kommuner spend on each KOSTRA function")
    part = page[start: page.index("\n// ----", start + 10)]
    assert "Kilde: Statistisk sentralbyrå, tabell 12367" in part
    assert "ikke beskrevet ennå" in part and "Dette er en telling i kroner, ikke en poengsum." in part
    assert 'link("service-type/" + enc(t.id)' in part and "notReviewed()" in part                  # each service type to its page, marked as a draft
    assert "(1000\\u00a0kr)" in part                                                                    # the figure as SSB gives it
    assert "ikke lagt sammen med funksjonene" in part                                              # SSB's groups stand apart
    assert not re.search(r"besparelse|innsparing|sparer|spart", part, re.IGNORECASE)               # a figure is never called a saving
    assert not re.search(r"koster tjenesten|tjenestens kostnad|kostnaden for tjenesten", part, re.IGNORECASE)   # nor the cost of a service
    assert 'name === "kostra-functions" ? kostraFunctionsView(args[0])' in page
