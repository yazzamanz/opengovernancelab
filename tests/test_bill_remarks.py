"""What the ministry wrote of a section in the government's bill: the step, the route, the export and the page (issue #574).
No network; what is in the records is made up."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import billremarks, legalsources
from ogl_publish.store import load

from test_portal_reader import ROOT, run_reader
from test_publish import AMENDING, LAW, S1, S2, get, make_build
from test_rundskriv_comments_portal import find, needs_node, render, text

KUDOS = "https://kudos.dfo.no/dokument/00000000-0000-4000-8000-000000000001"
CHAPTER = "7 Merknader til de enkelte bestemmelsene"


def said(heading: str, words: str = "Paragrafen gir kommunen en plikt.", under=(CHAPTER, "7.1 Endringer i prøveloven"), left_out: int = 0) -> dict:
    return {"heading": heading, "under": list(under), "page": 26, "text": words, "paragraphs_left_out": left_out}


def bill(*passages: dict, proposed=(), **more) -> dict:
    return {"id": "kudos:00000000-0000-4000-8000-000000000001", "series": "prop", "number": 96, "letters": "L", "session": "2019-2020", "document_title": "Prop. 96 L (2019–2020)",
            "ministry": "Prøvedepartementet", "page_url": KUDOS, "document_url": KUDOS + "/filer/00000000-0000-4000-8000-000000000002.pdf", "publisher_url": "https://www.regjeringen.no/no/dokumenter/x/",
            "proposed": [list(p) for p in proposed], "passages": list(passages), "provenance": {"retrieved_at": "2026-12-24T10:00:00Z"}, **more}


BILL = bill(said("Til § 1 første ledd", "Første ledd gir kommunen en plikt.\n\nDet er nytt.", left_out=1), said("Til § 2", "Dette er ikke endret av loven."),
            said("Til § 1", "Dette gjelder en annen lov.", under=(CHAPTER, "7.2 Endringer i forvaltningsloven")), said("Til § 1", ""))


def built_with(tmp_path: Path, *records: dict):
    build = make_build(tmp_path)
    path = tmp_path / "bill_remarks.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8")
    build.input_sha256[billremarks.BILLS] = legalsources.records_sha256(path)
    build.inputs.append(Input(name=billremarks.BILLS, path=str(path), source="kudos", licence=None, licence_verified=False, reuse_basis=billremarks.REUSE_BASIS,
                              attribution="Kilde: regjeringens lovproposisjoner, lest i Kudos (DFØ).", retrieved_at="2026-12-24", content_sha256=legalsources.records_sha256(path), sha256_covers=billremarks.COVERS))
    billremarks.run(build, {})
    return build


@pytest.fixture(autouse=True)
def few(monkeypatch):
    monkeypatch.setattr(billremarks, "FEWEST", 1)   # the bound is for the source whole


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> tuple[Path, Api]:
    tmp, bound = tmp_path_factory.mktemp("bills"), billremarks.FEWEST
    billremarks.FEWEST = 1
    try:
        build = built_with(tmp, BILL)
    finally:
        billremarks.FEWEST = bound
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def failed(build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def tied(build) -> list[tuple[str, str]]:
    return [(r["section_id"], r["heading"]) for r in build.rows("bill_remark")]


# --- the step ------------------------------------------------------------------------------------------------------------


def test_a_remark_stands_only_under_a_section_of_the_law_its_headings_name_that_the_act_changed(tmp_path):
    build = built_with(tmp_path, BILL)
    row, = build.rows("bill_remark")
    assert (row["section_id"], row["act_id"], row["made_the_law"], row["bill"], row["law_named"]) == (S1, AMENDING, False, "Prop. 96 L (2019–2020)", "in_a_heading_above")
    assert row["remark"] == "Første ledd gir kommunen en plikt.\n\nDet er nytt." and row["paragraphs_left_out"] == 1 and row["page"] == 26 and failed(build) == []
    not_tied = build.notes["bill_remarks"]["places_not_tied"]
    assert not_tied["act_did_not_make_or_change_it"] == 1 and not_tied["heading_names_a_law_the_act_did_not_change"] == 1 and not_tied["no_text_under_the_heading"] == 1


def test_a_paragraph_that_names_a_private_party_is_held_back_in_the_build_too(tmp_path):
    build = built_with(tmp_path, bill(said("Til § 1", "Første ledd er nytt.\n\nJf. sak C-1/02 Testesen.\n\nJf. sak C-2/02 Henkel.")))
    row, = build.rows("bill_remark")
    assert row["remark"] == "Første ledd er nytt.\n\nJf. sak C-2/02 Henkel." and row["paragraphs_left_out"] == 1


@pytest.mark.parametrize("remark, how", [
    (said("Til prøveloven ny § 1", under=(CHAPTER,)), "in_the_heading"),
    (said("Til § 1", under=("Endringer i forvaltningsloven og prøveloven", CHAPTER, "Til endringene i prøveloven")), "in_a_heading_above")])   # the bill's own title over the chapter names one law of many
def test_how_the_law_is_known(tmp_path, remark, how):
    assert [r["law_named"] for r in built_with(tmp_path, bill(remark)).rows("bill_remark")] == [how]


@pytest.mark.parametrize("heading", ["Til § 1 som blir § 3", "Til opphevelsen av § 1", "Til nåværende § 1", "Til § 7 og § 8"])
def test_a_number_that_is_gone_or_was_never_there_ties_nothing(tmp_path, heading):
    assert tied(built_with(tmp_path, bill(said(heading)))) == []


def test_a_bill_that_was_not_read_gives_nothing_and_a_wrong_address_or_an_empty_list_stops_the_build(tmp_path):
    left_out = {**bill(), "left_out": "the file gives no text"}
    assert failed(built_with(tmp_path / "a", left_out)) == ["bills: they were read"]
    assert failed(built_with(tmp_path / "b", {**BILL, "page_url": "https://www.regjeringen.no/x"})) == ["bills: every address is the bill's page at Kudos"]


def test_the_build_notes_count_the_bills_without_a_remark_by_why(tmp_path):
    other = "kudos:00000000-0000-4000-8000-00000000000"
    build = built_with(tmp_path, BILL, {**bill(), "id": other + "3", "number": 97, "headings_elsewhere": 2},
                       {**bill(), "id": other + "4", "number": 98}, {**bill(), "id": other + "5", "number": 99, "left_out": "the file gives no text"})
    notes = build.notes["bill_remarks"]
    assert notes["bills_without_remarks"] == {"file_not_read": 1, "no_section_headings": 1, "section_headings_elsewhere": 1}
    assert notes["bills_with_remarks"] + sum(notes["bills_without_remarks"].values()) == 4


def test_a_supplement_is_not_the_bill_it_adds_to():
    """Lovdata names both behind one act of 2013: "Prop.1 LS (2013–2014) og Prop.1 LS Tillegg 1 (2013–2014)"."""
    def named(text): return {"kind": "prop", "session": "2013-2014", "text": text}
    assert billremarks.key_of(named("Prop.1 LS (2013–2014)")) == ("prop", 1, "2013") and billremarks.key_of(named("Prop.1 LS Tillegg 1 (2013–2014)")) is None


# --- sections that Stortinget moved --------------------------------------------------------------------------------------

LAW_NOW = {"1": "§ 1 Formål", "2": "§ 2 Virkeområde", "3": "§ 3 Klage på vedtak", "4": "§ 4 Overskridelse av representasjonsretten", "5": "§ 5 Straff"}


def number(heading: str, asked: str, proposed=(), new: bool = True, under=()) -> tuple[str | None, str]:
    return billremarks._Titles({"proposed": proposed}, LAW_NOW, new).number({"heading": heading, "under": list(under)}, asked)


def test_a_remark_follows_its_section_to_a_new_number_when_the_title_shows_it():
    assert number("Til § 4 Klage på vedtak", "4") == ("3", "") and number("Merknad til § 4", "4", under=["§ 4 Klage på vedtak"]) == ("3", "")
    assert number("Til § 4", "4", [["4", "Klage på vedtak"]]) == ("3", ""), "the proposed law gives the title where the heading does not"
    assert number("Til § 4 Klage på vedtak", "4", new=False) == (None, "title_is_another"), "in a law that is only changed it is not followed"


def test_a_law_that_was_renumbered_needs_a_title_to_tie_by():
    moved = [["4", "Klage på vedtak"]]
    assert number("Til § 5", "5", moved) == (None, "law_was_renumbered") and number("Til § 5", "5") == ("5", "")
    assert number("Til § 5 Straff", "5", moved) == ("5", "")


@pytest.mark.parametrize("title, fits", [("Klage på vedtaket", True), ("Klageadgang ved vedtak", True), ("Krav til behandlingsgrunnlag", False), ("(klage)", True), ("første ledd nytt punktum", True)])
def test_a_title_that_was_edited_is_the_same_and_one_that_speaks_of_something_else_is_not(title, fits):
    assert (number(f"Til § 3 {title}", "3")[0] == "3") is fits


# --- the route, the export and the page ----------------------------------------------------------------------------------


def test_the_route_says_that_it_is_a_proposal_and_where_it_was_read(site):
    body = get(site[1], f"/v1/sections/{S1}/bill-remarks")
    assert [r["heading"] for r in body["data"]] == ["Til § 1 første ledd"] and body["statements"]["review_status"] == "unreviewed"
    assert body["provenance"][0]["source"] == "kudos" and body["provenance"][0]["licence_verified"] is False
    assert "proposal and not the law" in body["caveats"][0] and "ikke loven" in body["caveats_nb"][0] and "ikke loven" in body["caveats_nb_short"][0]
    assert get(site[1], f"/v1/sections/{S2}/bill-remarks")["data"] == []


def test_a_build_without_bills_answers_404(tmp_path):
    api = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served"))
    assert api.answer("GET", f"/v1/sections/{S1}/bill-remarks", "")[0] == 404


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(site):
    folder, api = site
    requests = [(f"/sections/{s}/bill-remarks", {}) for s in (S1, S2)]
    answers, outside = run_reader(folder, requests)
    assert outside == []
    for (route, _), answer in zip(requests, answers, strict=True):
        theirs = get(api, "/v1" + route)
        assert answer["ok"], answer
        assert {k: answer["body"][k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")} == {k: theirs[k] for k in ("data", "caveats", "caveats_nb", "caveats_nb_short", "provenance", "statements")}


def test_the_remarks_have_a_file_of_their_own(site):
    name = LAW.replace(":", "-") + ".json"
    kept = json.loads((site[0] / "data" / "bill_remarks" / name).read_text("utf-8"))["bill_remarks"]
    assert len(kept["bills"]) == 1 and len(kept["remarks"]) == 1 and list(kept["sections"]) == [S1]
    assert not (site[0] / "data" / "legal_sources" / name).exists()


@needs_node
def test_the_page_says_that_it_is_a_proposal_before_the_words_and_links_to_the_page_of_the_file(site):
    body = get(site[1], f"/v1/sections/{S1}/bill-remarks")
    shown = render("billsBlock", body)
    words = text(shown)
    assert words.index("Det er et forslag og ikke loven") < words.index("Første ledd gir kommunen en plikt.") and "Ikke validert" in words and "Hentet fra Kudos 24.12.2026." in words
    assert "Foreslått i Prop. 96 L (2019–2020) fra Prøvedepartementet" in words and "Ett avsnitt er utelatt" in words and "hadde nummer" not in words
    links = [a["attrs"]["href"] for a in find(shown, "a")]
    assert links == [KUDOS, "https://www.regjeringen.no/no/dokumenter/x/", KUDOS + "/filer/00000000-0000-4000-8000-000000000002.pdf#page=26"]
    moved = text(render("billsBlock", {**body, "data": [{**body["data"][0], "number_in_the_bill": "4", "section_changed_since": "2025-06-20"}]}))
    assert "Paragrafen hadde nummer 4 i forslaget" in moved and "endret etter dette, sist ved en lov av 20.6.2025" in moved


def test_the_section_page_sets_them_before_the_committees_words():
    page = portal_page(ROOT / "site" / "portal")
    assert page.index("rulingsBlock(rulings)") < page.index("billsBlock(bills)") < page.index("remarksBlock(remarks, bills)")
    assert 'target: "liste-lovforslag", mark: notReviewed' in page and page.count('id: "liste-lovforslag", tabindex: "-1"') == 1
