"""A directorate's comment under a section on the portal: the routes, the export and the page (issue #243). No network."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import rundskrivcomments
from ogl_publish.store import load

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import LAW, REG, R1, S1, S2, get, make_build

COMMENT = "Bestemmelsen sier hva loven skal sikre."
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("comments")
    database = load(make_build(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


@pytest.fixture(scope="module")
def without(tmp_path_factory) -> tuple[Path, Api]:
    """The same build with no comments from rundskriv: no section shows anything, and nothing breaks."""
    tmp = tmp_path_factory.mktemp("without")
    build = make_build(tmp)
    build.tables.pop(rundskrivcomments.RUNDSKRIV_COMMENT.name)
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def render(function: str, argument: dict) -> dict:
    """What one of the page's view functions builds, as a tree of {tag, attrs, children}."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "argument.json"
        path.write_text(json.dumps(argument, ensure_ascii=False), "utf-8")
        done = subprocess.run([NODE, str(ROOT / "tests" / "portal_view_run.js"), str(ROOT / "site" / "portal" / "src"), function, str(path)],
                              capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def text(node) -> str:
    return node if isinstance(node, str) else "".join(text(c) for c in node["children"])


def find(node, tag: str) -> list[dict]:
    if isinstance(node, str):
        return []
    return ([node] if node["tag"] == tag else []) + [f for c in node["children"] for f in find(c, tag)]


# --- the routes --------------------------------------------------------------------------------------------------

def test_a_document_lists_its_commented_sections_in_its_own_order_without_the_words(built):
    _, api = built
    body = get(api, f"/v1/documents/{LAW}/comments")
    [row] = body["data"]
    assert row["section_id"] == S1 and row["section_number"] == "1" and row["issuer"] == "Helsedirektoratet" and "comment" not in row
    assert row["last_changed"] == "2025-05-28" and row["section_url"].startswith("https://www.helsedirektoratet.no/rundskriv/")
    assert body["page"] == {"comments": 1, "sections": 1}
    assert body["statements"]["link_class"] == "asserted" and "not the law" in body["caveats"][0]
    assert [e["input"] for e in body["provenance"]] == [rundskrivcomments.INPUT]
    assert get(api, f"/v1/documents/{REG}/comments")["data"] == []   # a document with no comment: an empty list, not an error


def test_a_build_without_the_table_answers_404_on_both_routes(without):
    _, api = without
    for path in (f"/v1/sections/{S1}/comments", f"/v1/documents/{LAW}/comments"):
        status, body = api.answer("GET", path, "")
        assert status == 404 and "no comments from rundskriv" in body["error"]["message"], path


# --- the export --------------------------------------------------------------------------------------------------

def test_the_document_file_holds_each_comment_whole_under_its_section(built):
    folder, api = built
    written = json.loads((folder / "data" / "doc" / "law-2001-01-01-1.json").read_text("utf-8"))["section_comments"]
    assert written == {S1: get(api, f"/v1/sections/{S1}/comments")["data"]}   # only sections that have one, the row as the table has it
    assert written[S1][0]["comment"] == COMMENT
    build = json.loads((folder / "data" / "build.json").read_text("utf-8"))
    assert build["has_rundskriv_comments"] is True and build["statements"]["section_comments"]["link_class"] == "asserted"
    assert build["caveats_nb"]["section_comments"] and build["caveats_nb"]["section_comments"] != build["caveats"]["section_comments"]
    assert [p["input"] for p in build["provenance"]["section_comments"]] == [rundskrivcomments.INPUT]
    assert build["provenance"]["section_comments"][0]["licence_verified"] is False


def test_an_export_without_the_table_has_no_comments_and_says_so(without):
    folder, _ = without
    assert "section_comments" not in json.loads((folder / "data" / "doc" / "law-2001-01-01-1.json").read_text("utf-8"))
    assert json.loads((folder / "data" / "build.json").read_text("utf-8"))["has_rundskriv_comments"] is False


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(built):
    folder, api = built
    requests = [(f"/sections/{S1}/comments", {}), (f"/sections/{S2}/comments", {}), (f"/sections/{R1}/comments", {}),
                (f"/documents/{LAW}/comments", {}), (f"/documents/{REG}/comments", {})]
    answers, outside = run_reader(folder, requests)
    assert outside == ["data/build.json"] or outside == [], outside
    for (route, _), answer in zip(requests, answers):
        assert answer["ok"], (route, answer)
        theirs = get(api, "/v1" + route)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements", "page")), route
    assert answers[0]["body"]["data"][0]["comment"] == COMMENT and answers[1]["body"]["data"] == []


@needs_node
def test_the_pages_reader_says_when_the_build_has_no_comments(without):
    folder, _ = without
    answers, _ = run_reader(folder, [(f"/sections/{S1}/comments", {}), (f"/documents/{LAW}/comments", {}), (f"/sections/{S1}", {})])
    assert [a["ok"] for a in answers] == [False, False, True]   # the section itself still opens
    assert all(a["error"] == "Dette bygget har ingen kommentarer fra rundskriv" for a in answers[:2])


# --- the page ----------------------------------------------------------------------------------------------------

@needs_node
def test_the_section_shows_the_directorates_words_whole_with_source_date_and_licence(built):
    _, api = built
    body = get(api, f"/v1/sections/{S1}/comments")
    shown = render("commentsBlock", body)
    words = text(shown)
    assert "Helsedirektoratets kommentar" in words and "Direktoratets tolkning" in words and "ikke bekreftet" not in words
    assert "egen tolkning av paragrafen" in words and "ikke lovens tekst og ikke dette prosjektets syn" in words
    assert "Kilde: Helsedirektoratet." in words and "Lisens:" not in words and "åndsverkloven § 14" in words   # NLOD is stated for its open data, not for these pages
    assert "Siste faglige endring 28.5.2025" in words and "Prøveloven med kommentarer" in words
    assert "proveloven-med-kommentarer" not in words                                       # the title, not the address slug (issue #247)
    assert "Fra rundskrivet Prøveloven med kommentarer, 1. Formål · " in words            # and the chapter apart from it (issue #261)
    assert [d for d in find(shown, "div") if d["attrs"].get("class") == "text"] == [{"tag": "div", "attrs": {"class": "text"}, "children": [COMMENT]}]
    hrefs = [a["attrs"]["href"] for a in find(shown, "a")]
    row = body["data"][0]
    assert hrefs == [row["page_url"], row["section_url"]]
    assert "tolkning av en paragraf" not in words and "lesning av en paragraf" in words   # the caveat, in Norwegian
    assert not [d for d in find(shown, "details") if not text(find(d, "summary")[0]).startswith(("Les ", "Kilde, "))]   # a short comment is not folded (the fold of "Les dette først" and of the source are their own)


@needs_node
def test_a_record_without_a_title_shows_the_short_name(built):
    _, api = built
    body = get(api, f"/v1/sections/{S1}/comments")
    body["data"][0]["rundskriv_title"] = None
    words = text(render("commentsBlock", body))
    assert "Fra rundskrivet " + body["data"][0]["rundskriv"] in words


@needs_node
def test_a_long_comment_is_folded_and_never_shortened(built):
    _, api = built
    body = get(api, f"/v1/sections/{S1}/comments")
    long = "Første ledd. " + "Direktoratet mener dette. " * 120 + "Siste setning."
    body["data"][0]["comment"] = long
    shown = render("commentsBlock", body)
    [fold] = [d for d in find(shown, "details") if not text(find(d, "summary")[0]).startswith(("Les ", "Kilde, "))]   # not the folds of "Les dette først" and of the source
    assert text(find(fold, "summary")[0]) == f"Vis hele kommentaren ({len(long):,} tegn)".replace(",", "\u00a0")
    assert [d["children"] for d in find(fold, "div") if d["attrs"].get("class") == "text"] == [[long]]


@needs_node
def test_the_laws_page_counts_its_commented_sections_and_links_each(built):
    _, api = built
    shown = render("commentedSections", get(api, f"/v1/documents/{LAW}/comments"))
    words = text(shown)
    assert "Paragrafer med Helsedirektoratets kommentar (1)" in words and "1 paragraf i dokumentet har en kommentar fra Helsedirektoratet" in words
    assert [a["attrs"]["href"] for a in find(shown, "a")] == ["#section/" + S1.replace(":", "%3A")]
    assert "Direktoratets tolkning" in words and "Kilde: Helsedirektoratet." in words and "Lisens:" not in words


def test_the_views_ask_for_the_comments_and_show_nothing_without_them():
    page = portal_page(ROOT / "site" / "portal")
    assert 'api("/sections/" + enc(id) + "/comments").catch(notThere)' in page and "commented ? commentsBlock(commented) : null" in page
    assert 'api("/documents/" + enc(id) + "/comments").catch(notThere)' in page and "commented ? commentedSections(commented) : null" in page
    assert "const commented = comments && comments.data.length ? comments : null;" in page   # an empty list shows nothing


# --- a service type's page (issue #278) --------------------------------------------------------------------------

READ = "Helsedirektoratets kommentarer fra rundskriv «med kommentarer» står på siden til hver paragraf som har en. Andre rundskriv og veiledere er ikke lest inn."


@needs_node
@pytest.mark.parametrize("fixture, expected, absent", [
    ("built", READ, "De er ikke lest inn ennå"),
    ("without", "Rundskriv og veiledere er ikke lest inn.", "Helsedirektoratets kommentarer"),
])
def test_a_service_types_page_says_which_rundskriv_the_build_has_read(request, fixture, expected, absent):
    folder, api = request.getfixturevalue(fixture)
    answers, _ = run_reader(folder, [(f"/sections/{S1}/comments", {})])   # what the page is given on this build
    bases = [{"document_id": LAW, "document_title": "Prøveloven", "document_short_title": None}]
    shown = render("typeNotIncluded", {"__args": [bases, False, answers[0].get("body")]})
    words = text(shown)
    assert words.startswith("Ikke med: resten av loven (se hele Prøveloven)") and words.endswith(expected) and absent not in words
    assert [a["attrs"]["href"] for a in find(shown, "a")] == ["#document/" + LAW.replace(":", "%3A")]


def test_a_service_types_page_asks_the_build_for_its_comments():
    page = portal_page(ROOT / "site" / "portal")
    view = page[page.index("async function serviceTypeView(id) {"):page.index("async function catalogueView() {")]
    assert 'api("/sections/" + enc(b.section_id) + "/comments").catch(notThere)' in view
    assert "typeNotIncluded(read.map(r => r.basis), (t.chapters || []).length, read.map(r => r.comments).find(Boolean))" in view
