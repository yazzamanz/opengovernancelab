"""The services beside a section (the owner, 22 Dec 2026): through its chapter or the whole document, said to be so, marked
as a model's unreviewed draft, and with SSB's figures never put as the section's own. No network."""

from __future__ import annotations

import copy
import shutil
from pathlib import Path

import pytest

from ogl_ontology.services import check_chapter_ties, load_chapter_ties, load_draft
from ogl_publish.steps.services import section_ties
from test_publish import R1, S1, S2, TYPE, get
from test_rundskriv_comments_portal import built, find, render, text  # noqa: F401  (built is a fixture)

EXPLORER = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "explorer.js").read_text("utf-8")
SECTION = EXPLORER[EXPLORER.index("async function section(id)"):EXPLORER.index("async function documentView(")]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
A, B, C = "service_type:a", "service_type:b", "service_type:c"
DOC, OUTER, INNER = "law:2020-01-01-1", "chapter:2020-01-01-1:kapittel-1", "chapter:2020-01-01-1:kapittel-1-2"
MARKS = {"generated_by": "a model (a-model-1)", "drafted": "2026-12-22", "link_class": "curated", "review_status": "unreviewed"}


def ties_of(*ties: dict) -> dict:
    return {**MARKS, "documents": {DOC: {"title": "Lov", "ties": list(ties)}}}


CHAPTERS = [{"id": OUTER, "title": "Ytre", "parent_chapter_id": None}, {"id": INNER, "title": "Indre", "parent_chapter_id": OUTER}]
SECTIONS = [{"id": f"section:{n}", "document_id": DOC, "chapter_id": chapter, "number": n} for n, chapter in (("1", None), ("2", OUTER), ("3", INNER), ("4", INNER))]


def test_the_nearest_place_that_is_tied_gives_the_services_and_says_which_place_it_was():
    rows, gone = section_ties(ties_of({"service_types": [A]}, {"chapter": INNER, "chapter_title": "Indre", "service_types": [B]},
                                      {"chapter": INNER, "chapter_title": "Indre", "sections": ["4"], "service_types": [C]}), SECTIONS, CHAPTERS, {A, B, C}, set())
    assert [(r["section_id"], r["service_type_id"], r["via"], r["chapter_title"]) for r in rows] == [
        ("section:1", A, "document", None), ("section:2", A, "document", None), ("section:3", B, "chapter", "Indre"), ("section:4", C, "named", "Indre")]
    assert gone == [] and all((r["review_status"], r["generated_by"]) == ("unreviewed", MARKS["generated_by"]) for r in rows)


def test_a_chapter_with_another_title_than_the_one_that_was_read_gives_nothing_and_is_named():
    rows, gone = section_ties(ties_of({"chapter": INNER, "chapter_title": "Et annet navn", "service_types": [B]}), SECTIONS, CHAPTERS, {B}, set())
    assert rows == [] and gone == [INNER]


def test_a_section_the_service_is_read_from_itself_has_no_second_tie_to_it():
    rows, _ = section_ties(ties_of({"service_types": [A, B]}), SECTIONS[:1], CHAPTERS, {A, B}, {("section:1", A)})
    assert [r["service_type_id"] for r in rows] == [B]


def test_the_committed_ties_name_known_services_and_broken_ones_are_refused():
    ties, draft = load_chapter_ties(), load_draft()
    check_chapter_ties(ties, draft)
    assert "claude-opus-5-6" in ties["generated_by"] and ties["review_status"] == "unreviewed"
    document = next(iter(ties["documents"]))
    for change in ({"review_status": "accepted"}, {"generated_by": ""}, {"documents": {document: {"title": "x", "ties": [{"service_types": ["service_type:finnes-ikke"]}]}}},
                   {"documents": {document: {"title": "x", "ties": [{"service_types": []}]}}}):
        with pytest.raises(ValueError):
            check_chapter_ties({**copy.deepcopy(ties), **change}, draft)


def test_the_route_gives_the_sections_own_services_first_and_says_why_each_is_there(built):  # noqa: F811
    _, api = built
    regulation = get(api, f"/v1/sections/{R1}/services")
    (row,) = [r for r in regulation["data"] if r["service_type_id"] == TYPE]
    assert (row["via"], row["roles"], row["generated_by"], row["drafted"]) == ("document", [], "a model (a-model-1)", "2026-12-22")
    assert row["service"]["review_status"] == "unreviewed" and row["service"]["registered_services"]
    own = get(api, f"/v1/sections/{S1}/services")["data"] + get(api, f"/v1/sections/{S2}/services")["data"]
    assert own and all(r["via"] == "section" and r["roles"] and r["generated_by"] is None for r in own)
    assert any("never the cost" in c for c in regulation["caveats"]) and len(regulation["caveats"]) == len(regulation["caveats_nb"])
    assert api.answer("GET", "/v1/sections/section:finnes-ikke/services", "")[0] == 404


SERVICE = {"label": "Læreplass", "level": "fylkeskommune", "recipients": "Ungdom", "registered_services": [{"id": "service:altinn:x", "title": "Søk læreplass", "authority_name": "Prøve kommune", "catalogue_page": "https://data.norge.no/nb/services/x"}],
           "spending": [{"code": "570", "label": "Fagopplæring i arbeidslivet", "year": "2025", "net": 5067321, "gross": 6217023, "level": "fylkeskommune", "ssb_table": "12368"}], "users": []}
TIE = {"service_type_id": "service_type:laereplass", "via": "chapter", "roles": [], "chapter_title": "Fag- og yrkesopplæring", "generated_by": "Claude Opus 5.6 (claude-opus-5-6)", "drafted": "2026-12-22", "service": SERVICE}
FOUND = {"data": [TIE], "caveats": []}


@needs_node
def test_the_page_marks_the_tie_and_gives_the_chapter_as_the_reason():
    block = render('(a => sectionServicesBlock(a, { kind: "regulation" }))', FOUND)
    said = text(block)
    assert "Ikke validert" in said and "er foreslått av KI (Claude Opus 5.6, 22.12.2026) ut fra overskriftene." in said and "KI-økt" not in said
    assert "Fordi kapitlet «Fag- og yrkesopplæring» er lest som regler om tjenesten." in said and "Lest ut av paragrafen selv" not in said
    assert {"#service-type/service_type%3Alaereplass", "https://data.norge.no/nb/services/x"} <= {a["attrs"]["href"].replace(":laere", "%3Alaere") for a in find(block, "a")}


@needs_node
def test_the_cost_is_said_to_be_for_the_whole_function_with_its_source_and_missing_users_are_not_zero():
    block = render("(a => sectionCostBlock(sectionFigures(a, null)))", FOUND)
    said = text(block)
    assert "Tallene er ikke for denne paragrafen." in said and "5,1 mrd. kr netto brukte fylkeskommunene i 2025" in said
    assert "Antall brukere er ikke lest inn" in said and "0 brukere" not in said
    assert "https://www.ssb.no/statbank/table/12368" in [a["attrs"]["href"] for a in find(block, "a")]


@needs_node
def test_a_figure_the_sections_own_service_area_shows_is_not_shown_twice():
    areas = {"data": [{"cost_lines": [{"id": "cost:1", "functions": ["570"]}]}]}
    assert render("(a => sectionCostBlock(sectionFigures(a.found, a.areas)) || document.createElement('nothing'))", {"found": FOUND, "areas": areas})["tag"] == "nothing"


def test_the_page_names_what_it_did_not_find_in_one_line_and_shows_no_row_of_zero():
    assert "around.filter(a => a.n).map(" in SECTION and '"Vi fant ikke " + listed(notFound)' in SECTION and "Det kan likevel finnes." in SECTION
    for empty in ('list("hjemmel", hjemmel, "")', 'list("henviser", henviser, "")', 'list("ut", ut, "")'):
        assert ".length ? " + empty in SECTION


def test_the_overview_says_beside_the_amount_that_it_is_not_the_sections_and_names_no_kind_whose_answer_failed():
    assert '", for hele landet og ikke for paragrafen"' in SECTION
    assert "none: onSection && onDocument && !wholeForms ?" in SECTION      # both answers on forms are needed before none is said to be found
    assert "gitt med hjemmel i paragrafen" in SECTION


def test_the_static_reader_never_tells_a_lost_file_as_a_build_without_services():
    """Issue #449: only a 404 says that the build has no services beside a section. `missing` lets a failed request through."""
    reader = (Path(__file__).resolve().parents[1] / "site" / "portal" / "reader.js").read_text("utf-8")
    assert 'file("section_services.json").catch(missing("' in reader
