"""Proposed service types and their check against the law graph (issue #94). Invented law text in the small graph."""

import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from ogl_ontology.groups import load_service_areas
from ogl_ontology.services import (LEFT_OUT_REASONS, check_area_sections, check_catalogue_links, check_descriptions, check_draft, load_reviews, read_drafts,
                                   review_sheet, service_types)

ROOT = Path(__file__).resolve().parents[1]
DRAFTS = ROOT / "core" / "publish" / "drafts" / "service_types.jsonl"   # read only where --model-drafts names it (issue #495)


def load_draft() -> dict:
    return read_drafts(DRAFTS)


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
WRITTEN = {"written_on": "2026-12-19", "generated_by": {"model": "testmodell", "version": "1"}, "review_status": "unreviewed"}
DRAFT = {"service_types": [
    {"id": "service_type:stoenad", **WRITTEN, "label_nb": "Stønad", "level": "kommune", "recipients_nb": "De som trenger det",
     "legal_basis": [{"ref": "LOV-2001-01-01-1 § 2", "role": "right"}, {"ref": "LOV-2001-01-01-1 § 1", "role": "responsibility"}],
     "kostra_functions": ["281"], "service_area": None},
    {"id": "service_type:bibliotek", **WRITTEN, "label_nb": "Bibliotek", "level": "kommune", "recipients_nb": "Alle",
     "legal_basis": [{"ref": "LOV-2001-01-01-1 § 3", "role": "duty"}, {"ref": "LOV-2001-01-01-1 § 4", "role": "duty"}],
     "kostra_functions": [], "service_area": None},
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
    lambda d, r: d["service_types"][0].update(recipients_nb=" "),
    lambda d, r: d["service_types"][0].update(legal_basis=[]),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(role="basis"),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(ref="sosialtjenesteloven § 18"),
    lambda d, r: d["service_types"][0]["legal_basis"][0].update(ref="RUNDSKRIV-2001-01-01-1 § 2"),
    lambda d, r: d["service_types"][0].update(kostra_functions=["28"]),
    lambda d, r: d["service_types"][0].update(service_area="service_area:finnes-ikke"),
    lambda d, r: d["service_types"][0].update(written_on="21. desember 2026"),
    lambda d, r: d["service_types"][0].pop("written_on"),
    lambda d, r: d["service_types"][0].pop("generated_by"),                              # no model named
    lambda d, r: d["service_types"][0].update(generated_by={"model": "testmodell", "version": " "}),
    lambda d, r: d["service_types"][0].update(review_status="accepted"),                   # a person's decision stands in the reviews
    lambda d, r: d["service_types"][0].pop("review_status"),
    lambda d, r: d["service_types"][0].update(grouping={"text_nb": "Uten merke."}),
    lambda d, r: d["service_types"][0].update(grouping={**WRITTEN, "text_nb": " "}),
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


def test_each_entry_says_which_model_wrote_it_and_on_which_day():
    draft = copy.deepcopy(DRAFT)
    draft["service_types"][1].update(written_on="2026-12-21", generated_by={"model": "testmodell", "version": "2"})
    found = service_types(GRAPH, draft, NO_REVIEWS)
    records = found["records"]
    assert [(r["drafted"], r["generated_by"]["version"]) for r in records] == [("2026-12-19", "1"), ("2026-12-21", "2")]
    assert found["report"]["written_by"] == {"testmodell 1, 2026-12-19": 1, "testmodell 2, 2026-12-21": 1}
    assert "- **Written by:** testmodell 2, 2026-12-21 (AI)" in review_sheet(records, found["report"])
    assert {r["review_status"] for r in records} == {"unreviewed"}


def test_review_sheet_says_what_is_not_found():
    found = service_types(GRAPH, DRAFT, NO_REVIEWS)
    sheet = review_sheet(found["records"], found["report"])
    assert "## 1. Stønad" in sheet and "Lov om oppdiktede kommunale tjenester § 2 (right; found by: rights reader)" in sheet
    assert "Lov om oppdiktede kommunale tjenester § 4 (duty; found by: neither reader) — NOT FOUND IN FORCE IN THE LAW GRAPH" in sheet
    assert "- **KOSTRA functions:** not worked out" in sheet and "**Why:**" not in sheet


def test_the_review_sheet_has_each_claim_with_its_sections_and_what_is_open_apart():
    found = service_types(GRAPH, DRAFT, NO_REVIEWS)
    claims = [{"text": "Den som trenger det, har krav på stønad.", "citations": [{"citation": "LOV-2001-01-01-1 § 2"}]}, {"text": "Hvem betaler?", "citations": [{"citation": "LOV-2001-01-01-1 § 1"}]}]
    sheet = review_sheet(found["records"], found["report"], {"service_type:stoenad": {"claims": claims}})
    assert "- **Why:** Den som trenger det, har krav på stønad. (LOV-2001-01-01-1 § 2)" in sheet and "- **Open:** Hvem betaler? (LOV-2001-01-01-1 § 1)" in sheet


def test_every_service_type_has_a_norwegian_reasoning_and_every_claim_in_it_cites_a_section():
    """Issue #455. Together the claims cite every section the service rests on, so none stands there without a reason."""
    draft = load_draft()
    assert set(draft["reasoning"]) == {e["id"] for e in draft["service_types"]}
    for entry in draft["service_types"]:
        text = draft["reasoning"][entry["id"]]
        assert text["generated_by"]["model"] and text["generated_by"]["version"] and text["review_status"] == "unreviewed" and text["claims"], entry["id"]
        assert all(c["text"].strip() and c["citations"] and all(x.get("citation") or x.get("section_id") for x in c["citations"]) for c in text["claims"]), entry["id"]
        cited = {x.get("citation") for c in text["claims"] for x in c["citations"]}
        by_id = {x["section_id"] for c in text["claims"] for x in c["citations"] if "section_id" in x}
        assert by_id or {b["ref"] for b in entry["legal_basis"]} <= cited, entry["id"]
        assert all("?" not in c["text"][:-1] for c in text["claims"]), entry["id"]          # a question ends its claim, so the page sets it among what is open
        assert not any("loven sier ikke" in c["text"].lower() or ("vi har " in c["text"].lower() and not c["text"].endswith("?")) for c in text["claims"]), entry["id"]   # one section cannot show what a whole law leaves out, and a claim is on the law and not on this project
        assert any(not c["text"].endswith("?") for c in text["claims"]), entry["id"]   # never only questions
        assert not {"rationale", "open_point"} & set(entry)


def test_the_committed_draft_keeps_the_rules_and_holds_no_decision_yet():
    draft, reviews = load_draft(), load_reviews()
    check_draft(draft, reviews)
    assert len(draft["service_types"]) == 95 and reviews["decisions"] == {}
    # Each names the model the history shows, and its day. The entries of 21 December 2026 (issues #9 and #191) have a function each.
    assert Counter((entry["generated_by"]["model"], entry["generated_by"]["version"], entry["written_on"]) for entry in draft["service_types"]) == {
        ("Claude Fable", "5.2", "2026-12-19"): 47, ("Claude Opus", "5.5", "2026-12-21"): 10, ("Claude Opus", "5.6", "2026-12-22"): 37, ("Claude Opus", "5.6", "2026-12-27"): 1}   # one got a section more on 27 December (issue #994)
    assert all(entry["kostra_functions"] for entry in draft["service_types"] if entry["written_on"] == "2026-12-21")


def test_the_service_types_are_read_only_where_the_option_names_the_file(tmp_path, capsys):
    """Issue #495. A file a model wrote is no package data: no code and no package list names it, and the command cannot run without the option."""
    from ogl_ontology.services import __main__ as command
    named = [p for folder in ("core", "site") for p in (ROOT / folder).rglob("*") if p.suffix in (".py", ".js", ".toml") and "drafts/service_types.jsonl" in p.read_text("utf-8")]
    assert named == [] and not list((ROOT / "core").rglob("service_types.json"))
    (tmp_path / "graph.json").write_text('{"nodes": []}', "utf-8")
    (tmp_path / "other.jsonl").write_text('{"id": "x", "kind": "decision_sheet"}\n', "utf-8")
    for more in ([], ["--model-drafts", str(tmp_path / "other.jsonl")]):   # not given, and a file with no service type in it
        with pytest.raises(SystemExit) as stopped:
            command.main([str(tmp_path / "graph.json"), "--out", str(tmp_path / "out"), *more])
        assert stopped.value.code == 2 and not (tmp_path / "out").exists()
    assert "--model-drafts" in capsys.readouterr().err


def test_the_command_writes_what_the_drafts_say_and_which_model_wrote_it(tmp_path):
    from ogl_ontology.services import __main__ as command
    (tmp_path / "graph.json").write_text(json.dumps({"nodes": GRAPH}), "utf-8")
    assert command.main([str(tmp_path / "graph.json"), "--model-drafts", str(DRAFTS), "--out", str(tmp_path / "out")]) == 1   # the small graph has none of the sections
    records = [json.loads(line) for line in (tmp_path / "out" / "service_types.jsonl").read_text("utf-8").splitlines()]
    assert [(r["id"], r["generated_by"], r["drafted"]) for r in records] == [(e["id"], e["generated_by"], e["written_on"]) for e in load_draft()["service_types"]]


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
    draft = load_draft()
    check_catalogue_links(draft)
    entries = draft["services"].values()
    assert len(entries) == 134 and sum("service_types" in e for e in entries) == 85
    assert set(LEFT_OUT_REASONS) == {e["left_out"] for e in entries if "left_out" in e}
    # An entry of 22 December is there, or was written anew, because a kommune registered the service, not because the session thought of it.
    tied = {t for e in entries for t in e.get("service_types", [])}
    added = {e["id"] for e in draft["service_types"] if e["written_on"] == "2026-12-22"}
    assert len(added) == 37 and added <= tied


@pytest.mark.parametrize("entry", [
    {}, {"service_types": []}, {"service_types": ["service_type:finnes-ikke"]}, {"service_types": ["service_type:vigsel", "service_type:vigsel"]},
    {"left_out": "vet ikke"}, {"service_types": ["service_type:vigsel"], "left_out": "internal"},
])
def test_a_link_that_says_nothing_or_two_things_is_refused(entry: dict):
    with pytest.raises(ValueError, match="service:altinn:x"):
        check_catalogue_links({**load_draft(), "services": {"service:altinn:x": entry}})


def test_the_command_the_build_runs_stops_on_a_broken_link(tmp_path):
    from ogl_ontology.services import __main__ as command
    line = {"id": "link-x", "kind": "service_type_catalogue_service", **WRITTEN, "catalogue_service": "service:altinn:x", "service_types": ["service_type:finnes-ikke"]}
    (tmp_path / "drafts.jsonl").write_text(DRAFTS.read_text("utf-8") + json.dumps(line) + "\n", "utf-8")
    (tmp_path / "graph.json").write_text('{"nodes": []}', "utf-8")
    with pytest.raises(ValueError, match="service:altinn:x"):
        command.main([str(tmp_path / "graph.json"), "--model-drafts", str(tmp_path / "drafts.jsonl"), "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


# --- what each service type is (issue #450) ----------------------------------------------------------------------

def test_every_service_type_has_a_description_with_its_source():
    entries = load_draft()["descriptions"]
    check_descriptions(load_draft())
    assert len(entries) == 95 and Counter(e["source_type"] for e in entries.values()) == {"law": 84, "public_body": 5, "model": 6}


@pytest.mark.parametrize("kind", ["service_type_description", "service_type_catalogue_service"])
@pytest.mark.parametrize("change", [lambda d: d.pop("generated_by"), lambda d: d.pop("written_on"), lambda d: d.update(review_status="accepted"), None])
def test_a_choice_a_model_made_is_read_only_once_and_with_its_marks(tmp_path, kind, change):
    """Issue #527: both were package data that named no model."""
    lines = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines()]
    line = next(d for d in lines if d["kind"] == kind)
    change(line) if change else lines.append(line)
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(d) + "\n" for d in lines), "utf-8")
    with pytest.raises(ValueError):
        read_drafts(tmp_path / "drafts.jsonl")


def test_no_file_of_choices_a_model_made_is_left_in_the_package():
    folder = ROOT / "core" / "ontology" / "ogl_ontology" / "services" / "data"
    assert sorted(p.name for p in folder.glob("*.json")) == ["service_type_reviews.json"]   # for people's decisions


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
    draft = copy.deepcopy(load_draft())
    change(draft["descriptions"])
    with pytest.raises(ValueError):
        check_descriptions(draft)


# --- "Innsyn i egne personopplysninger" from the law itself (issue #518) ------------------------------------------------

INNSYN = "service_type:innsyn-i-egne-personopplysninger"
LAWS_PACK = Path(__import__("os").environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")


def test_the_right_of_access_is_told_from_the_law_with_what_the_person_gets_and_the_time_limit():
    """Datatilsynet's robots.txt could not be read, so nothing is taken from its site: the text is the law's own words."""
    entry = load_draft()["descriptions"][INNSYN]
    assert entry["source_type"] == "law"
    said = [(p["ref"].split(" § ")[1], " ".join(p["quotes"])) for p in entry["passages"]]
    assert [ref for ref, _ in said] == ["gdpr-a15", "gdpr-a15", "gdpr-a12", "20"]   # the right, the copy, the time limit, who oversees it
    assert "innsyn i personopplysningene" in said[0][1] and "kopi av personopplysningene" in said[1][1]
    assert "senest én måned etter mottak av anmodningen" in said[2][1] and said[3][1].startswith("Datatilsynet er tilsynsmyndighet")
    assert "datatilsynet.no" not in json.dumps(entry)


@pytest.mark.skipif(not LAWS_PACK.exists(), reason="needs Lovdata's open pack of laws")
def test_every_quote_on_the_right_of_access_stands_in_lovdatas_pack():
    import tarfile

    from law_graph_agent.parser import parse_law_html
    from ogl_publish.steps.lawgraph import _line
    from ogl_publish.steps.services import quoted

    with tarfile.open(LAWS_PACK) as pack:
        member = next(m for m in pack.getmembers() if m.name.endswith("nl-20180615-038.xml"))
        graph = parse_law_html(pack.extractfile(member).read().decode("utf-8"), source=member.name, validate=False)   # type: ignore[union-attr]
    numbers = {n["number"]: n["id"] for n in graph["nodes"] if n["type"] == "section"}
    paragraphs = sorted((n for n in graph["nodes"] if n["type"] == "paragraph"), key=lambda n: n["ordinal"])
    for passage in load_draft()["descriptions"][INNSYN]["passages"]:
        section = numbers[passage["ref"].split(" § ")[1]]
        text = "\n".join(filter(None, (_line(n) for n in paragraphs if n["section_id"] == section)))   # as the build writes a section's text
        shown = quoted(text, passage["quotes"])
        assert shown and shown.count("[…]") == (1 if "a. formålene med behandlingen," in passage["quotes"] else 0), passage["ref"]   # points d to h are left out of the list
