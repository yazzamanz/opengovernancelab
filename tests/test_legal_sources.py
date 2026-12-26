"""Decisions of Høyesterett and committees' recommendations under the sections they are about: the step, the routes, the
export and the page (issues #153 and #151). No network; what is in the records is made up."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import legalsources
from ogl_publish.store import load

from test_portal_reader import ROOT, run_reader
from test_publish import AMENDING, LAW, S1, S2, STORTINGET, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

WHEN = {"provenance": {"retrieved_at": "2026-12-22T10:00:00Z"}}
PAGE = "https://www.domstol.no/no/hoyesterett/avgjorelser/avgjorelser-2026/hoyesterett---sivil/"
INNST = "https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Innstillinger/Stortinget/2019-2020/inns-201920-302l/"


def ruling(number: str, day: str, area: str | None, summary: str = "Saken gjelder om kommunen kunne kreve betaling.", **more) -> dict:
    passages = [{"heading": "area", "anchor": None, "text": area}] if area else []
    passages += [{"heading": "summary", "anchor": None, "text": summary}] if "§" in summary else []
    return {"id": f"domstol:{number}", "number": number, "kind": "Dom", "published": day, "document_title": f"Avgjørelse om {number}", "page_url": PAGE + number.lower() + "/", "area": area,
            "key_paragraphs": "41–42", "summary": [summary], "paragraphs_dropped": 0, "passages": passages, **WHEN, **more}


RULINGS = [ruling("HR-2026-1-A", "2026-03-01", "Forvaltningsrett. Prøveloven § 1", "Etter prøveloven § 1 og prøveloven § 2 kunne kommunen kreve betaling."),
           ruling("HR-2022-2-A", "2022-03-01", None, "Høyesterett viste til prøveloven § 1 da kravet ble avvist."),
           ruling("HR-2023-3-A", "2023-03-01", "Sivilprosess")]
PASSAGES = [{"heading": "Komiteens merknader", "text": "Komiteen viser til prøveloven § 1 og støtter forslaget."},
            {"heading": "Sammendrag", "text": "Departementet foreslår at § 1 skal gjelde for alle."},
            {"heading": "Sammendrag", "text": "Prøveloven § 2 er ikke endret av dette, men nevnes her."},
            {"heading": "Sammendrag", "text": "Etter forvaltningsloven § 1 gjelder noe annet for andre."}]
RECOMMENDATIONS = [{"publication_id": "inns-201920-302l", "kind": "innst", "number": 302, "session": "2019-2020", "page_url": INNST, "passages": [{**p, "anchor": None} for p in PASSAGES], **WHEN}]


def built_with(tmp_path: Path, rulings=RULINGS, recommendations=RECOMMENDATIONS):
    build = make_build(tmp_path)
    for name, records in ((legalsources.RULINGS, rulings), (legalsources.RECOMMENDATIONS, recommendations)):
        path = tmp_path / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8")
        credit = STORTINGET if name == legalsources.RECOMMENDATIONS else dict(source="domstol", licence=None, licence_verified=False, reuse_basis=legalsources.REUSE_BASIS[name], attribution="Kilde: Høyesterett, domstol.no.")
        build.input_sha256[name] = legalsources.records_sha256(path)
        build.inputs.append(Input(name=name, path=str(path), **credit, retrieved_at="2026-12-22", content_sha256=legalsources.records_sha256(path), sha256_covers=legalsources.COVERS))
    legalsources.run(build, {})
    return build


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(legalsources, "FEWEST", dict.fromkeys(legalsources.INPUTS, 1))   # the bounds are for the sources whole


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> tuple[Path, Api]:
    tmp, bounds = tmp_path_factory.mktemp("legal"), legalsources.FEWEST
    legalsources.FEWEST = dict.fromkeys(legalsources.INPUTS, 1)
    try:
        build = built_with(tmp)
    finally:
        legalsources.FEWEST = bounds
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


# --- the step ----------------------------------------------------------------------------------------------------


def test_a_decision_stands_under_each_section_it_names_with_where_it_is_named(tmp_path):
    build = built_with(tmp_path)
    rows = {(r["number"], r["section_id"]): r for r in build.rows("court_decision_section")}
    assert {k: r["link_basis"] for k, r in rows.items()} == {("HR-2026-1-A", S1): "court_lists_it", ("HR-2026-1-A", S2): "named_in_the_summary", ("HR-2022-2-A", S1): "named_in_the_summary"}
    assert all((r["link_class"], r["review_status"]) == ("suggested", "unreviewed") for r in rows.values()) and failed(build) == []
    notes = build.notes["court_decisions"]
    assert (notes["decisions"], notes["decisions_tied"], notes["rows"]) == (3, 2, 3) and "before 1 November 2021" in notes["what_is_not_here"]


def test_a_paragraph_stands_only_under_a_section_the_act_made_or_changed(tmp_path):
    build = built_with(tmp_path)
    rows = build.rows("preparatory_remark")
    # the act changed § 1 and not § 2; § 1 of another law is not § 1 of this one
    assert [(r["section_id"], r["act_id"], r["place"], r["made_the_law"]) for r in rows] == [(S1, AMENDING, 1, False), (S1, AMENDING, 2, False)]
    assert rows[0]["passage"] == PASSAGES[0]["text"] and rows[0]["proposal"] == "Prop. 96 L (2019–2020)" and rows[0]["url"] == INNST and failed(build) == []


def test_a_paragraph_that_names_a_private_person_is_in_the_stored_copy_and_in_no_exported_file(tmp_path):
    """The forms of the places QA found in Stortinget's recommendations after #670, with made-up names."""
    member = {"heading": "Komiteens merknader", "text": "Komiteen, medlemmene fra Høyre, Kari Prøvesen, viser til prøveloven § 1.", "names_members_only": True}
    hidden = [{"heading": "Sammendrag", "text": "Prøveloven § 1 må leses i lys av artikkel 6, jf. saken Testesen mot Frankrike (1/98)."},
              {"heading": "Sammendrag", "text": "Prøveloven § 1 var tema i dom 1. juni 2012 i saken Testesen og andre mot Norge."},
              {"heading": "Dommen i Rt. 2007 s. 1 (Testesen-saken)", "text": "Departementet foreslår at prøveloven § 1 endres."},
              {"heading": "Sammendrag", "text": "Et høringssvar fra Per Testesen gjelder prøveloven § 1."},
              {"heading": "Sammendrag", "text": "Etter dommen i saken Kari Testesen mot Norge må prøveloven § 1 endres.", "names_members_only": True}]  # an old or wrong mark
    build = built_with(tmp_path, recommendations=[{**RECOMMENDATIONS[0], "passages": [*hidden, PASSAGES[0], member]}])
    assert (tmp_path / "storting_recommendations.jsonl").read_text("utf-8").count("Testesen") == 5
    assert [(r["passage"], r["place"]) for r in build.rows("preparatory_remark")] == [(PASSAGES[0]["text"], 6), (member["text"], 7)] and failed(build) == []
    assert build.notes["preparatory_works"]["paragraphs_held_back_for_a_name"] == 5
    export(load(build.write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist")
    files = [f.read_text("utf-8") for f in (tmp_path / "dist").rglob("*") if f.suffix in (".json", ".jsonl", ".html", ".js", ".xml", ".csv")]
    assert any("Kari Prøvesen" in f for f in files) and not any("Testesen" in f for f in files)


@pytest.mark.parametrize("record, check", [
    (ruling("HR-2021-1-A", "2021-10-31", "Prøveloven § 1"), "court decisions: every decision is from the time when the court removes private names from all it publishes"),
    (ruling("HR-2026-1-A", "2026-01-01", "Prøveloven § 1", page_url="https://lovdata.no/x"), "court decisions: every address is the court's own page"),
    (ruling("HR-2026-1-A", "2026-01-01", "Prøveloven § 1", "Dommere: Testesen, Prøvesen og en til."), "court decisions: no line about parties, counsel or judges is in the text")])
def test_a_record_that_should_not_be_there_stops_the_build(tmp_path, record, check):
    assert failed(built_with(tmp_path, rulings=[record])) == [check]


def test_too_few_records_stop_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(legalsources, "FEWEST", dict.fromkeys(legalsources.INPUTS, 100))
    assert failed(built_with(tmp_path)) == ["court decisions: the court's list was read", "preparatory works: the recommendations were read"]


# --- the routes and the export -----------------------------------------------------------------------------------


def test_the_routes_give_the_newest_first_and_say_what_is_not_here(site):
    _, api = site
    body = get(api, f"/v1/sections/{S1}/court-decisions")
    assert [r["number"] for r in body["data"]] == ["HR-2026-1-A", "HR-2022-2-A"] and body["statements"]["review_status"] == "unreviewed"
    assert body["provenance"][0]["source"] == "domstol" and body["provenance"][0]["licence_verified"] is False
    assert "courts of appeal" in body["caveats"][0] and "lagmannsrettene" in body["caveats_nb"][0]
    body = get(api, f"/v1/sections/{S1}/preparatory-works")
    assert [r["place"] for r in body["data"]] == [1, 2] and "bill-remarks" in body["caveats"][0] and "lovforslag" in body["caveats_nb"][0]
    assert get(api, f"/v1/sections/{S2}/preparatory-works")["data"] == []


def test_a_build_without_them_answers_404(tmp_path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    for route in ("court-decisions", "preparatory-works"):
        assert api.answer("GET", f"/v1/sections/{S1}/{route}", "")[0] == 404
    export(next((tmp_path / "served").glob("*.sqlite")), tmp_path / "dist")
    assert json.loads((tmp_path / "dist" / "data" / "build.json").read_text("utf-8"))["legal_sources"] == [] and not (tmp_path / "dist" / "data" / "legal_sources").exists()


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(site):
    folder, api = site
    requests = [(f"/sections/{s}/{route}", {}) for s in (S1, S2) for route in ("court-decisions", "preparatory-works")]
    answers, outside = run_reader(folder, requests)
    assert outside == []
    for (route, _), answer in zip(requests, answers, strict=True):
        theirs = get(api, "/v1" + route)
        assert answer["ok"], answer
        assert {k: answer["body"][k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")} == {k: theirs[k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")}


def test_a_paragraph_and_an_act_are_in_the_file_once(site):
    kept = json.loads((site[0] / "data" / "legal_sources" / "law-2001-01-01-1.json").read_text("utf-8"))["preparatory_works"]
    assert len(kept["acts"]) == 1 and len(kept["passages"]) == 2 and [len(r) for r in kept["sections"][S1]] == [3, 3]


# --- the page ----------------------------------------------------------------------------------------------------


@needs_node
def test_the_page_shows_the_courts_words_with_a_link_and_the_mark(site):
    said = render("rulingsBlock", get(site[1], f"/v1/sections/{S1}/court-decisions"))
    words = text(said)
    assert "Avgjørelser fra Høyesterett som nevner paragrafen (2)" in words and "Ikke validert" in words and "ingen fra lavere domstoler" in words
    assert "Høyesterett fører opp «Prøveloven § 1»" in words and "Dom HR-2026-1-A · 1.3.2026" in words and "Nøkkelavsnitt, sier domstolen: 41–42" in words
    assert [a["attrs"]["href"] for a in find(said, "a")][0] == PAGE + "hr-2026-1-a/" and "utelatt" not in words


@needs_node
def test_the_page_says_how_many_paragraphs_of_the_summary_are_left_out(site):
    body = get(site[1], f"/v1/sections/{S1}/court-decisions")
    for left_out, said in ((1, "Ett avsnitt er utelatt"), (3, "3 avsnitt er utelatt")):
        shown = render("rulingsBlock", {**body, "data": [{**body["data"][0], "paragraphs_left_out": left_out}]})
        assert said in text(shown) and "Høyesteretts sammendrag (ikke helt)" in text(shown)
        assert [a["attrs"]["href"] for a in find(shown, "a")] == [PAGE + "hr-2026-1-a/"] * 2, "and links to the whole of it"


@needs_node
def test_the_page_shows_the_committees_paragraphs_under_their_act(site):
    said = render("remarksBlock", get(site[1], f"/v1/sections/{S1}/preparatory-works"))
    words = text(said)
    assert "Forarbeider: avsnitt i innstillinger fra Stortinget som nevner paragrafen (2)" in words and "Ikke validert" in words and PASSAGES[0]["text"] in words
    assert "bygger på Prop. 96 L (2019–2020)" in words and "endret paragrafen" in words and "Kilde: Stortinget" in words and "Lovtidend" not in words.split("Lov om endringer")[0]
    assert INNST in [a["attrs"]["href"] for a in find(said, "a")]


def test_the_section_page_asks_for_both_and_sets_them_after_the_guidance():
    page = portal_page(ROOT / "site" / "portal")
    assert page.index("commented ? commentsBlock(commented)") < page.index("rulingsBlock(rulings)") < page.index("remarksBlock(remarks, bills)")
    assert '["domstol", "Høyesterett"' in page
    assert '"circular-requirements", "bill-remarks"].map(of => api("/sections/" + enc(id) + "/" + of).catch(notThere)' in page   # a request that failed is never "not there" (issue #449)
    # Both are named in the overview at the top of the page, which leads down to them, and the page no longer says that they are not there.
    around = page[page.index("  const around = ["):page.index("  const jumpTo = ")]
    for target in ("liste-dommer", "liste-forarbeider"):
        assert 'target: "' + target + '", mark: notReviewed' in around and page.count('id: "' + target + '", tabindex: "-1"') == 1
    assert 'rulings && (remarks || bills) ? "" : ' in page
