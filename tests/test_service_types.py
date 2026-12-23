"""Proposed service types and their check against the law graph (issue #94). Invented law text in the small graph."""

import copy
from collections import Counter

import pytest

from ogl_ontology.groups import load_service_areas
from ogl_ontology.services import (check_area_sections, check_catalogue_links, check_descriptions, check_draft, load_catalogue_links, load_descriptions, load_draft, load_reviews,
                                   review_sheet, service_types)


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def section(number, key, title, text, status="in_force"):
    return [node("section", f"section:{number}:{key}", law_id=f"law:{number}", number=key, title=title, status=status),
            node("paragraph", f"p:{number}:{key}", section_id=f"section:{number}:{key}", ordinal=1, kind="ledd", text=text)]


GRAPH = [
    node("law", "law:2001-01-01-1", title="Lov om oppdiktede kommunale tjenester", dokid="NL/lov/2001-01-01-1"),
    *section("2001-01-01-1", "1", "§ 1. Ansvar", "Kommunen skal sørge for tjenester etter loven."),
    *section("2001-01-01-1", "1a", "§ 1a. Plan", "Kommunen skal ha en plan."),
    *section("2001-01-01-1", "1b", "§ 1b. Tilsyn", "Kommunen skal føre tilsyn."),
    *section("2001-01-01-1", "2", "§ 2. Stønad", "Den som ikke kan sørge for seg selv, har krav på stønad."),
    *section("2001-01-01-1", "3", "§ 3. Bibliotek", "Til dette formålet skal alle kommuner ha et bibliotek."),
    *section("2001-01-01-1", "4", "§ 4. Opphevet", "Kommunen skal føre register.", status="repealed"),
]
DRAFT = {"drafted": "2026-12-19", "laws_gone_through": ["Tjenesteloven"], "laws_not_gone_through_nb": "Resten.", "left_out_on_purpose": [],
         "kostra_functions_note": "Note.", "service_types": [
    {"id": "service_type:stoenad", "label_nb": "Stønad", "level": "kommune", "recipients_nb": "De som trenger det",
     "legal_basis": [{"ref": "LOV-2001-01-01-1 § 2", "role": "right"}, {"ref": "LOV-2001-01-01-1 § 1", "role": "responsibility"}],
     "kostra_functions": ["281"], "service_area": None, "rationale": "Section 2 gives the claim.", "open_point": None},
    {"id": "service_type:bibliotek", "label_nb": "Bibliotek", "level": "kommune", "recipients_nb": "Alle",
     "legal_basis": [{"ref": "LOV-2001-01-01-1 § 3", "role": "duty"}, {"ref": "LOV-2001-01-01-1 § 4", "role": "duty"}],
     "kostra_functions": [], "service_area": None, "rationale": "Section 3 says so.", "open_point": "No function."},
]}
NO_REVIEWS = {"decisions": {}}


def test_each_section_is_checked_and_the_readers_marks_are_worked_out():
    found = service_types(GRAPH, DRAFT, NO_REVIEWS)
    first, second = found["records"]
    assert [(b["section"], b["status"], b["marked_by"]) for b in first["legal_basis"]] == [
        ("section:2001-01-01-1:2", "in_force", ["rights_reader"]), ("section:2001-01-01-1:1", "in_force", ["duty_reader"])]
    assert first["every_section_found"] and first["found_by_a_reader"]
    assert [(b["section"], b["status"], b["marked_by"]) for b in second["legal_basis"]] == [
        ("section:2001-01-01-1:3", "in_force", []), (None, "not_found_in_force_in_the_law_graph", [])]
    assert second["every_section_found"] is False and second["found_by_a_reader"] is False
    report = found["report"]
    assert report["sections_not_found"] == ["LOV-2001-01-01-1 § 4"] and report["service_types_no_reader_would_have_found"] == ["service_type:bibliotek"]
    assert report["cited_sections_by_which_reader_marks_them"] == {"rights_reader": 1, "duty_reader": 1, "neither_reader": 1}


def test_every_entry_is_a_proposal_until_the_owner_decides():
    records = service_types(GRAPH, DRAFT, NO_REVIEWS)["records"]
    assert {r["review_status"] for r in records} == {"unreviewed"} and all(r["reviewed_by"] is None for r in records)
    assert all(r["link_class"] == "curated" and r["confidence"] is None and r["proposed_by"] == "builder session (AI)" for r in records)
    decided = {"decisions": {"service_type:stoenad": {"decision": "accepted", "by": "en fagperson (oppdiktet)", "date": "2026-12-20", "note": "ok"}}}
    records = service_types(GRAPH, DRAFT, decided)["records"]
    assert [(r["review_status"], r["reviewed_by"], r["review_date"]) for r in records] == [("accepted", "en fagperson (oppdiktet)", "2026-12-20"), ("unreviewed", None, None)]


@pytest.mark.parametrize("change", [
    lambda d, r: d["service_types"][0].update(id="Stønad"),
    lambda d, r: d["service_types"][1].update(id="service_type:stoenad"),
    lambda d, r: d["service_types"][0].update(level="stat"),
    lambda d, r: d["service_types"][0].update(rationale=" "),
    lambda d, r: d["service_types"][0].update(legal_basis=[]),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(role="basis"),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(ref="sosialtjenesteloven § 18"),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(ref="RUNDSKRIV-2001-01-01-1 § 2"),
    lambda d, r: d["service_types"][0].update(kostra_functions=["28"]),
    lambda d, r: d["service_types"][0].update(service_area="service_area:finnes-ikke"),
    lambda d, r: d["service_types"][0].update(drafted="21. desember 2026"),
    lambda d, r: r["decisions"].update({"service_type:ukjent": {"decision": "accepted", "by": "x", "date": "2026-12-20"}}),
    lambda d, r: r["decisions"].update({"service_type:stoenad": {"decision": "ok", "by": "x", "date": "2026-12-20"}}),
    lambda d, r: r["decisions"].update({"service_type:stoenad": {"decision": "accepted", "by": "x"}}),
    lambda d, r: r["decisions"].update({"service_type:stoenad": {"decision": "accepted", "date": "2026-12-20"}}),   # nobody named
])
def test_a_broken_draft_is_refused(change):
    draft, reviews = copy.deepcopy(DRAFT), copy.deepcopy(NO_REVIEWS)
    change(draft, reviews)
    with pytest.raises(ValueError):
        check_draft(draft, reviews)


def test_an_entry_added_later_keeps_its_own_drafted_date():
    draft = copy.deepcopy(DRAFT)
    draft["service_types"][1]["drafted"] = "2026-12-21"
    records = service_types(GRAPH, draft, NO_REVIEWS)["records"]
    assert [r["drafted"] for r in records] == ["2026-12-19", "2026-12-21"]
    assert {r["review_status"] for r in records} == {"unreviewed"}


def test_review_sheet_says_what_is_not_found():
    found = service_types(GRAPH, DRAFT, NO_REVIEWS)
    sheet = review_sheet(found["records"], found["report"])
    assert "## 1. Stønad" in sheet and "Lov om oppdiktede kommunale tjenester § 2 (right; found by: rights reader)" in sheet
    assert "Lov om oppdiktede kommunale tjenester § 4 (duty; found by: neither reader) — NOT FOUND IN FORCE IN THE LAW GRAPH" in sheet
    assert "- **KOSTRA functions:** not worked out" in sheet and "- **Open point:** No function." in sheet


def test_the_committed_draft_keeps_the_rules_and_holds_no_decision_yet():
    draft, reviews = load_draft(), load_reviews()
    check_draft(draft, reviews)
    assert len(draft["service_types"]) == 95 and reviews["decisions"] == {}
    assert "not covered in full" in draft["coverage_note"]
    assert all(entry["rationale"][0].isupper() for entry in draft["service_types"])
    # The entries of 21 December 2026 (issues #9 and #191) carry their date, a function each, and the laws they cite are listed as read.
    added = [entry for entry in draft["service_types"] if entry.get("drafted") == "2026-12-21"]
    assert len(added) == 10 and all(entry["kostra_functions"] for entry in added)
    assert {"Veglova", "Plan- og bygningsloven", "Matrikkellova", "Kulturlova", "Friluftsloven"} <= set(draft["laws_gone_through"])


def test_barnevern_rests_on_the_sections_its_service_type_is_read_from_and_says_why_its_age_section_is_not_one():
    """Issue #225: the lab offered barnevernsloven § 1-2, the kommune page § 1-6 and § 15-2. The files must agree, or say why not."""
    draft, areas = load_draft(), load_service_areas()
    check_area_sections(draft, areas)
    refs = {b["ref"] for e in draft["service_types"] if e["service_area"] == "service_area:barnevern" for b in e["legal_basis"]}
    assert {"LOV-2021-06-18-97 § 1-6", "LOV-2021-06-18-97 § 15-2"} <= refs
    (barnevern,) = [a for a in areas if a["id"] == "service_area:barnevern"]
    assert barnevern["legal_basis"] not in refs and "aldersgruppen er lest herfra" in barnevern["outside_service_types"]
    assert [a["id"] for a in areas if a["outside_service_types"]] == ["service_area:barnevern"]


@pytest.mark.parametrize(("area", "reason"), [
    ("service_area:barnevern", ""),                       # outside its service types, and no reason
    ("service_area:barnehage", "Ingen grunn."),           # among them, so a reason is stale
])
def test_a_service_area_and_its_service_types_that_disagree_are_refused(area: str, reason: str):
    areas = [dict(a, outside_service_types=reason) if a["id"] == area else a for a in load_service_areas()]
    with pytest.raises(ValueError, match=area):
        check_area_sections(load_draft(), areas)


# --- services kommuner have registered in Felles datakatalog (issue #191) ----------------------------------------

def test_a_basis_can_stand_in_a_central_regulation_and_in_a_law_without_a_number():
    """The parking permit for people who cannot walk is the kommune's by a regulation; forvaltningsloven has a date and no number."""
    graph = GRAPH + [
        node("forskrift", "forskrift:2016-03-18-264", title="Forskrift om oppdiktet tillatelse", dokid="SF/forskrift/2016-03-18-264"),
        *section("2016-03-18-264", "3", "§ 3. Vilkår", "Kommunen skal gi tillatelse etter søknad."),
        *section("2016-03-18-264", "4 a", "§ 4 a. Bevis", "Beviset er gyldig i fem år."),
        node("law", "law:1967-02-10-0", title="Lov om oppdiktet saksbehandling", dokid="NL/lov/1967-02-10"),
        *section("1967-02-10-0", "28", "§ 28. Klage", "Vedtak kan påklages."),
    ]
    for n in graph:
        if n["id"].startswith("section:2016-03-18-264"):
            n["law_id"] = "forskrift:2016-03-18-264"
    draft = copy.deepcopy(DRAFT)
    draft["service_types"][0]["legal_basis"] = [{"ref": ref, "role": "duty"} for ref in (
        "FOR-2016-03-18-264 § 3", "FOR-2016-03-18-264 § 4a", "LOV-1967-02-10 § 28", "LOV-2016-03-18-264 § 3")]
    bases = service_types(graph, draft, NO_REVIEWS)["records"][0]["legal_basis"]
    assert [(b["law"], b["section"], b["marked_by"]) for b in bases] == [
        ("forskrift:2016-03-18-264", "section:2016-03-18-264:3", ["duty_reader"]), ("forskrift:2016-03-18-264", "section:2016-03-18-264:4 a", []),
        ("law:1967-02-10-0", "section:1967-02-10-0:28", []), ("law:2016-03-18-264", None, [])]   # a law is not the regulation with its number
    assert bases[0]["law_title"] == "Forskrift om oppdiktet tillatelse"


def test_the_committed_links_cover_what_was_read_and_every_new_type_has_a_registered_service():
    draft, links = load_draft(), load_catalogue_links()
    check_catalogue_links(links, draft)
    entries = links["services"].values()
    assert len(entries) == 134 and sum("service_types" in e for e in entries) == 85
    assert set(links["reasons"]) == {e["left_out"] for e in entries if "left_out" in e}
    # An entry of 22 December is there because a kommune registered the service, not because the session thought of it.
    tied = {t for e in entries for t in e.get("service_types", [])}
    added = {e["id"] for e in draft["service_types"] if e.get("drafted") == "2026-12-22"}
    assert len(added) == 36 and added <= tied


@pytest.mark.parametrize("entry", [
    {}, {"service_types": []}, {"service_types": ["service_type:finnes-ikke"]}, {"service_types": ["service_type:vigsel", "service_type:vigsel"]},
    {"left_out": "vet ikke"}, {"service_types": ["service_type:vigsel"], "left_out": "internal"},
])
def test_a_link_that_says_nothing_or_two_things_is_refused(entry: dict):
    with pytest.raises(ValueError, match="service:altinn:x"):
        check_catalogue_links({"services": {"service:altinn:x": entry}}, load_draft())


def test_the_command_the_build_runs_stops_on_a_broken_link_file(tmp_path, monkeypatch):
    from ogl_ontology.services import __main__ as command
    monkeypatch.setattr(command, "load_catalogue_links", lambda: {"services": {"service:altinn:x": {"service_types": ["service_type:finnes-ikke"]}}})
    (tmp_path / "graph.json").write_text('{"nodes": []}', "utf-8")
    with pytest.raises(ValueError, match="service:altinn:x"):
        command.main([str(tmp_path / "graph.json"), "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


# --- what each service type is (issue #450) ----------------------------------------------------------------------

def test_every_service_type_has_a_description_with_its_source():
    entries = load_descriptions()["descriptions"]
    check_descriptions(load_descriptions(), load_draft())
    assert len(entries) == 95 and Counter(e["source_type"] for e in entries.values()) == {"law": 84, "public_body": 5, "model": 6}
    records = service_types(GRAPH)["records"]          # the committed draft takes its descriptions along to the build
    assert all(r["description"] == entries[r["id"]] for r in records)


@pytest.mark.parametrize("change", [
    lambda e: e.pop("service_type:vigsel"),
    lambda e: e.update({"service_type:finnes-ikke": e["service_type:vigsel"]}),
    lambda e: e["service_type:vigsel"].update(source_type="ssb"),
    lambda e: e["service_type:vigsel"].update(passages=[]),
    lambda e: e["service_type:vigsel"]["passages"][0].pop("ref"),
    lambda e: e["service_type:vigsel"]["passages"][0].update(quotes=[]),
    lambda e: e["service_type:landbruksforvaltning"].pop("draft"),
    lambda e: e["service_type:landbruksforvaltning"].update(draft="description-vigsel"),
    lambda e: e["service_type:landbruksforvaltning"].update(claims=[{"text": "Ord utenom porten.", "citations": [{"citation": "LOV-2011-06-24-30 § 3-2"}]}]),
    # a public body's words (issue #454): a page and quotes, what is shown otherwise, and a model's text below them only from the drafts
    lambda e: e["service_type:stoettekontakt"].update(passages=[]),
    lambda e: e["service_type:stoettekontakt"].pop("otherwise"),
    lambda e: e["service_type:stoettekontakt"]["passages"][0].pop("page"),
    lambda e: e["service_type:stoettekontakt"]["passages"][0].update(quotes=[" "]),
    lambda e: e["service_type:stoettekontakt"]["passages"][0].update(page="http://www.helsedirektoratet.no/x"),
    lambda e: e["service_type:stoettekontakt"]["otherwise"].update(draft="description-vigsel"),
    lambda e: e["service_type:stoettekontakt"].update(otherwise=copy.deepcopy(e["service_type:brukerstyrt-personlig-assistanse"])),
    lambda e: e["service_type:stoettekontakt"].update(otherwise=e["service_type:vigsel"], below=True),
    lambda e: e["service_type:stoettekontakt"].update(text="Ord utenom kilden."),
])
def test_a_description_without_a_source_or_with_a_models_words_outside_the_gate_is_refused(change):
    descriptions = copy.deepcopy(load_descriptions())
    change(descriptions["descriptions"])
    with pytest.raises(ValueError):
        check_descriptions(descriptions, load_draft())
