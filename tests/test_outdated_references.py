"""References in current law to provisions that are gone, and the sentences in Norsk Lovtidend that say an act is repealed (issue #554).

No network. The sentences are those of real acts in Lovdata's open packs, cut down; the small laws below are made for these
tests, with the markup the packs have.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lovtidend import repeals
from lovtidend.__main__ import main, run_repeals
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.steps import outdatedreferences as step
from ogl_publish.tables import Column, Table

from test_lovtidend import _pack
from test_publish import LOVTIDEND


# --- what an act says it repeals -----------------------------------------------------------------------------------

def said(*blocks: str) -> list[str]:
    return [document for document, _ in repeals.said_in(list(blocks))]


@pytest.mark.parametrize("blocks, documents", [
    (["Loven gjelder fra den tid Kongen bestemmer. Fra samme tid oppheves lov 19. juni 2020 nr. 95 om infrastruktur for alternativt drivstoff."], ["law:2020-06-19-95"]),
    (["Forskrift 15. desember 2017 nr. 2105 om offentlege arkiv blir oppheva."], ["forskrift:2017-12-15-2105"]),
    (["Samstundes blir lov 17. juli 1998 nr. 61 om grunnskolen og den vidaregåande opplæringa oppheva."], ["law:1998-07-17-61"]),
    (["Følgende lover oppheves:", "Lov 19. mai 1933 nr. 11 om særavgifter (særavgiftsloven).", "2. Lov 19. juni 1959 nr. 2 om avgifter vedrørende motorkjøretøyer og båter."],
     ["law:1933-05-19-11", "law:1959-06-19-2"]),
    (["Følgende lover oppheves:", "Almindelig borgerlig Straffelov (Straffeloven) 22. mai 1902 nr. 10."], ["law:1902-05-22-10"]),
    (["Følgende lover oppheves:", "Lov 21. februar 1930 om skifte."], ["law:1930-02-21-0"]),                                    # a law without a number
    (["Fra samme dato oppheves", "forskrift 27. januar 2011 nr. 999 om studier ved NLA Høgskolen"], ["forskrift:2011-01-27-999"]),   # a list without a colon
    (["Fra samme tid oppheves forskrift 28. juni 2001 nr. 765 om habilitering og forskrift 23. desember 2004 nr. 1837 om individuell plan."],
     ["forskrift:2001-06-28-765", "forskrift:2004-12-23-1837"]),
    (["Fra samme tid oppheves forskrift 4. juli 1991 nr. 454 om registeret, gitt med hjemmel i lov 17. juni 1966 nr. 12 om folketrygd § 18-2."], ["forskrift:1991-07-04-454"]),
    (["Følgende forskrift oppheves:", "Forskrift 20. november 1976 nr. 2 om unntak fra plikten til å sørge for oppholdsrom for dyr."], ["forskrift:1976-11-20-2"]),
])
def test_an_act_repealed_whole_is_read(blocks, documents):
    assert said(*blocks) == documents


@pytest.mark.parametrize("blocks", [
    ["Fra 1. juli 2009 oppheves kapittel VIIa i plan- og bygningsloven av 14. juni 1985 nr. 77."],
    ["Fra samme tidspunkt oppheves plan- og bygningsloven 14. juni 1985 nr. 77 kapittel VIII til XXI."],
    ["Fra samme tidspunkt oppheves forskrift 28. oktober 2011 nr. 1058 om internkontroll etter vassdragslovgivningen (IK-vassdrag) § 12."],
    ["§ 5a i forskrift av 15. oktober 1991 nr. 709 om redningsredskaper oppheves."],
    ["Forskrift 5. oktober 1983 nr. 4605 om motorseilfly (BSL D 4-6) punkt 2 andre ledd oppheves."],
    ["Fra samme dato oppheves forskrift av 15. oktober 1991 nr. 712 om bygging av fiskefartøy, for så vidt gjelder nye fartøy."],
    ["Fra samme tid oppheves forskrift 21. januar 2008 nr. 57 om forenklet anvendelse, med unntak av § 5-2."],
    ["Forskriften trer i kraft straks. Lov 1. april 2005 nr. 15 om universiteter og høyskoler oppheves ikke."],
    ["Følgende forskriftsbestemmelser oppheves:", "Forskrift 2. mai 1997 nr. 423 om nydyrking § 8"],
    ["Fra 1. januar 1991 oppheves forskrifter og bestemmelser gitt i medhold av lov av 27. juli 1956 om utlendingers adgang til riket."],
    ["Da lov 19. juni 2009 nr. 100 om naturens mangfold trådte i kraft, ble flere av bestemmelsene i viltloven opphevet."],
    ["Lov 5. juni 1981 nr. 42 om stillinger trer i kraft straks.", "Forskrift 5. juni 1982 nr. 43 om stillinger skal lyde:"],
])
def test_a_part_of_an_act_and_an_act_named_on_the_way_are_not(blocks):
    assert said(*blocks) == []


def test_only_the_regulation_goes_when_its_title_names_laws():
    text = "Forskrift av 9. november 1998 nr. 1061 om overgangsregler til lov av 13. juni 1997 nr. 44 om aksjeselskaper og lov av 13. juni 1997 nr. 45 om allmennaksjeselskaper oppheves."
    assert said(text) == ["forskrift:1998-11-09-1061"]


def test_the_words_kept_always_have_the_verb():
    listed = ", ".join(f"forskrift {day}. mai 1990 nr. {day} om noe som har en ganske lang tittel" for day in range(1, 15))
    found = list(repeals.said_in([f"Samtidig oppheves {listed} og forskrift 16. mai 1990 nr. 16 om resten."]))
    assert len(found) == 15 and all("oppheves" in words and len(words) <= repeals.LONGEST + 5 for _, words in found)


def act(legacy: str, title: str, body: str) -> str:
    return (f'<html><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="title">{title}</dd><dd class="dateInForce">2022-01-01</dd></dl></header>'
            f'<main class="documentBody">{body}</main></body></html>')


ACTS = {
    "lti/2021/nl-20211210-001.xml": (act("LOV-2021-12-10-1", "Lov om nye ting", '<article class="change" data-repeal-part="lov/1990-01-05-5"><article class="legalP">Fra samme tid oppheves '
                                         'lov 5. januar 1990 nr. 5 om gamle ting.</article></article><article class="change" data-repeal-part="lov/1991-01-05-6/§3"><p>§ 3 oppheves.</p></article>'), 1),
    "lti/2021/sf-20211211-0002.xml": (act("FOR-2021-12-11-2", "Forskrift om nye ting", '<article class="legalP">Følgende forskrifter oppheves:<ul><li><article class="legalP">Forskrift 6. januar 1990 nr. 7 '
                                          'om gamle ting</article></li></ul></article>'), 1),
}


@pytest.fixture()
def repeals_file(tmp_path: Path) -> Path:
    manifest = run_repeals(tmp_path / "repeals", [_pack(tmp_path / "lovtidend-avd1-2021.tar.bz2", ACTS)], "2026-12-23T00:00:00Z")
    assert manifest["ok"] and manifest["by_how"] == {"marking": 1, "sentence": 1}
    return tmp_path / "repeals" / "repeals.jsonl"


def test_the_connector_writes_one_record_per_act_and_document(repeals_file, tmp_path):
    rows = [json.loads(line) for line in repeals_file.read_text("utf-8").splitlines()]
    assert [(r["act"], r["document"], r["how"]) for r in rows] == [("forskrift:2021-12-11-2", "forskrift:1990-01-06-7", "sentence"), ("law:2021-12-10-1", "law:1990-01-05-5", "marking")]
    assert all("oppheves" in r["words"] and r["provenance"]["pack_sha256"] and r["date_in_force_raw"] == "2022-01-01" for r in rows)
    none = _pack(tmp_path / "none.tar.bz2", {"lti/2021/nl-20211210-001.xml": (act("LOV-2021-12-10-1", "Lov", "<p>Ingenting.</p>"), 1)})
    assert main(["repeals", "--pack", str(none), "--out", str(tmp_path / "x")]) == 1


# --- the sections that cite what is gone ----------------------------------------------------------------------------

def section(law: str, number: str, body: str, title: str = "Om noe", more: str = "", ledd: int = 1) -> str:
    paragraphs = f'<article class="legalP">{body}</article>' + '<article class="legalP">Mer.</article>' * (ledd - 1) if body else ""
    return (f'<article class="legalArticle" data-lovdata-URL="NL/{law}/§{number}" data-name="§{number}" id="paragraf-{number}"><h2 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ {number}</span>. <span class="legalArticleTitle">{title}</span></h2>{paragraphs}{more}</article>')


def document(law: str, title: str, *sections: str) -> str:
    return f'<html lang="nb"><body><header><dl><dd class="refid">{law}</dd><dd class="title">{title}</dd></dl></header><main class="documentBody">{"".join(sections)}</main></body></html>'


def link(address: str, words: str) -> str:
    return f'<a href="{address}">{words}</a>'


A, B, R = "lov/2001-01-01-1", "lov/2002-02-02-2", "forskrift/2003-03-03-3"
LAWS = {
    "nl/nl-20010101-001.xml": document(
        A, "Lov om siteringer",
        section(A, "1", f"Dette følger av {link(B + '/§2', 'loven § 2')} og {link(B + '/§2/ledd/1', '§ 2 første ledd')}."),
        section(A, "2", f"Kommunen skal følge {link('lov/1990-01-05-5/§4', 'lov 5. januar 1990 nr. 5 § 4')}.<sup class=\"footnotereference\" data-unique-footnote-counter=\"1\">1</sup>"),
        section(A, "3", f"Se {link('lov/1980-01-01-9', 'lov 1. januar 1980 nr. 9')}."),
        section(A, "4", f"Loven avløser {link('lov/1990-01-05-5', 'lov 5. januar 1990 nr. 5')}, som gjaldt før.", title="Overgangsregler"),
        section(A, "5", f"Reglene i {link('lov/1990-01-05-5', 'tingloven')} gjelder."),
        section(A, "6", f"Se {link(B + '/§9', '§ 9')}, {link(B + '/§1/ledd/3', '§ 1 tredje ledd')} og {link(B + '/§1/ledd/1', '§ 1')}."),
        section(A, "7", "", title="(Opphevet)", more=f'<article class="changesToParent">Opphevet ved {link("lov/1990-01-05-5", "lov 5 jan 1990 nr. 5")}.</article>'),
        '<article class="footnotes"><article class="footnote" data-unique-footnote-counter="1">1 Inkurie. Nå lov om nye ting.</article></article>'),
    "nl/nl-20020202-002.xml": document(
        B, "Lov om det siterte", section(B, "1", "Her er ett ledd.", ledd=2),
        section(B, "2", "", title="(Opphevet)", more='<article class="changesToParent">Endret ved lov 1 jan 2010 nr. 1, opphevet ved lov 2 feb 2020 nr. 2.</article>'),
        section(B, "3", "", title="(Opphevet)", more='<article class="changesToParent">Endret ved lov 1 jan 2010 nr. 1.</article>')),
}
REGULATIONS = {
    "sf/sf-20030303-0003.xml": document(R, "Forskrift om siteringer", section(R, "1", f"Se {link('forskrift/1990-01-06-7', 'forskrift 6. januar 1990 nr. 7')} og {link(B + '/§9', '§ 9')}."),
                                        section(R, "2", f"Se {link(B + '/§3', '§ 3')}.")),
}
DOCUMENT = Table(name="document", description="d", key=("id",), columns=(Column("id"), Column("source_path"), Column("title")))
SECTION = Table(name="section", description="s", key=("id",), columns=(Column("id"), Column("title"), Column("text")))
FEW = {"fewest_repeals": 1, "fewest_links": 1}


def made(tmp_path: Path, repeals_file: Path, checks: list[dict] | None = None) -> Build:
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata")
    build = Build([Input(name="laws_pack", path=str(_pack(tmp_path / "laws.tar.bz2", {k: (v, 1) for k, v in LAWS.items()})), **lovdata),
                   Input(name="regulations_pack", path=str(_pack(tmp_path / "regs.tar.bz2", {k: (v, 1) for k, v in REGULATIONS.items()})), **lovdata),
                   Input(name=step.INPUT, path=str(repeals_file), **LOVTIDEND, content_sha256=step.records_sha256(repeals_file), sha256_covers=step.COVERS)])
    build.add(DOCUMENT, [{"id": step.document_of(k)[0], "source_path": None, "title": "Lov"} for k in (A, B, R)])
    if checks is not None:
        path = tmp_path / "checks.jsonl"
        path.write_text("".join(json.dumps(c) + "\n" for c in checks), "utf-8")
        build.inputs.append(Input(name=step.CHECKS, path=str(path), source="this project's checks", licence="Apache-2.0", licence_verified=False, attribution="Prosjektet"))
        build.input_sha256[step.CHECKS] = "0" * 64
    build.add(SECTION, [{"id": f"section:{k.split('/')[1]}:paragraf-{n}", "title": "Om noe", "text": "Kommunen skal." if (k, n) == (A, 2) else "Tekst."} for k, numbers in ((A, range(1, 8)), (B, (1, 2, 3)), (R, (1, 2))) for n in numbers])
    return build


@pytest.fixture()
def rows(tmp_path, repeals_file) -> dict:
    build = made(tmp_path, repeals_file)
    step.run(build, FEW)
    assert [c for c in build.checks if not c["passed"]] == []
    build.write(tmp_path / "builds")  # the checks every table gets pass too
    return {(r["section_id"].split(":", 1)[1], r["kind"]): r for r in build.rows("outdated_reference")} | {"notes": build.notes["outdated_references"]}


def test_a_repealed_section_is_one_row_with_the_note_that_says_so(rows):
    row = rows["2001-01-01-1:paragraf-1", "section_repealed"]
    assert row["links"] == 2 and row["cited_paths"] == [B + "/§2", B + "/§2/ledd/1"] and row["cited_section_id"] == "section:2002-02-02-2:paragraf-2"
    assert row["evidence"] == {"from": "note_under_the_section", "words": "Endret ved lov 1 jan 2010 nr. 1, opphevet ved lov 2 feb 2020 nr. 2."}
    assert row["set_aside"] is None and row["review_status"] == "unreviewed"
    # A note that names only changes says nothing of a repeal: the heading does.
    assert rows["2003-03-03-3:paragraf-2", "section_repealed"]["evidence"] == {"from": "heading", "words": "§ 3. (Opphevet)"}


def test_a_document_is_called_repealed_only_when_an_act_says_so(rows):
    row = rows["2001-01-01-1:paragraf-2", "document_repealed"]
    assert (row["evidence"]["act_id"], row["evidence"]["how"]) == ("law:2021-12-10-1", "marking") and "oppheves" in row["evidence"]["words"]
    assert row["lovdata_footnotes"] == ["1 Inkurie. Nå lov om nye ting."] and row["cited_document_id"] == "law:1990-01-05-5" and row["cited_section_id"] is None
    missing = rows["2001-01-01-1:paragraf-3", "document_not_in_packs"]
    assert missing["evidence"] is None and missing["cited_document_id"] == "law:1980-01-01-9"
    assert rows["2003-03-03-3:paragraf-1", "document_repealed"]["evidence"]["act_id"] == "forskrift:2021-12-11-2"


def test_what_the_words_explain_is_kept_apart(rows):
    assert rows["2001-01-01-1:paragraf-4", "document_repealed"]["set_aside"] == "old_law_on_purpose"
    assert rows["2001-01-01-1:paragraf-5", "document_repealed"]["set_aside"] == "name_only"
    assert step.set_aside("document_repealed", "Se lov 1990 nr. 5", "lov 1990 nr. 5", "§ 1", "Instruks", "ins/sf-20030303-0003.xml") == "decision"
    assert rows["notes"]["set_aside"] == {"name_only": 1, "old_law_on_purpose": 1} and rows["notes"]["reviewed"] == 0


def test_a_number_that_is_not_there_is_not_called_repealed(rows):
    assert rows["2001-01-01-1:paragraf-6", "section_not_found"]["evidence"] is None and rows["2001-01-01-1:paragraf-6", "ledd_not_found"]["cited_paths"] == [B + "/§1/ledd/3"]
    assert ("2003-03-03-3:paragraf-1", "section_not_found") not in rows  # not read for regulations that cite
    assert not any(key[0].endswith("2001-01-01-1:paragraf-7") for key in rows)  # a link in a change note is not the text in force


def test_a_row_called_repealed_without_the_words_stops_the_build(tmp_path, repeals_file, monkeypatch):
    whole = step.find

    def without_words(files, said):
        found, count = whole(files, said)
        return [{**r, "evidence": None} for r in found], count

    monkeypatch.setattr(step, "find", without_words)
    build = made(tmp_path, repeals_file)
    step.run(build, FEW)
    with pytest.raises(BuildFailed, match="every row called repealed has the words that say so"):
        build.write(tmp_path / "builds")


def test_packs_that_were_not_read_whole_stop_the_build(tmp_path, repeals_file):
    build = made(tmp_path, repeals_file)
    step.run(build, {})
    assert {c["check"].split(": ")[1] for c in build.checks if not c["passed"]} == {"Lovtidend's packs were read whole", "the links of both packs were read"}


# --- what somebody has checked, with proof (issue #559) --------------------------------------------------------------

def checked(row: dict, **other) -> dict:
    return {"reference_id": row["id"], "section_id": row["section_id"], "cited_document_id": row["cited_document_id"], "answer": "outdated", "source": "https://lovdata.no/dokument/LTI/lov/2021-12-10-1",
            "source_says": "Fra samme tid oppheves lov 5. januar 1990 nr. 5.", "report": "https://github.com/yazzamanz/opengovernancelab/issues/1", "checked_on": "2026-12-24", **other}


def with_checks(tmp_path, repeals_file, checks: list[dict]) -> Build:
    build = made(tmp_path, repeals_file, checks)
    step.run(build, FEW)
    return build


def test_checks_that_disagree_are_both_kept_and_the_row_stays_unreviewed(tmp_path, repeals_file, rows):
    row = rows["2001-01-01-1:paragraf-2", "document_repealed"]
    build = with_checks(tmp_path, repeals_file, [checked(row), checked(row, answer="right", report="https://github.com/yazzamanz/opengovernancelab/issues/2"), checked(row, reference_id="outdated:" + "0" * 20)])
    assert [c for c in build.checks if not c["passed"]] == []
    assert sorted(c["answer"] for c in build.rows("outdated_reference_check")) == ["outdated", "right"]
    notes = build.notes["outdated_references"]
    assert (notes["checked"], notes["checks_of_rows_that_are_gone"], notes["reviewed"]) == (1, 1, 0)   # a row the law has put in order takes its check with it
    assert {r["review_status"] for r in build.rows("outdated_reference")} == {"unreviewed"}
    build.write(tmp_path / "with")


@pytest.mark.parametrize("wrong, words", [
    ({"answer": "feil"}, "answer is not"), ({"source": "https://lovdata.no/"}, "source is not"), ({"source": "http://lovdata.no/a"}, "source is not"), ({"source_says": " "}, "the fields are not"),
    ({"report": "https://github.com/else/where/issues/1"}, "report is not"), ({"checked_on": "i dag"}, "checked_on is not"), ({"cited_document_id": "law:1999-01-01-1"}, "another reference"),
    ({"checked_by": "Kari"}, "the fields are not")])
def test_a_check_without_its_proof_or_with_a_field_of_its_own_stops_the_build(tmp_path, repeals_file, rows, wrong, words):
    build = with_checks(tmp_path, repeals_file, [checked(rows["2001-01-01-1:paragraf-2", "document_repealed"], **wrong)])
    with pytest.raises(BuildFailed, match=words):
        build.write(tmp_path / "with")


def test_the_file_of_checks_in_the_repository_can_be_read():
    path = Path(__file__).parents[1] / "core/publish/checks/outdated_references.jsonl"
    assert [step._faults(json.loads(line), None) for line in path.read_text("utf-8").splitlines() if line.strip()] in ([], [[]] * len(path.read_text("utf-8").splitlines()))


def test_the_sample_is_drawn_among_the_rows_not_set_aside_and_does_not_rest_on_what_they_say(rows, monkeypatch, tmp_path, repeals_file):
    listed = [r for k, r in rows.items() if k != "notes"]
    assert all(r["in_sample"] == (r["set_aside"] is None) for r in listed)   # fewer than a hundred: all of them
    monkeypatch.setattr(step, "SAMPLE", 2)
    build = with_checks(tmp_path, repeals_file, [])
    left = sorted(r["id"] for r in build.rows("outdated_reference") if not r["set_aside"])
    assert sorted(r["id"] for r in build.rows("outdated_reference") if r["in_sample"]) == left[:2]


def test_a_row_says_whether_its_section_mentions_a_kommune(rows):
    assert [k[0] for k, r in rows.items() if k != "notes" and r["mentions_kommune"]] == ["2001-01-01-1:paragraf-2"]


@pytest.mark.parametrize("text, mentions", [
    ("Kommunen skal gi hjelp.", True), ("Forskrift om kommunale avgifter", True), ("fylkeskommunens ansvar", True), ("vertskommunen", True), ("etter kommuneloven § 5-1", True), ("Kommunar og fylke", True),
    ("elektronisk kommunikasjon", False), ("Nasjonal kommunikasjonsmyndighet", False), ("kommunikasjonskontroll og telekommunikasjonsutstyr", False), ("slik at de kan kommunisere", False),
    ("Kommunal- og moderniseringsdepartementet fastsetter", False), ("Kommunal- og distriktsdepartementet", False), ("Kommunaldepartementet", False),
    ("Kommunal- og moderniseringsdepartementet kan pålegge kommunen", True),
])
def test_a_word_that_only_begins_like_kommune_and_a_ministry_do_not_count(text, mentions):
    assert step.mentions_kommune(text) is mentions
