"""The services beside a section (the owner, 22 Dec 2026): through its chapter or the whole document, said to be so, marked
as a model's unreviewed draft, and with SSB's figures never put as the section's own. No network."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from ogl_ontology.services import read_drafts
from ogl_publish.api import NORWEGIAN, SECTION_SERVICE_FIGURES, SECTION_SERVICES_ARE, SECTION_SERVICES_READ, Api
from ogl_publish.build import Build, Input
from ogl_publish.steps.modeltext import drafts_of
from ogl_publish.steps import kostrafunctions, modeltext
from ogl_publish.steps.services import TIES_MARKED, section_ties, tie_faults
from ogl_publish.store import load
from test_publish import R1, S1, S2, TIES, TYPE, get, make_build
from test_rundskriv_comments_portal import built, find, render, text  # noqa: F401  (built is a fixture)

EXPLORER = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "explorer.js").read_text("utf-8")
SECTION = EXPLORER[EXPLORER.index("async function section(id)"):EXPLORER.index("async function documentView(")]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
A, B, C = "service_type:a", "service_type:b", "service_type:c"
DOC, OUTER, INNER = "law:2020-01-01-1", "chapter:2020-01-01-1:kapittel-1", "chapter:2020-01-01-1:kapittel-1-2"
MARKS = {"kind": "section_service_tie", "document_title": "Lov", "written_on": "2026-12-22", "generated_by": {"model": "a model", "version": "1"}, "review_status": "unreviewed"}
COMMITTED = Path(__file__).resolve().parents[1] / "core" / "publish" / "drafts" / "section_service_ties.jsonl"


def ties_of(*ties: dict) -> list[dict]:
    return [{**MARKS, "id": f"tie-{n}", "document_id": DOC, "chapter_id": None, "chapter_title": None, **tie} for n, tie in enumerate(ties)]


CHAPTERS = [{"id": OUTER, "title": "Ytre", "parent_chapter_id": None}, {"id": INNER, "title": "Indre", "parent_chapter_id": OUTER}]
SECTIONS = [{"id": f"section:{n}", "document_id": DOC, "chapter_id": chapter, "number": n} for n, chapter in (("1", None), ("2", OUTER), ("3", INNER), ("4", INNER))]


def test_the_nearest_place_that_is_tied_gives_the_services_and_says_which_place_it_was():
    rows, gone = section_ties(ties_of({"service_types": [A]}, {"chapter_id": INNER, "chapter_title": "Indre", "service_types": [B]},
                                      {"chapter_id": INNER, "chapter_title": "Indre", "sections": ["4"], "service_types": [C]}), SECTIONS, CHAPTERS, {A, B, C}, set())
    assert [(r["section_id"], r["service_type_id"], r["via"], r["chapter_title"]) for r in rows] == [
        ("section:1", A, "document", None), ("section:2", A, "document", None), ("section:3", B, "chapter", "Indre"), ("section:4", C, "named", "Indre")]
    assert gone == [] and all((r["review_status"], r["generated_by"]) == ("unreviewed", MARKS["generated_by"]) for r in rows)


def test_a_chapter_with_another_title_than_the_one_that_was_read_gives_nothing_and_is_named():
    rows, gone = section_ties(ties_of({"chapter_id": INNER, "chapter_title": "Et annet navn", "service_types": [B]}), SECTIONS, CHAPTERS, {B}, set())
    assert rows == [] and gone == [INNER]


def test_a_section_the_service_is_read_from_itself_has_no_second_tie_to_it():
    rows, _ = section_ties(ties_of({"service_types": [A, B]}), SECTIONS[:1], CHAPTERS, {A, B}, {("section:1", A)})
    assert [r["service_type_id"] for r in rows] == [B]


def test_the_committed_ties_name_known_services_and_broken_lines_are_refused():
    lines, known = [json.loads(line) for line in COMMITTED.read_text("utf-8").splitlines()], {t["id"] for t in read_drafts(COMMITTED.with_name("service_types.jsonl"))["service_types"]}
    assert len(lines) > 200 and tie_faults(lines, known) == []
    assert {(r["generated_by"]["model"], r["generated_by"]["version"], r["review_status"]) for r in lines} == {("Claude Opus", "5.6", "unreviewed")}
    first = lines[0]
    for change in ({"review_status": "accepted"}, {"generated_by": {"model": "x"}}, {"written_on": "i går"}, {"service_types": ["service_type:finnes-ikke"]}, {"service_types": []},
                   {"chapter_title": None}, {"net": 5}, {"sections": []}):
        assert [name for name, _ in tie_faults([{**first, **change}], known)] == [first["id"]], change
    assert tie_faults([first, {**first, "id": "tie-again"}], known)   # one place, tied twice


def test_a_line_that_is_not_marked_stops_the_build(tmp_path):
    build = make_build(tmp_path, drafts=[{**TIES[0], "review_status": "accepted"}])
    assert "services: every tie a model proposed names its model and version, its day, known services and one place" in [c["check"] for c in build.checks if not c["passed"]]


def test_without_drafts_there_are_no_ties_and_the_answer_says_that_no_chapter_was_read(tmp_path):
    build = make_build(tmp_path, drafts=[])
    assert "section_service_tie" not in build.tables and all(c["passed"] for c in build.checks)
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    regulation, own = (get(api, f"/v1/sections/{s}/services") for s in (R1, S1))
    assert regulation["data"] == [] and regulation["page"] == {"through_chapters": False}
    assert own["data"] or get(api, f"/v1/sections/{S2}/services")["data"]
    assert not any("an AI model read the chapter" in c for c in regulation["caveats"]) and len(regulation["caveats"]) == len(regulation["caveats_nb"])
    assert SECTION.count("services && services.page.through_chapters") == 2   # neither services nor cost is said to be missing then


def test_the_ties_come_with_the_drafts_and_are_no_text_for_the_gate(tmp_path):
    (tmp_path / "drafts.jsonl").write_text('{"id": "a", "kind": "answer"}\n' + json.dumps(TIES[0]) + "\n", "utf-8")
    build = Build([Input(name=modeltext.INPUT, path=str(tmp_path / "drafts.jsonl"), source="d", licence="Apache-2.0", licence_verified=False, attribution="x")])
    assert drafts_of(build, "section_service_tie") == TIES and [d["id"] for d in drafts_of(build)] == ["a"]


def test_the_route_gives_the_sections_own_services_first_and_says_why_each_is_there(built):  # noqa: F811
    _, api = built
    regulation = get(api, f"/v1/sections/{R1}/services")
    (row,) = [r for r in regulation["data"] if r["service_type_id"] == TYPE]
    assert (row["via"], row["roles"], row["generated_by"], row["drafted"]) == ("document", [], {"model": "a model", "version": "1"}, "2026-12-22")
    assert regulation["page"] == {"through_chapters": True}
    assert row["service"]["review_status"] == "unreviewed" and row["service"]["registered_services"]
    assert all(r["read_by"] == {"model": "testmodell", "version": "1"} and r["read_on"] == "2026-12-22" for r in row["service"]["registered_services"])   # issue #527
    own = get(api, f"/v1/sections/{S1}/services")["data"] + get(api, f"/v1/sections/{S2}/services")["data"]
    assert own and all(r["via"] == "section" and r["roles"] and r["generated_by"]["model"] and r["drafted"] for r in own)   # the model that wrote the service type's entry (issue #495)
    assert any("never the cost" in c for c in regulation["caveats"]) and len(regulation["caveats"]) == len(regulation["caveats_nb"])
    assert api.answer("GET", "/v1/sections/section:finnes-ikke/services", "")[0] == 404


SERVICE = {"label": "Læreplass", "level": "fylkeskommune", "recipients": "Ungdom", "registered_services": [{"id": "service:altinn:x", "title": "Søk læreplass", "authority_name": "Prøve kommune", "catalogue_page": "https://data.norge.no/nb/services/x",
                                                                                                                                     "read_by": {"model": "Prøvemodell", "version": "2"}, "read_on": "2026-12-23"}],
           "spending": [{"code": "570", "label": "Fagopplæring i arbeidslivet", "year": "2025", "net": 5067321, "gross": 6217023, "level": "fylkeskommune", "ssb_table": "12368"}], "users": []}
TIE = {"service_type_id": "service_type:laereplass", "via": "chapter", "roles": [], "chapter_title": "Fag- og yrkesopplæring", "generated_by": {"model": "Claude Opus", "version": "5.6"}, "drafted": "2026-12-22", "service": SERVICE}
FOUND = {"data": [TIE], "caveats": []}


@needs_node
def test_the_page_marks_the_tie_and_gives_the_chapter_as_the_reason():
    block = render('(a => sectionServicesBlock(a, { kind: "regulation" }))', FOUND)
    said = text(block)
    assert "Ikke validert" in said and "er foreslått av KI (Claude Opus 5.6, 22.12.2026) ut fra overskriftene." in said and "KI-økt" not in said
    assert "KI (Prøvemodell 2, 23.12.2026) har koblet dem til tjenestene over." in said   # another choice than the tie above it, perhaps another model's (issue #527)
    assert "KI mener at kapitlet «Fag- og yrkesopplæring» handler om tjenesten." in said and "ut fra teksten i den" not in said
    assert {"#service-type/service_type%3Alaereplass", "https://data.norge.no/nb/services/x"} <= {a["attrs"]["href"].replace(":laere", "%3Alaere") for a in find(block, "a")}


@needs_node
def test_the_cost_is_said_to_be_for_the_whole_function_with_its_source_and_missing_users_are_not_zero():
    block = render("(a => sectionCostBlock(sectionFigures(a, null)))", FOUND)
    said = text(block)
    assert "Tallene er ikke for denne paragrafen." in said and "5,1 mrd. kr netto brukte fylkeskommunene i 2025" in said
    assert "Vi har ikke tall for antall brukere" in said and "0 brukere" not in said
    assert "https://www.ssb.no/statbank/table/12368" in [a["attrs"]["href"] for a in find(block, "a")]


@needs_node
def test_a_count_of_the_service_stands_with_ssbs_own_name_and_the_mark_is_on_the_tie():
    count = {"id": "ssb:count:laerlinger", "count": 49337, "words": "lærlinger", "contents_label": "Lærlinger (antall)", "ssb_table": "12609", "year": "2025", "generated_by": {"model": "Claude Opus", "version": "5.6"}, "drafted": "2026-12-22"}
    block = render("(a => sectionCostBlock(sectionFigures(a, null)))", {"data": [{**TIE, "service": {**SERVICE, "counts": [count]}}]})
    said = text(block).replace("\u00a0", " ")
    part = {**count, "contents_label": "Brukarar av omsorgstenester", "part_label": "Støttekontakt"}
    assert "SSB kaller tallet «Brukarar av omsorgstenester», for «Støttekontakt»." in text(render("(a => sectionCostBlock(sectionFigures(a, null)))", {"data": [{**TIE, "service": {**SERVICE, "counts": [part]}}]}))
    assert "49 337 lærlinger (2025)." in said and "SSB kaller tallet «Lærlinger (antall)»." in said
    assert "At de hører til tjenestene over, er foreslått av KI (Claude Opus 5.6, 22.12.2026). " in said and "Ikke validert" in said and "ikke lest inn" not in said
    assert "https://www.ssb.no/statbank/table/12609" in [a["attrs"]["href"] for a in find(block, "a")]


@needs_node
def test_a_figure_the_sections_own_service_area_shows_is_not_shown_twice():
    areas = {"data": [{"cost_lines": [{"id": "cost:1", "functions": ["570"]}]}]}
    assert render("(a => sectionCostBlock(sectionFigures(a.found, a.areas)) || document.createElement('nothing'))", {"found": FOUND, "areas": areas})["tag"] == "nothing"


@needs_node
def test_users_the_service_area_above_shows_are_never_said_to_be_missing_below():
    """QA on PR 457: a section with a service area that has users, and a service with the same count, said both the number and that there is none."""
    users = {"id": "cost:1", "users": 151999, "users_label": "hjemmetjenester", "users_year": "2025", "kommuner_with_users": 350, "users_table": "ssb:table:12003", "service_area_id": "service_area:x"}
    found = {"data": [dict(TIE, service=dict(SERVICE, users=[users]))], "caveats": []}
    shown = "(a => sectionCostBlock(sectionFigures(a.found, a.areas)))"
    said = text(render(shown, {"found": found, "areas": {"data": [{"cost_lines": [dict(users, functions=["254"])]}]}}))
    assert "Fagopplæring i arbeidslivet" in said and "Vi har ikke tall" not in said and "Brukertallene står under tjenesteområdet over." in said
    counted = {"id": "ssb:count:x", "count": 37226, "words": "brukere med støttekontakt", "contents_label": "Brukarar", "part_label": None, "ssb_table": "11642", "year": "2025", "generated_by": {"model": "a", "version": "1"}, "drafted": "2026-12-22"}
    both = text(render(shown, {"found": {"data": [dict(TIE, service=dict(SERVICE, counts=[counted]))], "caveats": []}, "areas": {"data": [{"cost_lines": [dict(users, functions=["254"])]}]}}))
    assert "Flere brukertall står under tjenesteområdet over." in both and "Vi har ikke tall" not in both
    without = text(render(shown, {"found": FOUND, "areas": {"data": [{"cost_lines": [{"id": "cost:2", "functions": ["254"], "users": None}]}]}}))
    assert "Vi har ikke tall for antall brukere av disse tjenestene ennå." in without
    own = render(shown, {"found": found, "areas": None})
    assert "151" in text(own) and "https://www.ssb.no/statbank/table/12003" in [a["attrs"]["href"] for a in find(own, "a")]


def test_the_overview_counts_the_duty_candidates_and_jumps_to_them():
    assert "[duty, further].flatMap(" in SECTION and '"liste-plikt" : "liste-plikt-flere", mark: notReviewed' in SECTION
    assert SECTION.count('id: "liste-plikt", tabindex: "-1"') == SECTION.count('id: "liste-plikt-flere", tabindex: "-1"') == 1


def test_the_page_names_what_it_did_not_find_in_one_line_and_shows_no_row_of_zero():
    assert "around.filter(a => a.n).map(" in SECTION and '"Vi fant ikke " + listed(notFound)' in SECTION and "Det kan likevel finnes." in SECTION
    # persona task P-4: a reader looking for what the kommuner spend must see that there is none, not guess it
    assert 'none: areas && !areas.data.length ? "tall fra kommunene for et tjenesteområde" : null' in SECTION
    for empty in ('list("hjemmel", hjemmel, "")', 'list("henviser", henviser, "")', 'list("ut", ut, "")'):
        assert ".length ? " + empty in SECTION


def test_the_overview_says_beside_the_amount_that_it_is_not_the_sections_and_names_no_kind_whose_answer_failed():
    assert '", for hele landet og ikke for paragrafen"' in SECTION
    assert '", for hele tjenesten og ikke for paragrafen"' in SECTION and '"), for hele tjenesteområdet og ikke for paragrafen"' in SECTION   # QA on PR 560: a lone count read as the section's own
    assert SECTION.count('i hele landet, ikke for paragrafen"') == 2      # the same where there are several
    assert "none: onSection && onDocument && !wholeForms ?" in SECTION      # both answers on forms are needed before none is said to be found
    assert "gitt med hjemmel i paragrafen" in SECTION


def test_the_static_reader_never_tells_a_lost_file_as_a_build_without_services():
    """Issue #449: only a 404 says that the build has no services beside a section. `missing` lets a failed request through."""
    reader = (Path(__file__).resolve().parents[1] / "site" / "portal" / "reader.js").read_text("utf-8")
    assert 'file("section_services.json").catch(missing("' in reader


def test_the_words_about_services_and_what_is_missing_are_everyday_words():
    """The project manager's decision of 22 December 2026: no "lest ut av", "lest inn" or "lest som" in what this page says of services."""
    services = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "services.js").read_text("utf-8")
    block = services[services.index("const SERVICE_BECAUSE"):]
    said = block + SECTION + "".join(NORWEGIAN[c] for c in (SECTION_SERVICES_ARE, SECTION_SERVICES_READ, SECTION_SERVICE_FIGURES))
    for jargon in ("est ut av", "lest inn", "er lest som"):
        assert jargon not in said


def test_the_overview_counts_regel_ides_services_and_jumps_to_them():
    """Issue #209's block on the section page is one entry in the overview too, marked, and its heading can take the focus."""
    assert SECTION.count('target: "liste-regelide", mark: notReviewed') == 1
    assert SECTION.count('id: "liste-regelide", tabindex: "-1"') == 1
    # The line of what was not found must not say that there is no service right under a count of Regel-IDE's.
    assert SECTION.count('regelide && regelide.data.length ? "andre tjenester" : "tjenester"') == 1


def test_the_ties_are_let_past_the_guard_only_while_their_own_check_has_passed():
    assert modeltext.MARKS_HELD_BY["section_service_tie"] == TIES_MARKED


@needs_node
def test_a_tie_read_from_the_section_says_which_model_wrote_the_service_types_entry():
    direct = dict(TIE, via="section", roles=["right"], chapter_title=None, generated_by={"model": "Claude Fable", "version": "5.2"}, drafted="2026-12-19")
    said = text(render('(a => sectionServicesBlock(a, { kind: "law" }))', {"data": [direct, TIE], "caveats": []}))
    assert "KI har også koblet tjenester til paragrafen ut fra lovteksten (Claude Fable 5.2, 19.12.2026)." in said
    assert "er foreslått av KI (Claude Opus 5.6, 22.12.2026) ut fra overskriftene." in said and "står ikke i dataene" not in said


def test_the_counts_are_let_past_the_guard_only_while_their_own_check_has_passed():
    assert modeltext.MARKS_HELD_BY["service_count"] == kostrafunctions.COUNTS_MARKED
