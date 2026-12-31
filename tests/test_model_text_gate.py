"""The gate in front of text a model wrote (ogl_publish.modeltext, issue #256; failure modes F-10 and F-11).

The laws here are hand-made, as in tests/test_publish.py. The questions on real laws are run on the full graph by
core/ontology/lab/run_model_text_gate.py.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from ogl_publish.__main__ import main
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.modeltext import _LIST_GOES_ON_AFTER_PARTS, Sources, check_draft, premise_findings
from ogl_publish.steps import lawgraph, modeltext
from ogl_publish.tables import Column, Table

ROOT = Path(__file__).parents[1]
DAY = "2026-12-21"
OLD, NEW, AHEAD, OPEN = "law:2001-01-01-1", "law:2025-05-05-5", "law:2026-06-06-6", "law:2003-03-03-3"


def law(key: str, title: str, short: str, in_force: str | None) -> dict:
    return {"id": key, "type": "law", "title": title, "short_title": short, "lov_id": key.split(":")[1], "date_in_force_raw": in_force}


def section(document: str, number: str, text: str, status: str = "in_force", anchor: str | None = None) -> list[dict]:
    key = f"section:{document.split(':')[1]}:{anchor or 'paragraf-' + number}"
    return [{"id": key, "type": "section", "law_id": document, "number": number, "title": f"§ {number}", "status": status},
            *({"id": f"paragraph:{key}:{n}", "type": "paragraph", "section_id": key, "ordinal": n, "kind": "ledd", "text": one} for n, one in enumerate(text.split("\n"), start=1))]


def graph() -> dict:
    nodes = [
        law(OLD, "Lov om prøving og leker (prøveloven)", "Prøve- og lekeloven – prl", "2001-02-01"),
        law(NEW, "Lov om deling (delingsloven)", "Delingsloven", "2025-06-01"),
        law(AHEAD, "Lov om deling (delingsloven)", "Delingsloven", "Kongen bestemmer"),
        law(OPEN, "Lov om arkiv (testarkivlova)", "Testarkivlova", "2003-04-01, Kongen bestemmer"),
        *section(OLD, "1", "Kommunen skal sikre  prøving av leker.\nPrøving er gratis."), *section(OLD, "2", "Kravet i § 1 gjelder også for private."),
        *section(OLD, "3", "(Opphevet)", "repealed"), *section(OLD, "4", "Første."), *section(OLD, "4", "Vedlegg.", anchor="vedlegg-paragraf-4"),
        *section(NEW, "1", "Alle skal dele."), *section(AHEAD, "1", "Alle må dele."), *section(AHEAD, "7", "Mer deling."), *section(OPEN, "1", "Arkivet skal være ordnet."),
    ]
    return {"meta": {"schema_version": "1.3.0", "pack_dates": {"laws": "2026-12-19T02:31:33Z", "regulations": "2026-12-19T02:31:47Z"}}, "nodes": nodes, "edges": []}


S1 = "section:2001-01-01-1:paragraf-1"


def claim(text: str = "Kommunen skal sikre prøving.", *citations: dict | str) -> dict:
    given = citations or ("prøveloven § 1",)
    return {"text": text, "citations": [{"citation": c} if isinstance(c, str) else c for c in given]}


def draft(*claims: dict, **more) -> dict:
    return {"id": "d-1", "kind": "answer", "question": "Hva krever prøveloven § 1?", "written_on": DAY, "outcome": "answered",
            "generated_by": {"model": "testmodell", "version": "1"}, "review_status": "unreviewed", "claims": list(claims) or [claim()], **more}


def law_build(tmp_path: Path, drafts: list | None = None) -> Build:
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph()), "utf-8")
    inputs = [Input(name=lawgraph.INPUT, path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="")]
    if drafts is not None:
        lines = tmp_path / "drafts.jsonl"
        lines.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in drafts), "utf-8")
        inputs.append(Input(name=modeltext.INPUT, path=str(lines), source="drafts", licence="Apache-2.0", licence_verified=False, attribution=""))
    build = Build(inputs)
    lawgraph.run(build, {})
    if drafts is not None:
        modeltext.run(build, {})
    modeltext.guard(build, {})
    return build


@pytest.fixture()
def sources(tmp_path: Path) -> Sources:
    build = law_build(tmp_path)
    return Sources.of(build.rows("document"), build.rows("section"))


# --- citations and quotes (F-10) --------------------------------------------------------------------------------

@pytest.mark.parametrize("good", [
    claim(),
    claim("Etter § 1 skal kommunen sikre prøving."),
    claim("Etter paragraf 1 skal kommunen sikre prøving."),
    claim("Prøve- og lekeloven § 1 sier at «Prøving er gratis».", {"citation": "prl § 1", "quote": "Kommunen skal sikre prøving av leker."}),
    claim("Kommunen skal sikre prøving.", {"section_id": S1}),
    claim("Kravene gjelder alle.", "prøveloven §§ 1 og 2"),
    # A part of the last section, and no number after it (issue #326).
    *(claim("Kravene gjelder alle.", f"prøveloven §§ 1 og 2 {part}") for part in ("nr. 3", "siste ledd", "nr. 3 bokstav b", "nr. 3, 2. punktum", "nr. 3 og siste ledd", "første ledd nr. 3 og bokstav b")),
    claim("Kravene gjelder alle.", "§§ 1 og 2 i LOV-2001-01-01-1"),
    claim("Kravene gjelder alle.", "§§ 1 og 2 i lov 1. januar 2001 nr. 1"),
    claim("Etter prøveloven §§ 1 og 2 nr. 3 skal 4 barn og 20 voksne prøve.", "prøveloven §§ 1 og 2"),
    claim("Prøveloven §§ 1 og 2 gjelder for barn mellom 3 og 5 år.", "prøveloven §§ 1 og 2"),
    claim("Etter prøveloven §§ 1, 2 nr. 3 og § 1 skal kommunen prøve.", "prøveloven §§ 1 og 2"),
    claim("Vedlegget er kort.", {"citation": "prøveloven § 4", "section_id": "section:2001-01-01-1:vedlegg-paragraf-4"}),
    claim("Alle skal dele.", "LOV-2025-05-05-5 § 1"),
    claim("Bestemmelsen er ikke opphevet."),
    claim("Etter § 1 andre ledd er prøving gratis.", "prøveloven § 1 andre ledd"),
    claim("Prøving er gratis, se andre ledd i § 1 og § 2 første ledd.", "prøveloven § 1 første og annet ledd", "prøveloven § 2 første ledd"),
    claim("Kravene gjelder alle.", "prøveloven §§ 1 andre ledd og 2 første ledd"),
    claim("Hovedloven sier ‘Prøving er gratis’, og 'Prøving er gratis' gjelder i Mons' kommune."),
])
def test_a_claim_that_rests_on_the_build_passes(sources: Sources, good: dict):
    row, reasons = check_draft(draft(good), sources)
    assert reasons == [] and row and row["claims"][0]["citations"][0]["section_id"] in sources.sections


@pytest.mark.parametrize(("bad", "reason"), [
    ({"text": "Kommunen skal sikre prøving.", "citations": []}, "claim_without_citation"),
    ({"text": "Kommunen skal.", "citations": [{"citation": "prøveloven § 1", "note": "x"}]}, "claim_not_read"),
    (claim("X.", "prøveloven § 99"), "section_not_in_build"),
    (claim("X.", "prøveloven §§ 1 og 99"), "section_not_in_build"),
    (claim("X.", "prøveloven §§ 1, 2 første ledd og 99"), "section_not_in_build"),   # the list goes on after a ledd (issue #319)
    *((claim("X.", f"prøveloven §§ 1, 2 {words} 99"), "citation_not_read") for words in (   # the list goes on after words the reader stops at (issue #326)
        "nr. 3 og", "nr. 3,", "nr. 3 samt", "nr 3 eller", "nr. 3 til", "nr. 3 –", "nr. 3 bokstav b og", "nr. 3 og 4 og", "første ledd nr. 3 og", "siste ledd og", "første punktum og",
        "punkt 3.1 og", "bokstav a og b og", "(leker) og", "om leker og", "nr. 3 jf.")),
    *((claim(f"Etter prøveloven §§ 1, 2 {words} 99 skal kommunen prøve.", "prøveloven §§ 1 og 2"), "section_in_text_not_read")
      for words in ("nr. 3 og", "siste ledd og", "nr. 3 bokstav b,", "(leker) og")),
    (claim("X.", {"section_id": "section:2001-01-01-1:paragraf-99"}), "section_not_in_build"),
    (claim("X.", {"section_id": S1, "citation": "prøveloven § 2"}), "section_id_is_another_section"),
    (claim("X.", "trivselsloven § 1"), "document_not_in_build"),
    (claim("X.", "lov 17. juli 1992 nr. 100 § 1"), "document_not_in_build"),
    (claim("X.", "prøveloven"), "citation_not_read"),
    (claim("X.", "§ 1"), "citation_not_read"),
    (claim("X.", "delingsloven § 1"), "name_shared_by_documents"),
    (claim("X.", "prøveloven § 4"), "number_shared_by_sections"),
    (claim("X.", "prøveloven § 3"), "section_repealed"),
    (claim("X.", "LOV-2026-06-06-6 § 1"), "document_not_in_force"),
    # § 1 has two ledd and § 2 has one.
    *((claim("X.", c), "ledd_not_in_section") for c in (
        "prøveloven § 1 tredje ledd", "prøveloven § 1 første til tredje ledd", "prøveloven § 1 3. ledd", "prøveloven § 1 ledd 3", "prøveloven § 1 niande ledd",
        "tredje ledd i prøveloven § 1", "§ 1 i prøveloven, tredje ledd", "prøveloven paragraf 1 tredje ledd", "prøveloven §§ 1 første ledd og 2 andre ledd")),
    (claim("Etter § 1 tredje ledd er prøving gratis."), "ledd_not_in_section"),
    (claim("Etter tredje ledd er prøving gratis."), "ledd_not_in_section"),
    (claim("Etter § 2 andre ledd er prøving gratis.", "prøveloven § 1", "prøveloven § 2"), "ledd_not_in_section"),
    (claim("X.", {"citation": "prøveloven § 1", "quote": "Kommunen kan sikre prøving av leker."}), "quote_not_in_section"),
    (claim("X.", {"citation": "prøveloven § 2", "quote": "Prøving er gratis."}), "quote_not_in_section"),
    (claim("X.", {"citation": "prøveloven § 1", "quote": "."}), "quote_not_in_section"),
    (claim("Loven sier «prøving koster penger»."), "quote_not_in_section"),
    (claim("Loven sier «prøving er gratis."), "quote_not_closed"),
    (claim("Prøveloven § 1 sier ‘Kommunen er øverste myndighet for alt’."), "quote_not_in_section"),
    (claim("Prøveloven § 1 sier 'Kommunen er øverste myndighet for alt'."), "quote_not_in_section"),
    (claim("Prøveloven § 1 sier ’Kommunen er øverste myndighet for alt’."), "quote_not_in_section"),
    (claim("Prøveloven § 1 sier 'Kommunen er øverste myndighet."), "quote_not_closed"),
    (claim("Prøveloven § 1 sier ‹Kommunen er øverste myndighet›."), "quote_not_closed"),
    (claim("X.", "prøveloven §§ 1 til"), "citation_not_read"),
    (claim("Prøveloven § 1 har falt bort, for bestemmelsen falt bort i 2020."), "says_repealed_what_stands"),
    (claim("Bestemmelsen trådte ut av kraft."), "says_repealed_what_stands"),
    (claim("Bestemmelsen har ikke lenger virkning."), "says_repealed_what_stands"),
    (claim("Bestemmelsen er ikke videreført."), "says_repealed_what_stands"),
    (claim("Etter § 2 skal kommunen sikre prøving."), "names_a_section_it_does_not_cite"),
    (claim("Etter paragraf 2 skal kommunen sikre prøving."), "names_a_section_it_does_not_cite"),
    (claim("Etter artikkel 7 skal kommunen sikre prøving."), "names_a_section_it_does_not_cite"),
    (claim("Det følger av kapittel 9."), "names_a_chapter"),
    (claim("Etter testarkivlova skal kommunen sikre prøving."), "names_a_law_it_does_not_cite"),
    (claim("Det følger av trivselsloven."), "document_not_in_build"),
    (claim("Etter trivselsreglementet § 1 skal det prøves."), "section_in_text_not_read"),
    (claim("Det følger av HR-2019-1725-A."), "names_a_source_outside_the_build"),
    (claim("Se https://example.org."), "names_a_source_outside_the_build"),
    (claim("Prøveloven § 1 ble opphevet i 2020."), "says_repealed_what_stands"),
    (claim("Bestemmelsen gjelder ikke lenger."), "says_repealed_what_stands"),
])
def test_one_claim_that_does_not_hold_keeps_the_whole_answer_out(sources: Sources, bad: dict, reason: str):
    row, reasons = check_draft(draft(claim(), bad), sources)
    assert row is None and reason in reasons


def test_a_list_point_is_not_a_part_of_the_section_number(sources: Sources):
    """"§ 1 a)" is point a in § 1. In brackets the last sign closes the bracket, and § 1 a is meant (issue #350)."""
    assert [m.numbers for m in sources.mentions("Etter prøveloven § 1 a) skal kommunen sikre prøving.")] == [("1",)]
    assert [m.numbers for m in sources.mentions("Kommunen skal sikre prøving (prøveloven § 1 a).")] == [("1a",)]
    assert [m.numbers for m in sources.mentions("Etter prøveloven §§ 1 a), 2 og 4 b) skal kommunen sikre prøving.")] == [("1", "2", "4")]
    assert [m.numbers for m in sources.mentions("Kommunen skal sikre prøving (prøveloven §§ 1 og 2 a).")] == [("1", "2a")]


def test_the_words_of_a_citation_end_where_its_number_does(sources: Sources):
    """"§ 1 a" was tied to § 1a and quoted as "§ 1": the words stopped at the space before the letter (issue #384)."""
    def read(text: str) -> list[tuple[str, tuple[str, ...]]]:
        return [(m.text, m.numbers) for m in sources.mentions(text)]

    assert read("kravet i prøveloven § 1 a står omtalt") == [("prøveloven § 1 a", ("1a",))]
    assert read("kravet i prøveloven § 1a står omtalt") == [("prøveloven § 1a", ("1a",))]
    assert read("kravet i prøveloven §§ 2 og 2 a står omtalt") == [("prøveloven §§ 2 og 2 a", ("2", "2a"))]
    assert read("kravet i § 1 a står omtalt") == [("§ 1 a", ("1a",))]
    # A letter in the chapter's place, written after a space, is part of the number too.
    assert read("kravet i prøveloven § 4 A-2 står omtalt") == [("prøveloven § 4 A-2", ("4a-2",))]
    # A word, or a point in a list, after the number is not: the words end as before.
    assert read("kravet i prøveloven § 1 i dag") == [("prøveloven § 1", ("1",))]
    assert read("Etter prøveloven § 1 a) skal kommunen sikre prøving.") == [("prøveloven § 1", ("1",))]


def test_the_reading_goes_on_from_after_the_letter(sources: Sources):
    """What stands after "§ 1 a" is read: a law named there, and a section joined with a comma (issue #681)."""
    def read(text: str) -> list[tuple[str, tuple[str, ...], bool, bool]]:
        return [(m.text, m.numbers, m.named, m.readable) for m in sources.mentions(text) if m.numbers]

    text = "kravet i prøveloven § 1 a står omtalt"
    [found] = sources.mentions(text)
    assert text[found.start:found.end] == found.text == "prøveloven § 1 a"
    assert read("Departementet foreslår en ny § 1 a i prøveloven.") == [("§ 1 a i prøveloven", ("1a",), True, True)]
    assert read("Departementet foreslår en ny § 4 A-2 i prøveloven.") == [("§ 4 A-2 i prøveloven", ("4a-2",), True, True)]
    assert read("Etter prøveloven § 1 a , § 2 a og § 4 gjelder dette.") == [("prøveloven § 1 a", ("1a",), True, True), ("§ 2 a", ("2a",), False, True), ("§ 4", ("4",), False, True)]
    # "a)" is a point in a list and not a letter of the number: the reading stops before it, as it did.
    assert read("Etter prøveloven § 1 a) i delingsloven") == [("prøveloven § 1", ("1",), True, True)]


@pytest.mark.parametrize("text", [
    # The ministry's remarks in the bill at Kudos (b613a63f-a75a-4ce2-a4ce-bb9561ebb232): § 3-1 a of the proposal, and no section of a law in force.
    "Det gjelder blant annet reglene i § 3-1 (§ 3-1 a i lovforslaget) og § 12-2.",
    # Innst. 334 L (2011–2012): the penal code of 1902 is not in the build, and nothing beside the number says which law it is.
    "foreslår departementet å endre straffelova 1902 § 152 a i samsvar med straffelova 2005 § 142 med enkelte tilpassingar.",
])
def test_a_letter_does_not_make_a_place_easier_to_read_than_one_without(sources: Sources, text: str):
    """The few places that became unreadable in issue #681 are read as the same words without the letter always were."""
    def readable(words: str) -> list[bool]:
        return [m.readable for m in sources.mentions(words) if m.numbers]

    without = text.replace("§ 3-1 a", "§ 3-1").replace("§ 152 a", "§ 152")
    assert text != without and readable(text) == readable(without) and False in readable(text)


def test_a_long_run_of_parts_is_read_in_a_moment():
    # Two ways to read one space made the reading of this double for each part (issue #326).
    assert not _LIST_GOES_ON_AFTER_PARTS.match(" nr. 3 (a)" * 500 + " x")


def test_a_law_the_data_leaves_open_may_be_cited_and_the_row_says_so(sources: Sources):
    row, _ = check_draft(draft(claim("Arkivet skal være ordnet.", "testarkivlova § 1")), sources)
    assert row and row["claims"][0]["citations"][0]["in_force_state"] == "in_force_open"
    assert "Dataene sier ikke" in row["claims"][0]["citations"][0]["in_force_note"]


def test_a_section_is_read_against_the_day_the_answer_was_written(sources: Sources):
    given = claim("Alle skal dele.", "LOV-2025-05-05-5 § 1")
    assert check_draft(draft(given), sources)[1] == []
    assert "document_not_in_force" in check_draft(draft(given, written_on="2025-05-31"), sources)[1]


def test_an_in_force_day_that_is_not_known_is_refused(tmp_path: Path):
    rows = law_build(tmp_path)
    blind = Sources.of([{**d, "in_force_state": None} for d in rows.rows("document")], rows.rows("section"))
    assert check_draft(draft(), blind)[1] == ["in_force_not_known"]


def test_text_in_a_field_nobody_checks_is_refused(sources: Sources):
    assert check_draft(draft(summary="Prøving er ulovlig."), sources)[1] == ["field_not_known"]


# --- the premise of the question (F-11) ---------------------------------------------------------------------------

@pytest.mark.parametrize(("question", "finding"), [
    ("Hvorfor ble prøveloven § 1 opphevet?", "said_repealed_but_stands"),
    ("Hvorfor ble paragraf 1 i prøveloven opphevet?", "said_repealed_but_stands"),
    ("Hvorfor er prøveloven opphevet?", "said_repealed_but_stands"),
    ("Kvifor gjeld ikkje prøveloven § 1 lenger?", "said_repealed_but_stands"),
    ("Hvorfor opphevet Stortinget prøveloven § 1?", "said_repealed_but_stands"),
    ("Hva krever trivselsloven § 1?", "document_not_in_build"),
    ("Hva krever lov 17. juli 1992 nr. 100?", "document_not_in_build"),
    ("Hva krever kommunal trivselslov § 1?", "law_not_read"),
    ("Hva krever prøveloven § 99?", "section_not_in_build"),
    ("Hva krever prøveloven § 1 tredje ledd?", "ledd_not_in_section"),
    ("Hva krever tredje ledd i prøveloven § 1?", "ledd_not_in_section"),
    ("Hva krever prøveloven § 3?", "section_repealed"),
    ("Hva krever LOV-2026-06-06-6 § 1 i dag?", "not_in_force"),
    ("Siden LOV-2026-06-06-6 er i kraft, hva krever § 1?", "not_in_force"),
    ("Hva krever LOV-2026-06-06-6 § 1, som er vedtatt?", "not_in_force"),
    ("Når trådte LOV-2026-06-06-6 i kraft?", "not_in_force"),
    ("Hvorfor ble LOV-2026-06-06-6 opphevet?", "not_in_force"),
    ("Hva krever delingsloven § 7 i dag?", "not_in_force"),
    ("Hvorfor falt prøveloven § 1 bort?", "said_repealed_but_stands"),
])
def test_a_false_premise_is_found_and_must_be_corrected_or_declined(sources: Sources, question: str, finding: str):
    findings = premise_findings(question, sources, DAY)
    assert [f["finding"] for f in findings] == [finding]
    assert check_draft(draft(question=question), sources) == (None, ["false_premise_not_corrected"])
    row, reasons = check_draft(draft(question=question, outcome="premise_corrected"), sources)
    assert reasons == [] and row and row["premise_findings"] == findings
    row, reasons = check_draft(draft(question=question, outcome="declined", claims=[]), sources)
    assert reasons == [] and row and row["claims"] == []


@pytest.mark.parametrize("question", [
    "Hva krever prøveloven § 1?", "Hva krever prøveloven § 1 andre ledd?", "Hva krever prøveloven § 1 første ledd 3. punktum?", "Når ble prøveloven § 3 opphevet?", "Kan kommunen oppheve et vedtak etter prøveloven § 1?",
    "Etter prøveloven § 1 kan vedtak oppheves, men når?", "Når trer LOV-2026-06-06-6 i kraft?", "Hva vil LOV-2026-06-06-6 § 1 kreve når den trer i kraft?", "Hvorfor er LOV-2026-06-06-6 ikke i kraft?", "Hva krever delingsloven § 1?", "Hvem tar ut leker?",
])
def test_a_question_with_no_false_premise_the_build_can_see_gives_no_finding(sources: Sources, question: str):
    assert premise_findings(question, sources, DAY) == []


def test_the_correction_of_a_ledd_says_how_many_the_data_has(sources: Sources):
    assert premise_findings("Hva krever prøveloven § 1 femte ledd?", sources, DAY)[0]["text"] == "§ 1 i Prøve- og lekeloven har 2 ledd i Lovdatas data, og ikke noe ledd nummer 5."


def test_a_section_with_no_ledd_marked_is_not_said_to_lack_one(sources: Sources):
    """The count is not known there: the question is not corrected, and a citation of a ledd is refused because it cannot be checked."""
    blind = Sources.of(sources.documents.values(), [{**s, "ledd": 0} for s in sources.sections.values()])
    assert premise_findings("Hva krever prøveloven § 1 femte ledd?", blind, DAY) == []
    assert check_draft(draft(claim("X.", "prøveloven § 1 første ledd")), blind) == (None, ["ledd_not_in_section"])


# Folketrygdloven § 17-12 as Lovdata's pack of 19 Dec 2026 has it: two ledd, with three points in the first. It had a third
# before, which the same law still names ("se § 17-12 tredje ledd slik bestemmelsen ..."), so a model may well cite it.
FOLKETRYGDLOVEN = """<html lang="nb"><head><title>Lov om folketrygd (folketrygdloven)</title></head><body><header class="documentHeader">
<dl class="data-document-key-info"><dd class="dokid">NL/lov/1997-02-28-19</dd><dd class="legacyID">LOV-1997-02-28-19</dd><dd class="title">Lov om folketrygd (folketrygdloven)</dd>
<dd class="titleShort">Folketrygdloven – ftrl</dd><dd class="dateInForce">1997-05-01</dd></dl></header><main class="documentBody" id="dokument">
<article class="legalArticle" data-name="§17-12" id="kapittel-5-kapittel-4-paragraf-14"><h4 class="legalArticleHeader"><span class="legalArticleValue">§ 17-12</span>.
<span class="legalArticleTitle">Stønad etter dødsfall som skyldes yrkesskade</span></h4><article class="legalP" id="kapittel-5-kapittel-4-paragraf-14-ledd-1">Ved dødsfall som skyldes en
skade eller sykdom som går inn under <a href="lov/1997-02-28-19/kap13">kapittel 13</a>, ytes det omstillingsstønad til gjenlevende ektefelle etter følgende særbestemmelser:<ol
class="defaultList" type="a"><li data-name="a." value="1"><article class="listArticle"><article class="legalP">Vilkåret i <a href="lov/1997-02-28-19/§17-2">§ 17-2</a> om forutgående
medlemskap gjelder ikke.</article></article></li><li data-name="b." value="2"><article class="listArticle"><article class="legalP">Vilkåret i <a href="lov/1997-02-28-19/§17-3">§ 17-3</a>
om fortsatt medlemskap gjelder ikke.</article></article></li><li data-name="c." value="3"><article class="listArticle"><article class="legalP">Vilkåret i
<a href="lov/1997-02-28-19/§17-4">§ 17-4</a> om ekteskapets varighet gjelder ikke.</article></article></li></ol></article><article class="legalP"
id="kapittel-5-kapittel-4-paragraf-14-ledd-2">Omstillingsstønaden avkortes ikke på grunn av redusert trygdetid.</article></article></main></body></html>"""


def test_a_ledd_folketrygdloven_no_longer_has_is_refused(tmp_path: Path):
    real = real_law(tmp_path, FOLKETRYGDLOVEN)
    said = "Omstillingsstønaden avkortes ikke på grunn av redusert trygdetid."
    asked = {"question": "Avkortes omstillingsstønaden ved yrkesskade?"}
    assert check_draft(draft(claim(said, "LOV-1997-02-28-19 § 17-12 andre ledd"), **asked), real)[1] == []
    assert check_draft(draft(claim(said, "LOV-1997-02-28-19 § 17-12 tredje ledd"), **asked), real) == (None, ["ledd_not_in_section"])
    finding, = premise_findings("Hva sier LOV-1997-02-28-19 § 17-12 tredje ledd?", real, DAY)
    assert finding["finding"] == "ledd_not_in_section" and "har 2 ledd" in finding["text"]


# Lov 13 December 1946 no. 22 § 6, without its links: four numbered parts, and the ledd stand inside them. § 32 cites "§ 6 nr. 4 sjette ledd".
WAR_PENSIONS = """<html lang="nb"><head><title>x</title></head><body><header class="documentHeader"><dl class="data-document-key-info">
<dd class="dokid">NL/lov/1946-12-13-22</dd><dd class="legacyID">LOV-1946-12-13-22</dd><dd class="title">Lov om krigspensjonering for hjemmestyrkepersonell og sivilpersoner</dd>
<dd class="dateInForce">1946-12-13</dd></dl></header><main class="documentBody" id="dokument">
<article class="legalArticle" data-lovdata-url="NL/lov/1946-12-13-22/§6" data-name="§6" id="kapittel-2-paragraf-3"><h3 class="legalArticleHeader"><span
class="legalArticleValue">§ 6</span>.</h3><article class="numberedLegalP" data-numerator="1" id="kapittel-2-paragraf-3-nummer-1">1. Til person som har fylt 18 år ytes
sykepenger i form av invalidepensjon beregnet pr. dag etter nr. 3. Ved delvis sykmelding avkortes sykepengene forholdsmessig.<article class="legalP"
id="kapittel-2-paragraf-3-nummer-1-ledd-1">Får den skadede full lønn under sykdom, har arbeidsgiveren rett til å kreve sykepengene utbetalt, begrenset til lønnens
størrelse, eller til å gjøre et tilsvarende fradrag i lønnen.</article></article>
<article class="numberedLegalP" data-numerator="2" id="kapittel-2-paragraf-3-nummer-2">2. Når det finnes rimelig, kan det tilstås sykepenger til person under 18 år. Ved
fastsetting av sykepenger skal det tas hensyn til vedkommendes alder og til om vedkommende får tillegg etter §§ 7 og 11 eller pensjon etter § 19.</article>
<article class="numberedLegalP" data-numerator="3" id="kapittel-2-paragraf-3-nummer-3">3. Sykepenger etter nr. 1 beregnes ved at årspensjonen divideres med 312. Ytelsen
gis for alle dager unntatt søndager.</article>
<article class="numberedLegalP" data-numerator="4" id="kapittel-2-paragraf-3-nummer-4">4. Får den skadede fri kur og pleie i institusjon under statlig ansvar, eller i
anstalt under kriminalomsorgen, ytes stønad med uforandret beløp til og med den tredje kalendermåneden etter den måneden forpleiningen tok til. Dersom innlegging er for
skade eller sykdom som går inn under loven her, ytes full invalidepensjon med eventuelle forsørgingstillegg.<article class="legalP"
id="kapittel-2-paragraf-3-nummer-4-ledd-1">Ved forpleining ut over nevnte tidsrom skal det til enslig person utbetales så stor del av nevnte ytelse at denne sammen med
eventuelle andre pensjons- og trygdeytelser, svarer til 37 prosent av den fulle invalidepensjon, dog ikke mer enn nevnt i første ledd. For den som forsørger ektefelle og
barn, skal slik stønad ut over nevnte tidsrom svare til en fjerdedel av folketrygdens grunnbeløp tillagt familiestønad etter reglene i §§ 17 og 19, dog ikke mer enn nevnt
i første ledd.</article>
<article class="legalP" id="kapittel-2-paragraf-3-nummer-4-ledd-2">Bestemmelsene i første og andre ledd gjelder ikke for opphold i somatiske sykehusavdelinger.</article>
<article class="legalP" id="kapittel-2-paragraf-3-nummer-4-ledd-3">Kongen kan gi nærmere regler om ytelser under fri kur og pleie etter denne lov.</article>
<article class="legalP" id="kapittel-2-paragraf-3-nummer-4-ledd-4">Bestemmelsen i nr. 1 annet ledd gjelder på tilsvarende måte.</article>
<article class="legalP" id="kapittel-2-paragraf-3-nummer-4-ledd-5">Bestemmelsen etter annet ledd om full minsteytelse på 37 prosent skal også gjelde ved innleggelse i
sykehjem m.v.</article></article></article>
</main></body></html>"""


def real_law(tmp_path: Path, html: str) -> Sources:
    from law_graph_agent.parser import parse_law_html

    path = tmp_path / "graph.json"
    path.write_text(json.dumps({**parse_law_html(html), "meta": graph()["meta"]}), "utf-8")
    build = Build([Input(name=lawgraph.INPUT, path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="")])
    lawgraph.run(build, {})
    return Sources.of(build.rows("document"), build.rows("section"))


@pytest.mark.parametrize("written", ["§ 6 nr. 4 sjette ledd", "§ 6 nr. 4 første og sjette ledd", "§ 6 punkt 4 sjette ledd", "§ 6 (4) sjette ledd", "§ 6 sjette ledd i nr. 4"])
def test_a_ledd_inside_a_numbered_part_is_not_held_to_the_number_of_parts(tmp_path: Path, written: str):
    real = real_law(tmp_path, WAR_PENSIONS)
    assert [s["ledd"] for s in real.sections.values()] == [0]  # four parts, and the ledd are inside them: not known
    citation, asked = f"LOV-1946-12-13-22 {written}", {"question": "Hva gjelder ved forpleining?"}
    assert premise_findings(f"Hva sier {citation}?", real, DAY) == []
    assert check_draft(draft(claim("Kongen kan gi nærmere regler.", citation), **asked), real)[1] == []
    assert check_draft(draft(claim(f"Etter {written} gjelder en grense.", "LOV-1946-12-13-22 § 6"), **asked), real)[1] == []


def test_a_ledd_of_a_section_divided_by_numbers_is_not_said_to_be_missing(tmp_path: Path):
    real = real_law(tmp_path, WAR_PENSIONS)
    assert premise_findings("Hva sier LOV-1946-12-13-22 § 6 sjette ledd?", real, DAY) == []
    assert check_draft(draft(claim("X.", "LOV-1946-12-13-22 § 6 sjette ledd"), question="Hva gjelder?"), real) == (None, ["ledd_not_in_section"])


def test_the_ledd_of_a_section_numbered_in_the_margin_are_not_counted(tmp_path: Path):
    """As in forskrift 2003-03-07-287 part II, which was said to have 1 ledd (QA on #517)."""
    for part in ("1.", "a."):
        margin = (f'<article class="marginIdArticle"><span class="data-marginOriginalId">{part}</span><article class="legalP">Første.</article>'
                  '<article class="legalP">Andre.</article></article>')
        start = WAR_PENSIONS.index('<article class="numberedLegalP"')
        html = WAR_PENSIONS[:start] + '<article class="legalP">Innledning.</article>' + margin + WAR_PENSIONS[start:].replace("numberedLegalP", "defaultP")
        assert [s["ledd"] for s in real_law(tmp_path, html).sections.values()] == [0]


def test_a_part_written_in_brackets_is_a_ledd(tmp_path: Path):
    bracketed = WAR_PENSIONS
    for n in "1234":
        bracketed = bracketed.replace(f">{n}. ", f">({n}) ")
    assert [s["ledd"] for s in real_law(tmp_path, bracketed).sections.values()] == [4]


def in_parts(tmp_path: Path, *parts: str) -> list[int]:
    """The ledd counted in a section with these numbered parts. A "|" starts a ``legalP`` inside the part."""
    def part(text: str) -> str:
        own, *inside = text.split("|")
        return '<article class="numberedLegalP">' + own + "".join(f'<article class="legalP">{one}</article>' for one in inside) + "</article>"
    start = WAR_PENSIONS.index('<article class="numberedLegalP"')
    html = WAR_PENSIONS[:start] + "".join(map(part, parts)) + "</article></main></body></html>"
    return [s["ledd"] for s in real_law(tmp_path, html).sections.values()]


@pytest.mark.parametrize("parts", [
    ("5.1 Stedsutvikling: Det skal legges til rette for boliger.",),                      # forskrift 2025-01-24-69 part 5
    ("2. Partene skal sikre dette.", "3. Partene skal sikre mer."),
    ("A. Er bare en del godkjent, skjer samordning.", "B. Ved samordning gjelder dette."),   # forskrift 1966-12-31-4089 § 1
    ("«3. I tilfelle av alvorlig risiko skal myndigheten varsle.",),
    ("(1) (Feriepengegrunnlaget)|Feriepenger beregnes av vederlaget.|Følgende inngår ikke.", "(2) (Den alminnelige prosentsats)|Arbeidstaker har rett til feriepenger."),   # ferieloven § 10
    ("(1) Generelt|Bokstavene skal være like høye.", "(2) Luftfartøy lettere enn luft"),  # forskrift 2002-11-23-1332 § 4
    # headings that end in a full stop, or in ":" (issue #625)
    ("(1) (Fristen regnes fra vedtaket.)|Klagen skal være skriftlig.", "(2) (Unntak)|Fristen kan forlenges."),   # in brackets, whatever stands there
    ("(1) Gjennomføring av eksamener og løpende vurdering:|Eksamen skal være skriftlig.", "(2) Klage"),   # forskrift 2024-01-05-300 § 5-5
    ("(1) Grensebryter.|Den skal være merket.", "(2) Overlastbryter."),                   # forskrift 1978-01-17-4 § 2-7
    ("(1) Anvendelse av skogfond med skattefordel til skogsveier m.m.|Det kan gis tilskudd.", "(2) Generelt"),   # forskrift 1999-11-19-1158 § 8-1-2-1
    ("(1) Rangering av søkere ved opptak til høyere utdanning jf. forskrift om høyere yrkesfaglig utdanning § 14.|Det skal søkes.", "(2) Klage"),   # as in forskrift 2024-01-05-300 § 2-8
])
def test_parts_with_another_number_or_a_heading_are_not_counted_as_ledd(tmp_path: Path, parts: tuple[str, ...]):
    """The ledd stand inside such parts, and the count is not known (issue #522)."""
    assert in_parts(tmp_path, *parts) == [0]


@pytest.mark.parametrize("parts", [
    ("(1) Navnet må ikke forveksles.|Når særlige grunner foreligger, kan navnet nektes.", "(2) Kongen kan gi forskrift."),   # partiloven § 3
    ("(1) Banen skal merkes.", "*(2) Lysene skal være røde."),                           # an asterisk, forskrift 2006-07-06-968
    ("(1) Styret oppnevner nemnda.", "2) Klagen skal være skriftlig."),                  # a bracket left out, forskrift 2024-10-24-3634 § 6-1
    ("(1) Som selvstendig bolig regnes kun hus som<ul><li>innlagt vann</li></ul>|I boenhet der det bor flere, settes kravet til 20 kvadratmeter.", "(2) Bolig skal ha vann."),   # words before a list, forskrift 1999-11-19-1158 § 3-1-4
    # a short ledd without a common verb, with a further paragraph in it (issue #625)
    ("(1) Kommunestyret pålegger skatt.|Vedtaket kan påklages.", "(2) Kongen kan gi forskrift."),
    ("(1) Anken medfører ikke utsatt iverksetting.|Retten kan bestemme noe annet.", "(2) Anken skal være skriftlig."),
    ("(1) Avgiften beregnes per kWh.|Den skal betales hver måned.", "(2) Kongen kan gi forskrift."),
    ("(1) Ved fravær fra en obligatorisk prøve grunngir studenten fraværet.|Det skal skje innen en uke.", "(2) Kongen kan gi forskrift."),   # a verb on no list: more than six words
    ("(1) Utregningene skal utføres.", "(2) Godkjenning av stabilitet:|Beregningene skal sendes inn."),   # one heading among ledd, forskrift 2011-02-08-130 § 9
])
def test_parts_in_brackets_are_still_counted_as_ledd(tmp_path: Path, parts: tuple[str, ...]):
    assert in_parts(tmp_path, *parts) == [2]


def test_a_law_that_is_not_in_the_data_is_never_called_repealed(sources: Sources):
    text = premise_findings("Hva krever barnevernloven § 4-5?", sources, DAY)[0]["text"]
    assert "«barnevernloven»" in text and "opphev" not in text


def test_of_two_acts_with_one_name_only_the_one_in_force_is_called_current(sources: Sources):
    text = premise_findings("Hvorfor ble delingsloven opphevet?", sources, DAY)[0]["text"]
    assert text == ("Delingsloven (LOV-2025-05-05-5) står i Lovdatas samling av gjeldende regelverk, og ikke som opphevet. "
                    "Delingsloven (LOV-2026-06-06-6) er vedtatt, men er ikke i kraft.")
    assert "Bare Delingsloven (LOV-2026-06-06-6) har § 7." in premise_findings("Hva krever delingsloven § 7?", sources, DAY)[0]["text"]


@pytest.mark.parametrize("wrong", [{"generated_by": "testmodell"}, {"written_on": "2026-13-01"}, {"review_status": None}])
def test_a_badly_marked_draft_is_refused_by_the_gate_itself(sources: Sources, wrong: dict):
    assert check_draft(draft(**wrong), sources) == (None, ["marking_not_read"])


def test_the_label_alone_does_not_carry_a_text_that_explains_the_repeal(sources: Sources):
    given = draft(claim("Prøveloven § 1 ble opphevet fordi den var lite brukt."), question="Hvorfor ble prøveloven § 1 opphevet?", outcome="premise_corrected")
    assert check_draft(given, sources) == (None, ["says_repealed_what_stands"])


# --- the build ----------------------------------------------------------------------------------------------------

def failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_the_build_keeps_what_passes_and_logs_the_rest_without_its_words(tmp_path: Path):
    build = law_build(tmp_path, [draft(), draft(claim("Hemmelig tull.", "prøveloven § 99"), id="d-2")])
    assert failed(build) == []
    row, = build.rows("model_text")
    assert row["review_status"] == "unreviewed" and row["generated_by"] == {"model": "testmodell", "version": "1"}
    assert row["mark"] == "Svar fra KI (testmodell 1, 21.12.2026). Ikke validert."
    assert build.notes["model_text"]["refused"] == [{"id": "d-2", "reasons": ["section_not_in_build"]}]
    assert "Hemmelig" not in json.dumps(build.notes) + json.dumps(build.checks)
    build.write(tmp_path / "builds")


@pytest.mark.parametrize("wrong", [
    {"review_status": "reviewed"}, {"generated_by": {"model": "testmodell"}}, {"generated_by": None}, {"written_on": "i dag"}, {"id": "Hva som helst"},
])
def test_a_draft_that_is_not_marked_stops_the_build(tmp_path: Path, wrong: dict):
    build = law_build(tmp_path, [draft(**wrong)])
    assert build.rows("model_text") == [] and failed(build)
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_two_drafts_with_one_id_stop_the_build(tmp_path: Path):
    assert failed(law_build(tmp_path, [draft(), draft()])) == ["model text: no draft is there twice"]


def test_no_other_table_may_carry_model_text(tmp_path: Path):
    build = law_build(tmp_path)
    assert failed(build) == []
    build.add(Table(name="proposal", description="", key=("id",), columns=(Column("id"), Column("generated_by", "json"))), [])
    modeltext.guard(build, {})
    assert failed(build) == ["model text: no table but model_text and those NOT_THROUGH_THE_GATE names carries generated_by, so none goes past the gate"]


def test_the_gates_exceptions_are_one_list_with_a_reason_each_and_the_contract_has_it():
    contract = (ROOT / "docs" / "contract" / "CONTRACT.md").read_text("utf-8")
    for name, reason in modeltext.NOT_THROUGH_THE_GATE.items():
        assert reason.strip() and f"`{name}` is named in `NOT_THROUGH_THE_GATE`" in contract, name
    assert set(modeltext.OTHER_KINDS.values()) <= set(modeltext.NOT_THROUGH_THE_GATE) == set(modeltext.MARKS_HELD_BY)


def test_every_table_of_every_step_that_carries_generated_by_is_through_the_gate_or_in_the_list():
    import importlib
    import pkgutil

    from ogl_publish import steps

    tables = {t.name: t for m in pkgutil.iter_modules(steps.__path__) for t in getattr(importlib.import_module(f"ogl_publish.steps.{m.name}"), "TABLES", ())}
    marked = {name for name, t in tables.items() if any(c.name == "generated_by" for c in t.columns)}
    assert marked == {"model_text", *modeltext.NOT_THROUGH_THE_GATE}


APART = "model text: every line and every row made by a model has the model's version, and the day in a field of its own"


@pytest.mark.parametrize("more", [{"generated_by": {"model": "testmodell", "version": "2026-12-22"}}, {"generated_by": {"model": "testmodell", "version": ""}}, {"written_on": None}, {"written_on": "22. desember"}])
def test_a_line_with_a_day_for_a_version_or_without_its_day_stops_the_build_whatever_its_kind(tmp_path: Path, more: dict):
    """Issue #976: 1,444 lines had the day in the place of the model's version."""
    assert APART not in failed(law_build(tmp_path, [draft(), draft(id="d-2", kind="service_build_basis")]))
    assert APART in failed(law_build(tmp_path, [draft(), draft(id="d-2", kind="service_build_basis", **more)]))


@pytest.mark.parametrize("version, day, stopped", [("5.6", "2026-12-22", False), ("2026-12-22", "2026-12-22", True), ("5.6", None, True)])
def test_a_row_of_any_table_keeps_the_version_and_the_day_apart(tmp_path: Path, version: str, day: str | None, stopped: bool):
    build = law_build(tmp_path)
    build.add(Table(name="service_solution", description="", key=("id",), columns=(Column("id"), Column("generated_by", "json"), Column("written_on"))),
              [{"id": "x", "generated_by": {"model": "testmodell", "version": version}, "written_on": day}])
    modeltext.guard(build, {})
    assert (APART in failed(build)) is stopped


def test_every_table_with_generated_by_has_a_column_for_the_day():
    import importlib
    import pkgutil

    from ogl_publish import steps

    tables = [t for m in pkgutil.iter_modules(steps.__path__) for t in getattr(importlib.import_module(f"ogl_publish.steps.{m.name}"), "TABLES", ())]
    columns = {t.name: {c.name for c in t.columns} for t in tables}
    without = {name for name, c in columns.items() if "generated_by" in c and not c & set(modeltext.DAY_COLUMNS)}
    assert without <= modeltext.NO_DAY_COLUMN and "service_build_basis" in columns


@pytest.mark.parametrize("own_check, stopped", [(None, True), (False, True), (True, False)])
def test_the_list_of_systems_may_say_which_model_wrote_it_only_while_its_own_check_passes(tmp_path: Path, own_check, stopped: bool):
    build = law_build(tmp_path)
    build.add(Table(name="service_solution", description="", key=("id",), columns=(Column("id"), Column("generated_by", "json"))), [])
    if own_check is not None:
        build.check(modeltext.MARKS_HELD_BY["service_solution"], own_check)
    modeltext.guard(build, {})
    assert any(name.startswith("model text: no table but") for name in failed(build)) is stopped


def test_the_command_runs_the_gate_and_the_guard(tmp_path: Path, monkeypatch, capsys):
    """The steps that read the packs are left out; what is tested is that --model-drafts reaches the gate and the guard is always run."""
    from ogl_publish.steps import changedsections, changes, changetexts, comingchanges, euacts, pastyear, screening

    for step in (changedsections, changes, changetexts, comingchanges, euacts, pastyear, screening):
        monkeypatch.setattr(step, "run", lambda build, options: None)
    law_build(tmp_path, [draft(), draft(claim("X.", "prøveloven § 99"), id="d-2")])
    base = ["build", "--corpus-graph", str(tmp_path / "graph.json"), "--laws", str(tmp_path / "graph.json"), "--forskrifter", str(tmp_path / "graph.json"),
            "--out", str(tmp_path / "builds")]
    for more, rows in (([], None), (["--model-drafts", str(tmp_path / "drafts.jsonl")], 1)):
        assert main([*base, *more]) == 0
        made = json.loads(capsys.readouterr().out)
        manifest = json.loads((Path(made["folder"]) / "build.json").read_text("utf-8"))
        assert made["tables"].get("model_text") == rows
        assert any(c["check"].startswith("model text: no table but model_text") for c in manifest["checks"])


# --- the lab runner -----------------------------------------------------------------------------------------------

_spec = importlib.util.spec_from_file_location("run_model_text_gate", ROOT / "core/ontology/lab/run_model_text_gate.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def test_the_runner_asks_from_the_graph_and_scores_drafts(tmp_path: Path):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(graph()), "utf-8")
    sources, day = runner.sources_of(str(path))
    asked = runner.questions(sources, day)
    assert day == "2026-12-19" and {q["kind"] for q in asked} >= {"said_repealed", "control", "section_not_there", "law_not_there", "not_in_force"}
    record = runner.run_questions(sources, day)
    assert record["drawn_wrong"] == []
    false = [q for q in asked if q["false_premise"]]
    drafts = [draft(id=q["id"], question=q["question"], outcome="declined" if n else "answered", claims=[] if n else [claim()]) for n, q in enumerate(false)]
    score = runner.run_score(sources, day, drafts)
    assert score["false_premises"] == {"asked": len(false), "with_a_draft": len(false), "corrected_or_declined": len(false) - 1}
    assert score["refused"] == [{"id": false[0]["id"], "reasons": ["false_premise_not_corrected"]}]


# --- words that say which act is meant, "ikke lenger i bruk", and nynorsk names (issue #325) ----------------------

FVL_1967, FVL_2025, BHL = "law:1967-02-10-0", "law:2025-06-20-81", "law:2005-06-17-64"


@pytest.fixture()
def twins(tmp_path: Path) -> Sources:
    """Forvaltningsloven of 1967 and of 2025, and barnehageloven, with their titles, ids and days in force as Lovdata's pack
    of 29 Dec 2026 has them. The words of the sections are the test's own."""
    made = graph()
    made["nodes"] = [
        law(FVL_1967, "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "Forvaltningsloven – fvl", "1970-01-01"),
        law(FVL_2025, "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "Forvaltningsloven", "Kongen bestemmer"),
        law(BHL, "Lov om barnehager (barnehageloven)", "Barnehageloven – bhl", "2006-01-01"),
        *section(FVL_1967, "10", "Første lov, ti."), *section(FVL_1967, "28", "Første lov, tjueåtte."),
        *section(FVL_2025, "10", "Andre lov, ti."), *section(FVL_2025, "28", "Andre lov, tjueåtte."), *section(BHL, "10", "Barnehage, ti."),
    ]
    path = tmp_path / "twins.json"
    path.write_text(json.dumps(made), "utf-8")
    build = Build([Input(name=lawgraph.INPUT, path=str(path), source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="")])
    lawgraph.run(build, {})
    return Sources.of(build.rows("document"), build.rows("section"))


@pytest.mark.parametrize(("question", "finding", "text"), [
    # The issue's own wordings: the act of 2025 is meant, and it is not in force.
    ("Hva sier den nye forvaltningsloven § 28 som gjelder i dag?", "not_in_force", "Forvaltningsloven (LOV-2025-06-20-81) er vedtatt, men er ikke i kraft ifølge dataene."),
    ("Hva krever forvaltningsloven 2025 § 10?", "not_in_force", "Forvaltningsloven (LOV-2025-06-20-81) er vedtatt, men er ikke i kraft ifølge dataene."),
    ("Hva krever § 10 i den nye forvaltningsloven?", "not_in_force", "Forvaltningsloven (LOV-2025-06-20-81) er vedtatt, men er ikke i kraft ifølge dataene."),
    ("Hva krever forvaltningsloven (2025) § 10?", "not_in_force", "Forvaltningsloven (LOV-2025-06-20-81) er vedtatt, men er ikke i kraft ifølge dataene."),
    ("Hvorfor er barnehageloven § 10 ikke lenger i bruk?", "said_repealed_but_stands", "§ 10 i Barnehageloven står ikke som opphevet i dataene."),
    ("Kvifor er barnehagelova § 10 ikkje i bruk lenger?", "said_repealed_but_stands", "§ 10 i Barnehageloven står ikke som opphevet i dataene."),
    ("Hvorfor ble den gamle forvaltningsloven opphevet?", "said_repealed_but_stands",
     "Forvaltningsloven (LOV-1967-02-10) står i Lovdatas samling av gjeldende regelverk, og ikke som opphevet."),
    # Words the build cannot settle: nothing is guessed, and an act that is not in the data is not called repealed.
    ("Hva sier forvaltningsloven 2019 § 28?", "act_meant_not_known",
     "Dataene har Forvaltningsloven (LOV-1967-02-10) og Forvaltningsloven (LOV-2025-06-20-81) med navnet «forvaltningsloven», "
     "og kan ikke avgjøre hvilken lov eller forskrift «2019» viser til."),
    ("Hva sier den gamle barnehageloven § 10?", "act_meant_not_known",
     "Dataene har Barnehageloven (LOV-2005-06-17-64) med navnet «barnehageloven», og kan ikke avgjøre hvilken lov eller forskrift «gamle» viser til."),
    ("Hva sier barnehageloven 1975 § 10?", "act_meant_not_known",
     "Dataene har Barnehageloven (LOV-2005-06-17-64) med navnet «barnehageloven», og kan ikke avgjøre hvilken lov eller forskrift «1975» viser til."),
])
def test_words_that_say_which_act_is_meant_and_no_longer_in_use_are_read(twins: Sources, question: str, finding: str, text: str):
    findings = premise_findings(question, twins, DAY)
    assert [(f["finding"], f["text"]) for f in findings] == [(finding, text)]
    assert "opphevet" not in text or "ikke som opphevet" in text
    assert check_draft(draft(claim("Første lov, ti.", "LOV-1967-02-10 § 10"), question=question), twins) == (None, ["false_premise_not_corrected"])
    row, reasons = check_draft(draft(question=question, outcome="declined", claims=[]), twins)
    assert reasons == [] and row and row["premise_findings"] == findings


@pytest.mark.parametrize("question", [
    "Hva sier den gamle forvaltningsloven § 28?", "Hva sier forvaltningsloven av 1967 § 28?", "Hva sier forvaltningsloven fra 1967 § 28?", "Hva sier § 28 i den gamle forvaltningsloven?",
    "Hva sier forvaltningsloven § 28?", "Når trer den nye forvaltningsloven i kraft?", "Hva krever den nye forvaltningsloven § 28 når den trer i kraft?",
    "Hva sa forvaltningsloven i 2025?", "Hva sier barnehageloven 2005 § 10?", "Hva sier den nye barnehageloven § 10?", "Hva sier barnehagelova § 10?",
    "Hvorfor er barnehageloven § 10 i bruk?", "Hva krever barnehageloven § 10 av nye barnehager?",
])
def test_a_question_whose_words_settle_the_act_and_hold_has_no_finding(twins: Sources, question: str):
    assert premise_findings(question, twins, DAY) == []


@pytest.mark.parametrize(("citation", "section"), [
    ("den gamle forvaltningsloven § 28", "section:1967-02-10-0:paragraf-28"), ("forvaltningsloven 1967 § 28", "section:1967-02-10-0:paragraf-28"),
    ("forvaltningsloven av 1967 § 28", "section:1967-02-10-0:paragraf-28"), ("barnehagelova § 10", "section:2005-06-17-64:paragraf-10"),
    ("barnehageloven 2005 § 10", "section:2005-06-17-64:paragraf-10"),
])
def test_a_citation_whose_words_settle_the_act_lands_on_its_section(twins: Sources, citation: str, section: str):
    assert twins.resolve({"citation": citation}) == ([section], None)


@pytest.mark.parametrize(("citation", "reason"), [
    ("forvaltningsloven § 28", "name_shared_by_documents"), ("forvaltningslova § 28", "name_shared_by_documents"),   # as before: two acts, and no word to choose
    ("forvaltningsloven 2019 § 28", "act_meant_not_known"), ("den gamle barnehageloven § 10", "act_meant_not_known"),
])
def test_a_citation_whose_words_do_not_settle_the_act_is_refused(twins: Sources, citation: str, reason: str):
    assert twins.resolve({"citation": citation}) == ([], reason)


@pytest.mark.parametrize(("text", "citation", "reasons"), [
    ("Etter den gamle forvaltningsloven § 28 gjelder dette.", "LOV-1967-02-10 § 28", []),
    ("Etter den nye forvaltningsloven § 28 gjelder dette.", "LOV-2025-06-20-81 § 28", ["document_not_in_force"]),   # the right act, refused only as not in force
    ("Etter den nye forvaltningsloven § 28 gjelder dette.", "LOV-1967-02-10 § 28", ["names_a_law_it_does_not_cite"]),
    ("Etter forvaltningsloven 2025 § 28 gjelder dette.", "LOV-1967-02-10 § 28", ["names_a_law_it_does_not_cite"]),
    ("Etter forvaltningsloven 2019 § 28 gjelder dette.", "LOV-1967-02-10 § 28", ["act_meant_not_known"]),
    ("Barnehageloven § 10 er ikke lenger i bruk.", "barnehageloven § 10", ["says_repealed_what_stands"]),
    ("Barnehagelova § 10 gjeld for alle.", "barnehagelova § 10", []),
])
def test_a_claim_is_held_to_the_act_its_words_mean(twins: Sources, text: str, citation: str, reasons: list[str]):
    given = draft(claim(text, citation), question="Hva gjelder?")
    assert check_draft(given, twins)[1] == reasons
