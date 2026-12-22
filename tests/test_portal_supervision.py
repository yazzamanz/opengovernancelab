"""The view of state supervision of a kommune on the portal (issue #234): which rows it shows, and what it says is missing."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from ogl_publish import api
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.store import load
from test_portal_reader import run_reader
from test_publish import make_build
from test_rundskriv_comments_portal import find, render, text
from test_supervision import S3, S4, graph

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


@pytest.fixture(scope="module")
def rows(tmp_path_factory) -> list[dict]:
    """The rows of a small build where S3 names a kommune and S4 has general words, as the page's reader gives them."""
    tmp = tmp_path_factory.mktemp("supervision")
    database = load(make_build(tmp, graph()).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site/portal")
    (answer,), _ = run_reader(tmp / "dist", [("/supervision-powers", {"limit": 200})])
    theirs = json.loads(json.dumps(Api(database).answer("GET", "/v1/supervision-powers", "limit=200")[1]))
    assert answer["body"]["data"] == theirs["data"] and {r["section_id"]: r["over"] for r in theirs["data"]} == {S3: "kommune", S4: "law"}
    return theirs["data"]


def shown(rows: list[dict]) -> dict:
    return render("supervisionLists", {"__args": [rows]})


def test_a_row_with_general_words_is_never_shown_as_a_row_over_a_kommune(rows):
    node = shown(rows)
    addresses = [a["attrs"]["href"] for a in find(node, "a")]
    assert any("paragraf-3" in a for a in addresses) and not any("paragraf-4" in a for a in addresses)
    assert "Tilsyn (1)" in text(node) and "Sanksjoner" not in text(node) and "tvangsmulkt" not in text(node)
    assert find(shown([r for r in rows if r["over"] == "law"]), "li") == []


def test_every_list_is_marked_and_a_row_has_its_sentences_and_its_duties(rows):
    node = shown([*rows, {**rows[0], "power": "sanction"}])
    assert len(find(node, "h2")) == 2 and all("Ikke validert" in text(h) for h in find(node, "h2"))
    assert "«Statsforvalteren skal føre tilsyn med at kommunen oppfyller plikter etter § 2 .»" in text(node)
    assert "nevner kapittel 30 i kommuneloven" in text(node) and "viser til den ene pliktkandidaten i loven (ikke validert)" in text(node)


def test_the_number_of_duties_says_at_least_only_when_some_are_left_out(rows):
    def said(referred: int, held: int) -> str:
        return text(shown([{**rows[0], "duty_sections_referred_to": [f"s{n}" for n in range(referred)], "duty_candidates_in_law": held}]))
    assert "viser til minst 1 av 7 pliktkandidater i loven" in said(1, 7) and "viser til alle 9 pliktkandidatene i loven" in said(9, 9)
    assert "Paragrafen viser til" not in said(0, 4)


def test_the_pages_caveats_are_about_the_rows_it_shows_and_name_no_law_that_is_not_there():
    everything = [api.NORWEGIAN[c] for c in (api.SUPERVISION_IS, api.SUPERVISION_MEASURED, api.CURRENT_LAW_ONLY)]
    said = text(render("supervisionCaveats", {"caveats_nb": everything}))
    assert "Les dette først" in said and "Ingen rad er validert" in said and "stemte i alle 26" in said and "begge fant" in everything[1]
    assert everything[2] in said   # what current law the data holds
    for words in ("matsvinnloven", "olkehelseloven", "aktørplikt", "generelle ord"):   # said of the rows with general words, which are not on the page
        assert words not in said, words


def test_a_law_that_is_passed_and_not_in_force_is_marked(rows):
    assert all("in_force_state" in r and "in_force_next" in r for r in rows) and "ikke i kraft" not in text(shown(rows))
    assert "Vedtatt, ikke i kraft" in text(shown([{**r, "in_force_state": "not_in_force"} for r in rows]))


def test_the_view_says_what_is_missing_with_the_figures_the_api_gives():
    said, measured = text(render("supervisionMisses", {"__args": [191]})), api.NORWEGIAN[api.SUPERVISION_MEASURED]
    assert "overser flere paragrafer enn det finner" in said and "Listen mangler flere paragrafer enn den har" in measured
    for words in ("omtrent 300 slike paragrafer", "omtrent 130 til 720"):
        assert words in said and words in measured
    drawn = [int(n) for n in re.search(r"av (\d+) trukne paragrafer med tilsyn gir (\d+) og (\d+) .*? av (\d+) med bare en sanksjon (\d+) og (\d+)", measured).groups()]
    assert f"leste {drawn[0] + drawn[3]} av dem hver for seg, og fant at {drawn[1] + drawn[4]} og {drawn[2] + drawn[5]} kunne gjelde en kommune" in said
    assert "merket 191 treff med slike generelle ord. De står ikke i listen" in said


def test_the_view_asks_for_the_rows_over_a_kommune_and_marks_the_page():
    source = (ROOT / "site/portal/src/lists.js").read_text("utf-8")
    view = source[source.index("async function supervisionView()"):source.index("// ---- counts for screening")]
    assert '{ over: "kommune", limit: 200 }' in view and "notReviewed()" in view and "supervisionCaveats(body)" in view
    assert view.index("supervisionMisses(") < view.index("supervisionLists(")   # what is missing is said before the list
