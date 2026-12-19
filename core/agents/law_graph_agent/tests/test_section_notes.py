"""The notes under parts of a law that name the acts which changed them. Made-up pack, no network."""

from __future__ import annotations

import io
import json
import tarfile

import pytest

from law_graph_agent import section_notes


def _law(dokid, legacy, title, body, language="nb"):
    return (f'<html lang="{language}"><head><title>{title}</title></head><body><header class="documentHeader">'
            f'<dl class="data-document-key-info"><dd class="dokid">{dokid}</dd><dd class="legacyID">{legacy}</dd>'
            f'<dd class="title">{title}</dd><dd class="titleShort">{title}</dd></dl></header>'
            f'<main class="documentBody" id="dokument">{body}</main></body></html>')


def _section(number, anchor, note=""):
    return (f'<article class="legalArticle" id="{anchor}"><h3 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ {number}</span></h3>'
            f'<article class="legalP" id="{anchor}-ledd-1">Tekst.</article>{note}</article>')


def _note(inner):
    return f'<article class="changesToParent">{inner}</article>'


NOTE_1 = _note('Endra ved lover <a href="lov/2006-06-09-17">9 juni 2006 nr. 17</a>, <a href="lov/2007-06-29-92">29 juni 2007 nr. 92</a> '
               '(ikr. 1 juli 2007 iflg. <a href="forskrift/2007-06-29-757">res. 29 juni 2007 nr. 757</a>), '
               '<a href="lov/2006-06-09-17">9 juni 2006 nr. 17</a>.')
NOTE_2 = _note('Tilføyd ved lov <a href="lov/2015-06-19-75">19 juni 2015 nr. 75</a>, jf. <a href="lov/1967-02-10/§28">fvl. § 28</a>, '
               '<a href="HIST/lov/2003-07-04-84-20150801">tidligere versjon</a>, <a href="eu/32016r0679">forordning</a>, '
               '<a href="traktat/1950-11-04-1">EMK</a>, <a href="forarbeid/inns-o-127-200203">Innst.</a>, <a href="noe/rart">rart</a>.')
BODY = (_section("1-1", "kapittel-1-paragraf-1", NOTE_1) + _section("1-2", "kapittel-1-paragraf-2", NOTE_2)
        + _section("1-3", "kapittel-1-paragraf-3")
        + '<section class="section" id="kapittel-2"><h2>Kapittel 2</h2>'
        + _section("2-1", "kapittel-2-paragraf-1")
        + _note('Kapitlet tilføyd ved lov <a href="lov/2022-06-10-39">10 juni 2022 nr. 39</a>.') + '</section>'
        + _note('Lovens tittel endret ved lov <a href="lov/2001-06-15-79">15 juni 2001 nr. 79</a>.'))
FILES = {
    "nl/nl-20030704-084.xml": _law("NL/lov/2003-07-04-84", "LOV-2003-07-04-84", "Privatskolelova", BODY),
    "nl/nl-20200101-001.xml": _law("NL/lov/2020-01-01-1", "LOV-2020-01-01-1", "Lov uten noter", _section("1", "paragraf-1")),
}


def _pack(path, files):
    with tarfile.open(path, "w:bz2") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name=name)
            info.size, info.mtime = len(data), 1781000000
            archive.addfile(info, io.BytesIO(data))
    return path


@pytest.fixture
def out(tmp_path):
    manifest = section_notes.run(tmp_path / "out", _pack(tmp_path / "gjeldende-lover.tar.bz2", FILES), "2026-12-19T00:00:00Z")
    read = lambda name: [json.loads(line) for line in (tmp_path / "out" / name).read_text().splitlines()]
    return manifest, read("section_notes.jsonl"), read("section_amendment_links.jsonl")


def test_every_note_is_a_record_with_its_text_and_the_part_it_stands_under(out):
    manifest, notes, _ = out
    assert [(n["parent_kind"], n["parent_anchor"], n["parent_node"]) for n in notes] == [
        ("section", "kapittel-1-paragraf-1", "section:2003-07-04-84:kapittel-1-paragraf-1"),
        ("section", "kapittel-1-paragraf-2", "section:2003-07-04-84:kapittel-1-paragraf-2"),
        ("chapter", "kapittel-2", None),
        ("document", "dokument", "law:2003-07-04-84")]
    assert notes[0]["text"].startswith("Endra ved lover 9 juni 2006 nr. 17") and notes[0]["starts"] == "Endra ved"
    assert notes[0]["id"] == "section_note:2003-07-04-84:1" and notes[0]["law"] == "law:2003-07-04-84"
    assert manifest["notes"] == 4 and manifest["laws_with_notes"] == 1 and manifest["pack"]["files"] == 2
    assert manifest["notes_by_parent_kind"] == {"chapter": 1, "document": 1, "section": 2}
    assert manifest["notes_whose_parent_is_not_in_the_graph_by_kind"] == {"chapter": 1} and manifest["ok"]


def test_a_link_goes_from_the_part_to_each_act_the_note_names_and_to_nothing_else(out):
    manifest, _, links = out
    assert [(l["from"].rsplit(":", 1)[-1], l["to"], l["note_starts"]) for l in links] == [
        ("kapittel-1-paragraf-1", "law:2006-06-09-17", "Endra ved"),  # named twice in the note, one link
        ("kapittel-1-paragraf-1", "law:2007-06-29-92", "Endra ved"),
        ("kapittel-1-paragraf-2", "law:2015-06-19-75", "Tilføyd ved"),
        ("2003-07-04-84", "law:2001-06-15-79", "Lovens tittel")]
    first = links[0]
    assert first["type"] == "HAR_ENDRINGSLOV" and first["link_class"] == "asserted" and first["method"] == "source_asserted"
    assert first["asserted_by"] == "lovdata" and first["confidence"] is None and first["evidence"].startswith("Endra ved lover")
    assert first["id"] == section_notes.link_id(first["from"], first["to"]) and len(first["id"]) == 25
    targets = {l["to"] for l in links}
    assert not any(t.startswith("forskrift:") for t in targets)  # a commencement order is not an amending act
    assert "law:1967-02-10-0" not in targets  # a link to a section of another law is a reference, not an amending act
    assert "law:2022-06-10-39" not in targets  # the note stands under a chapter, which is not matched to a graph node
    assert manifest["amendment_links"] == 4 and manifest["amending_acts"] == 4 and manifest["parts_with_an_amendment_link"] == 3


def test_what_a_note_links_to_is_sorted_by_kind_and_only_current_documents_get_a_target(out):
    manifest, notes, _ = out
    assert [(l["kind"], l["target"], l["part"]) for l in notes[1]["links"]] == [
        ("law", "law:2015-06-19-75", None), ("law", "law:1967-02-10-0", "/§28"), ("historic", None, None),
        ("eu", None, None), ("treaty", None, None), ("preparatory_work", None, None), ("other", None, None)]
    assert [(l["kind"], l["target"]) for l in notes[0]["links"]][2] == ("regulation", "forskrift:2007-06-29-757")
    assert manifest["links_in_notes_by_kind"] == {"eu": 1, "historic": 1, "law": 7, "other": 1, "preparatory_work": 1,
                                                  "regulation": 1, "treaty": 1}
    assert manifest["law_links_that_name_a_part_of_the_act"] == 1


def test_two_notes_under_one_part_that_name_the_same_act_give_one_link_with_both_notes(tmp_path):
    body = ('<article class="legalArticle" id="paragraf-1"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h3>'
            '<article class="legalP" id="paragraf-1-ledd-1">Tekst.</article>'
            + _note('Endret ved lov <a href="lov/2010-01-01-1">1 jan 2010 nr. 1</a>.')
            + _note('Endret ved lov <a href="lov/2010-01-01-1">1 jan 2010 nr. 1</a>.') + '</article>')
    pack = _pack(tmp_path / "p.tar.bz2", {"nl/nl-20000101-001.xml": _law("NL/lov/2000-01-01-1", "LOV-2000-01-01-1", "Lov", body)})
    manifest = section_notes.run(tmp_path / "out", pack, "x")
    (link,) = [json.loads(line) for line in (tmp_path / "out" / "section_amendment_links.jsonl").read_text().splitlines()]
    assert link["notes"] == ["section_note:2000-01-01-1:1", "section_note:2000-01-01-1:2"] and manifest["ok"]


def test_a_note_under_an_element_the_reader_does_not_know_fails_the_run(tmp_path):
    body = _section("1", "paragraf-1") + '<div class="noeNytt" id="x">' + _note('Endret ved lov <a href="lov/2010-01-01-1">x</a>.') + '</div>'
    pack = _pack(tmp_path / "p.tar.bz2", {"nl/nl-20000101-001.xml": _law("NL/lov/2000-01-01-1", "LOV-2000-01-01-1", "Lov", body)})
    manifest = section_notes.run(tmp_path / "out", pack, "x")
    assert manifest["failures"] == ["note_under_an_unknown_kind_of_element"] and not manifest["ok"]
    assert manifest["notes_under_an_unknown_kind_of_element"] == ["section_note:2000-01-01-1:1"] and manifest["amendment_links"] == 0


def test_two_files_for_one_law_give_the_notes_of_one_file(tmp_path):
    files = {"nl/nl-18140517-000-nn.xml": _law("NL/lov/1814-05-17", "LOV-1814-05-17", "Grunnlova", _section("1", "paragraf-1", _note('Endra ved <a href="lov/2014-05-27-1">x</a>.')), "nn"),
             "nl/nl-18140517-000.xml": _law("NL/lov/1814-05-17", "LOV-1814-05-17", "Grunnloven", _section("1", "paragraf-1", _note('Endret ved <a href="lov/2014-05-27-2">y</a>.')))}
    manifest = section_notes.run(tmp_path / "out", _pack(tmp_path / "p.tar.bz2", files), "x")
    assert manifest["pack"]["same_law_in_two_files"] == [{"law": "law:1814-05-17-0", "kept": "nl/nl-18140517-000.xml",
                                                          "left_out": ["nl/nl-18140517-000-nn.xml"]}]
    (link,) = [json.loads(line) for line in (tmp_path / "out" / "section_amendment_links.jsonl").read_text().splitlines()]
    assert link["to"] == "law:2014-05-27-2" and manifest["notes"] == 1


def test_the_command_line_says_when_the_pack_cannot_be_read(tmp_path, capsys):
    broken = tmp_path / "broken.tar.bz2"
    broken.write_bytes(b"no")
    assert section_notes.main(["--laws", str(broken), "--out", str(tmp_path / "out")]) == 2
    assert "could not be read" in capsys.readouterr().err


def _roles(inner):
    from bs4 import BeautifulSoup
    block = BeautifulSoup(_note(inner), "html.parser").select_one(".changesToParent")
    return [(l["target"], l["role"]) for l in section_notes._links_with_roles(block) if l["kind"] == "law"]


def test_the_role_of_an_act_is_read_from_the_words_before_it():
    act = lambda n: f'<a href="lov/2010-01-0{n}-{n}">x</a>'
    res = '<a href="forskrift/2010-01-01-99">res.</a>'
    assert _roles(f"Endret ved lover {act(1)}, {act(2)} (ikr. 1 juli 2010 iflg. {res}), {act(3)} og {act(4)}.") == [
        ("law:2010-01-01-1", "amending_act"), ("law:2010-01-02-2", "amending_act"), ("law:2010-01-03-3", "amending_act"),
        ("law:2010-01-04-4", "amending_act")]
    assert _roles(f"Tilføyd ved lov {act(1)} som endret ved lov {act(2)}.") == [
        ("law:2010-01-01-1", "amending_act"), ("law:2010-01-02-2", "changed_the_amending_act")]
    assert _roles(f"Endret ved lov {act(1)} (ikr. 1 jan 2011 iflg. lov {act(2)}, endring endret ved lov {act(3)}), {act(4)}.") == [
        ("law:2010-01-01-1", "amending_act"), ("law:2010-01-02-2", "commencement"),
        ("law:2010-01-03-3", "changed_the_amending_act"), ("law:2010-01-04-4", "amending_act")]
    assert _roles(f"Opphevet ved lov {act(1)}, se {act(2)}. Jf. {act(3)}, sjå {act(4)}.") == [
        ("law:2010-01-01-1", "amending_act"), ("law:2010-01-02-2", "reference"), ("law:2010-01-03-3", "reference"),
        ("law:2010-01-04-4", "reference")]
    assert _roles(f"Svarer til {act(1)}.") == [("law:2010-01-01-1", "corresponds_to")]
    assert _roles(f"Endra med lover 14 juni 1956 nr. 3, 8 juni 1979 nr. 43, {act(1)}.") == [("law:2010-01-01-1", "amending_act")]
    assert _roles(f"Endret ved protokoll nr. 14 til EMK ({act(1)}).") == [("law:2010-01-01-1", "not_read")]
    assert _roles(f"Amended by Acts {act(1)} and {act(2)}.") == [("law:2010-01-01-1", "amending_act"), ("law:2010-01-02-2", "amending_act")]


def test_som_endret_ved_lov_in_the_singular_binds_one_act_and_the_list_goes_on():
    def act(date, number):
        return f'<a href="lov/{date}-{number}">x</a>'
    res = '<a href="forskrift/2004-06-25-988">res.</a>'
    # "Endret ved lover 2 mars 1973 nr. 12, 25 juni 2004 nr. 53 (ikr. …) som endret ved lov 17 juni 2005 nr. 84, 19 juni 2026 nr. 45 (i kraft …)"
    line = (f"Endret ved lover {act('1973-03-02', 12)}, {act('2004-06-25', 53)} (ikr. 1 jan 2005 iflg. {res}) som endret ved lov "
            f"{act('2005-06-17', 84)}, {act('2026-06-19', 45)} (i kraft 1 juli 2026 iflg. {res}).")
    assert _roles(line) == [("law:1973-03-02-12", "amending_act"), ("law:2004-06-25-53", "amending_act"),
                            ("law:2005-06-17-84", "changed_the_amending_act"), ("law:2026-06-19-45", "amending_act")]
    line = f"Endret ved lov {act('2006-06-30', 45)} som endret ved lov {act('2007-01-26', 3)}, {act('2014-05-09', 16)} (ikr. 1 juli 2014)."
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "amending_act"]
    line = (f"Tilføyd ved lov {act('2006-06-30', 45)} som endret ved lov {act('2007-01-26', 3)}, {act('2007-06-15', 37)} "
            f"(i kraft 1 jan 2022 iflg. {res}, tidligere § 46).")
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "amending_act"]
    # the plural binds the acts that follow
    line = f"Endret ved lov {act('2006-06-30', 45)} som endret ved lover {act('2007-01-26', 3)} og {act('2007-06-15', 37)}."
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "changed_the_amending_act"]
    # "X og Y" and "X, Y og Z" after the plural all bind, and the list's role comes back after the act that follows "og"
    line = (f"Endret ved lover {act('2005-06-17', 90)} (ikr. 1 jan 2008) som endret ved lover {act('2007-01-26', 3)} og "
            f"{act('2007-12-21', 127)}, {act('2008-06-20', 46)}.")
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "changed_the_amending_act", "amending_act"]
    line = (f"Endret ved lov {act('2005-06-17', 90)} som endret ved lover {act('2007-01-26', 3)}, {act('2007-06-15', 37)} og "
            f"{act('2007-12-21', 127)}, {act('2008-06-20', 46)} og {act('2009-06-19', 50)}.")
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "changed_the_amending_act",
                                                  "changed_the_amending_act", "amending_act", "amending_act"]
    # the first act of the plural written without a link: the linked one after "og" is still bound, the next is not
    line = f"Endret ved lov {act('2005-06-17', 90)} som endret ved lover 26 jan 2007 nr. 3 og {act('2007-12-21', 127)}, {act('2008-06-20', 46)}."
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "amending_act"]
    # the singular with its act written without a link: the next link goes on with the list
    line = f"Endret ved lov {act('2005-06-17', 90)} som endret ved lov 26 jan 2007 nr. 3, {act('2008-06-20', 46)}."
    assert [role for _, role in _roles(line)] == ["amending_act", "amending_act"]
    # Lovdata puts the noun inside the link: "som endret ved <a>lover 26 jan 2007 nr. 3</a> og <a>21 des 2007 nr. 127</a>"
    linked = lambda date, number, text: f'<a href="lov/{date}-{number}">{text}</a>'
    line = (f"Endret ved {linked('2006-06-16', 20, 'lover 16 juni 2006 nr. 20')} (ikr. 1 juli 2006 iflg. {res}), "
            f"{linked('2005-06-17', 90, '17 juni 2005 nr. 90')} (ikr. 1 jan 2008 iflg. {res}) som endret ved "
            f"{linked('2007-01-26', 3, 'lover 26 jan 2007 nr. 3')} og {linked('2007-12-21', 127, '21 des 2007 nr. 127')}.")
    assert _roles(line) == [("law:2006-06-16-20", "amending_act"), ("law:2005-06-17-90", "amending_act"),
                            ("law:2007-01-26-3", "changed_the_amending_act"), ("law:2007-12-21-127", "changed_the_amending_act")]
    line = (f"Endret ved {linked('2005-06-17', 90, 'lov 17 juni 2005 nr. 90')} som endret ved "
            f"{linked('2007-01-26', 3, 'lov 26 jan 2007 nr. 3')}, {linked('2008-06-20', 46, '20 juni 2008 nr. 46')}.")
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "amending_act"]
    # inside a parenthesis the singular binds one act too, and the list outside goes on
    line = f"Endret ved lover {act('2006-06-30', 45)} (ikr. 1 jan 2007, endring endret ved lov {act('2006-12-15', 80)}), {act('2010-01-01', 1)}."
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "amending_act"]


def test_only_an_act_the_note_says_changed_the_part_gets_a_link(tmp_path):
    note = _note('Endret ved lov <a href="lov/2015-06-19-75">a</a> (ikr. 1 jan 2016 iflg. lov <a href="lov/2015-12-18-100">b</a>) '
                 'som endret ved lov <a href="lov/2016-06-17-50">c</a>, jf. <a href="lov/2001-01-01-1">d</a>. '
                 'Svarer til <a href="lov/1950-01-01-1">e</a>. Noe ukjent <a href="lov/1999-01-01-1">f</a>.')
    pack = _pack(tmp_path / "p.tar.bz2", {"nl/nl-20000101-001.xml": _law("NL/lov/2000-01-01-1", "LOV-2000-01-01-1", "Lov", _section("1", "paragraf-1", note))})
    manifest = section_notes.run(tmp_path / "out", pack, "x")
    links = [json.loads(line) for line in (tmp_path / "out" / "section_amendment_links.jsonl").read_text().splitlines()]
    assert [l["to"] for l in links] == ["law:2015-06-19-75"]
    assert manifest["law_links_by_role"] == {"amending_act": 1, "changed_the_amending_act": 1, "commencement": 1,
                                            "corresponds_to": 1, "not_read": 1, "reference": 1}
    assert [x["act"] for x in manifest["law_links_whose_role_was_not_read"]] == ["law:1999-01-01-1"]
    (record,) = [json.loads(line) for line in (tmp_path / "out" / "section_notes.jsonl").read_text().splitlines()]
    assert [l["role"] for l in record["links"]] == ["amending_act", "commencement", "changed_the_amending_act", "reference",
                                                    "corresponds_to", "not_read"]  # every act stays in the note record
