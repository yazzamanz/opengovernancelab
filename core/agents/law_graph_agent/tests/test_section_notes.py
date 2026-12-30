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


def _with_field(field, body=""):
    return _law("NL/lov/2003-07-04-84", "LOV-2003-07-04-84", "Privatskolelova", body).replace("</dl>", f'<dt class="miscInformation">Diverse</dt><dd class="miscInformation">{field}</dd></dl>')


def _titles(field, body=""):
    _, _, notes = section_notes.notes_in(_with_field(field, body), "nl/nl-20030704-084.xml")
    return [(n["text"], [(l["target"], l["role"]) for l in n["links"]]) for n in notes if n["parent_kind"] == "title"]


def test_a_change_of_the_title_is_read_from_the_header_and_nothing_else_in_the_field_is():
    field = ('Jf. tidligere lov <a href="lov/1974-05-31-19">31 mai 1974 nr. 19</a>. Lovens tittel endret ved lover <a href="lov/2014-06-20-24">20 juni 2014 nr. 24</a> '
             '(ikr. 1 jan 2015 iflg. <a href="forskrift/2014-06-20-799">res. 20 juni 2014 nr. 799</a>), <a href="lov/2016-06-17-32">17 juni 2016 nr. 32</a> (korttittel tilføyd). – Jf. lov '
             '<a href="lov/1948-11-04-1">4 nov 1948 nr. 1</a>.Loven oppheves ved lov <a href="lov/2026-06-19-41">19 juni 2026 nr. 41</a> (i kraft 1 jan 2027).')
    assert _titles(field) == [("Lovens tittel endret ved lover 20 juni 2014 nr. 24 (ikr. 1 jan 2015 iflg. res. 20 juni 2014 nr. 799), 17 juni 2016 nr. 32 (korttittel tilføyd).",
                               [("law:2014-06-20-24", "amending_act"), ("forskrift:2014-06-20-799", "commencement"), ("law:2016-06-17-32", "amending_act")])]


@pytest.mark.parametrize("words", ["Tittelen til lova endra med", "Kortittel tilføyd ved", "Korttittelen føyd til med", "Overskriften endra med", "Lovens tittel ble endret ved", "Lovas tittel endra med",
                                   "Lovens tittel endret og korttittel tilføyd ved", "Lovens tittel endres ved"])
def test_the_ways_lovdata_says_it(words):
    act = '<a href="lov/2016-06-17-35">17 juni 2016 nr. 35</a>'
    assert _titles(f"{words} lov {act}.") == [(f"{words} lov 17 juni 2016 nr. 35.", [("law:2016-06-17-35", "amending_act")])]
    assert _titles(f'<a href="lov/2016-06-17-35">{words} lov 17 juni 2016 nr. 35</a>. Se § 1.') == [(f"{words} lov 17 juni 2016 nr. 35.", [("law:2016-06-17-35", "amending_act")])]


def test_what_only_mentions_the_title_or_changes_the_law_is_no_note_on_the_title():
    act = '<a href="lov/2005-06-17-100">17 juni 2005 nr. 100</a>'
    assert _titles(f"Inntil endringen var tittelen lov om reinbeiting. Loven endret i sin helhet ved lov {act}. Loven oppheves ved lov {act}.") == []


def test_a_note_on_the_title_comes_last_and_gives_the_law_a_link(tmp_path):
    field = 'Tittel endret ved lov <a href="lov/2022-06-17-69">17 juni 2022 nr. 69</a> (i kraft 1 jan 2023).'
    pack = _pack(tmp_path / "gjeldende-lover.tar.bz2", {"nl/a.xml": _with_field(field, BODY), "nl/b.xml": _with_field(field).replace("2003-07-04-84", "2003-07-04-85")})
    notes, links, _ = section_notes.build(pack, "2026-12-28T00:00:00Z")
    assert [(n["id"], n["parent_kind"]) for n in notes][-2:] == [("section_note:2003-07-04-84:5", "title"), ("section_note:2003-07-04-85:1", "title")]   # a law with no other note is read too
    assert [(l["from"], l["to"]) for l in links][-2:] == [("law:2003-07-04-84", "law:2022-06-17-69"), ("law:2003-07-04-85", "law:2022-06-17-69")]


def test_a_link_that_says_an_act_changed_another_law_is_not_an_act_that_changed_this_one():
    words = 'Endret ved lov <a href="lov/2001-12-14-98">14 des 2001 nr. 98</a> (ikr. 1 jan 2002). Bestemmelsen mistet det meste av sin praktiske betydning ved endringene i '
    for said in ("straffeprosessloven ved lov 11 juni 1993 nr. 80", "straffeprosesslovens tittel endret ved lov 11 juni 1993 nr. 80"):
        _, _, notes = section_notes.notes_in(_with_field("", _section("10", "paragraf-10", _note(f'{words}<a href="lov/1993-06-11-80">{said}</a>.'))), "nl/x.xml")
        assert [(l["target"], l["role"]) for l in notes[0]["links"]] == [("law:2001-12-14-98", "amending_act"), ("law:1993-06-11-80", "not_read")]
    _, _, notes = section_notes.notes_in(_with_field("", _note('<a href="lov/2001-06-15-79">Lovens tittel endret ved lov 15 juni 2001 nr. 79</a> (ikr. 1 juli 2002).')), "nl/x.xml")
    assert [(n["parent_kind"], n["links"][0]["role"]) for n in notes] == [("document", "amending_act")]


# Two notes as they stand in gjeldende-lover (Lovdata, NLOD 2.0), read 30 Dec 2026: inkassoloven § 5 and oreigningslova § 30 (issue #1440).
INKASSOLOVEN_5 = _note(
    'Endret ved lover <a href="lov/2001-03-16-8">16 mars 2001 nr. 8</a> (ikr. 1 jan 2002 iflg. <a href="forskrift/2001-03-16-'
    '1493">res. 16 mars 2001 nr. 1493</a>), <a href="lov/2002-12-20-106">20 des 2002 nr. 106</a> (ikr. 1 jan 2003 iflg. <a hr'
    'ef="forskrift/2002-12-20-1616">res. 20 des 2002 nr. 1616</a>), <a href="lov/2005-06-17-83">17 juni 2005 nr. 83</a> (ikr.'
    ' 1 jan 2006 iflg. <a href="forskrift/2005-06-17-624">res. 17. juni 2005 nr. 624</a>), <a href="lov/2008-09-19-76">19 sep'
    ' 2008 nr. 76</a> (ikr. 1 okt 2008 iflg. <a href="forskrift/2008-09-19-1036">res. 19 sep 2008 nr. 1036</a>), <a href="lov'
    '/2009-06-19-48">19 juni 2009 nr. 48</a> (ikr. 21 des 2009 iflg. <a href="forskrift/2009-12-18-1603">res. 18 des 2009 nr.'
    ' 1603</a>), <a href="lov/2009-06-19-103">19 juni 2009 nr. 103</a> (ikr. 28 des 2009 iflg. <a href="forskrift/2009-06-19-'
    '672">res. 19 juni 2009 nr. 672</a>), <a href="lov/2011-06-24-33">24 juni 2011 nr. 33</a> (ikr. 1 juli 2011 iflg. <a href'
    '="forskrift/2011-06-24-647">res. 24 juni 2011 nr. 647</a>). <a href="lov/2013-06-21-82">21 juni 2013 nr. 82</a> (ikr. 1 '
    'jan 2014 iflg. <a href="forskrift/2013-09-27-1132">res. 27 sep 2013 nr. 1132</a> som endret ved <a href="forskrift/2013-'
    '12-13-1449">res. 13 des 2013 nr. 1449</a>), <a href="lov/2014-05-09-16">9 mai 2014 nr. 16</a> (ikr. 9 mai 2014 iflg. <a '
    'href="forskrift/2014-05-09-625">res. 9 mai 2014 nr. 625</a>), <a href="lov/2015-12-11-98">11 des 2015 nr. 98</a> (ikr. 1'
    ' jan 2016 iflg. <a href="forskrift/2015-12-11-1438">res. 11 des 2015 nr. 1438</a>), <a href="lov/2019-06-21-50">21 juni '
    '2019 nr. 50</a> (ikr. 1 juli 2019 iflg. <a href="forskrift/2019-06-21-779">res. 21 juni 2019 nr. 779</a>).')

OREIGNINGSLOVA_30 = _note(
    'Endra med <a href="lov/1960-12-16-1">lover 16 des 1960 nr. 1</a>, <a href="lov/1961-06-09-24">9 juni 1961 nr. 24</a>, <a'
    ' href="lov/1962-06-08-4/§21">8 juni 1962 nr. 4 § 21</a>, <a href="lov/1963-06-21-23/§67">21 juni 1963 nr. 23 § 67</a>, 6'
    ' mars 1964 <a href="lov/1964-03-06/§92">§ 92</a>, 2 apr 1965 nr. 3, <a href="lov/1965-06-18-7/§121">18 juni 1965 nr. 7 §'
    ' 121</a>, <a href="lov/1967-04-28-1/§24">28 apr 1967 nr. 1 § 24</a>, 29 nov 1968, <a href="lov/1971-12-10-103">10 des 19'
    '71 nr. 103</a>, <a href="lov/1972-06-09-31">9 juni 1972 nr. 31</a>, <a href="lov/1972-06-30-70">30 juni 1972 nr. 70</a>,'
    ' <a href="lov/1973-06-01-29">1 juni 1973 nr. 29</a>, <a href="lov/1976-04-02-15">2 apr 1976 nr. 15</a>, <a href="lov/197'
    '8-06-09-49">9 juni 1978 nr. 49</a> og 50, <a href="lov/1984-12-21-101">21 des 1984 nr. 101</a>, <a href="lov/1985-03-08-'
    '9">8 mars 1985 nr. 9</a>, <a href="lov/1985-06-14-77">14 juni 1985 nr. 77</a> (nr. 30, 31 og 32), <a href="lov/1986-07-1'
    '1-54">11 juli 1986 nr. 54</a>, <a href="lov/1990-06-29-50">29 juni 1990 nr. 50</a>, <a href="lov/1992-03-06-24">6 mars 1'
    '992 nr. 24</a>, <a href="lov/1992-05-15-47">15 mai 1992 nr. 47</a>, <a href="lov/1994-03-25-7">25 mars 1994 nr. 7</a> (i'
    'kr. 1 jan 1995), <a href="lov/1995-06-23-39">23 juni 1995 nr. 39</a> (ikr. 1 jan 1996), <a href="lov/1996-11-29-73">29 n'
    'ov 1996 nr. 73</a> (ikr. 1 juni 1997), <a href="lov/2000-01-21-7">21 jan 2000 nr. 7</a> (ikr. 1 juli 2000 iflg. <a href='
    '"forskrift/2000-01-21-95">res. 21 jan 2000 nr. 95</a>), <a href="lov/2000-11-24-82">24 nov 2000 nr. 82</a> (ikr. 1 jan 2'
    '001 iflg. <a href="forskrift/2000-11-24-1169">res. 24 nov 2000 nr. 1169</a>), <a href="lov/2003-06-20-45">20 juni 2003 n'
    'r. 45</a> (ikr. 1 juli 2003 iflg. <a href="forskrift/2003-06-20-712">res. 20 juni 2003 nr. 712</a>), <a href="lov/2003-0'
    '7-04-83">4 juli 2003 nr. 83</a> (ikr. 25 juli 2003 iflg. <a href="forskrift/2003-07-04-879">res. 4 juli 2003 nr. 879</a>'
    ', formentlig ved en inkurie henviser endringen til § 30 nr. 2), <a href="lov/2007-06-15-40">15 juni 2007 nr. 40</a> (ikr'
    '. 1 juli 2007 iflg. <a href="forskrift/2007-06-15-627">res. 15 juni 2007 nr. 627</a>), <a href="lov/2005-06-17-101">17 j'
    'uni 2005 nr. 101</a> (ikr. 1 jan 2010 iflg. <a href="forskrift/2009-06-05-600">res. 5 juni 2009 nr. 600</a>), <a href="l'
    'ov/2009-06-19-101">19 juni 2009 nr. 101</a> (ikr. 1 jan 2010 iflg. <a href="forskrift/2009-06-19-673">res. 19 juni 2009 '
    'nr. 673</a>), <a href="lov/2008-06-27-71">27 juni 2008 nr. 71</a> (ikr. 1 juli 2010 iflg. <a href="forskrift/2010-06-18-'
    '896">res. 18 juni 2010 nr. 896</a>) som endra med <a href="lov/2009-05-08-27">lov 8 mai 2009 nr. 27</a>, <a href="lov/20'
    '13-06-21-100">21 juni 2013 nr. 100</a> (ikr. 1 jan 2016 iflg. <a href="forskrift/2013-06-21-736">res. 21 juni 2013 nr. 7'
    '36</a>), <a href="lov/2014-08-15-59">15 aug 2014 nr. 59</a> (ikr. 1 jan 2017 iflg. <a href="forskrift/2014-08-15-1084">r'
    'es. 15 aug 2014 nr. 1084</a>), <a href="lov/2017-05-22-29">22 mai 2017 nr. 29</a> (ikr. 1 juli 2017 iflg. <a href="forsk'
    'rift/2017-05-22-617">res. 22 mai 2017 nr. 617</a>), <a href="lov/2024-12-13-76">13 des 2024 nr. 76</a> (i kraft 1 jan 20'
    '25 iflg. <a href="forskrift/2024-12-13-3095">res. 13 des 2024 nr. 3095</a>), <a href="lov/2025-06-20-102">20 juni 2025 n'
    'r. 102</a> (i kraft 1 juli 2026 iflg. <a href="forskrift/2025-06-20-1105">res. 20 juni 2025 nr. 1105</a>). <strong>Vert '
    'endra</strong> ved lov <a href="lov/2023-12-20-110">20 des 2023 nr. 110</a> (i kraft frå den tid Kongen bestemmer, endri'
    'ng <strong>vert endra</strong> ved lov <a href="lov/2024-11-29-73">29 nov 2024 nr. 73</a>).')


def _acts(note):
    from bs4 import BeautifulSoup
    block = BeautifulSoup(note, "html.parser").select_one(".changesToParent")
    return {l["target"]: l["role"] for l in section_notes._links_with_roles(block) if l["kind"] == "law" and l["part"] is None}


def test_a_full_stop_where_the_list_has_a_comma_does_not_end_the_list():
    # "… res. 24 juni 2011 nr. 647). 21 juni 2013 nr. 82 (ikr. 1 jan 2014 …), 9 mai 2014 nr. 16 …"
    found = _acts(INKASSOLOVEN_5)
    assert set(found.values()) == {"amending_act"}
    assert [found[a] for a in ("law:2011-06-24-33", "law:2013-06-21-82", "law:2014-05-09-16", "law:2015-12-11-98", "law:2019-06-21-50")] == ["amending_act"] * 5


def test_a_second_act_of_the_same_day_by_its_number_alone_does_not_end_the_list():
    # "Endra med lover … 9 juni 1978 nr. 49 og 50, 21 des 1984 nr. 101, …, 21 juni 2013 nr. 100 (ikr. 1 jan 2016 …), …"
    found = _acts(OREIGNINGSLOVA_30)
    assert found["law:1978-06-09-49"] == found["law:1984-12-21-101"] == found["law:2013-06-21-100"] == found["law:2025-06-20-102"] == "amending_act"
    assert found["law:2009-05-08-27"] == "changed_the_amending_act"  # "som endra med lov 8 mai 2009 nr. 27"
    assert found["law:2023-12-20-110"] == "amending_act" and found["law:2024-11-29-73"] == "changed_the_amending_act"
    assert "not_read" not in found.values()


def test_a_full_stop_before_a_link_that_is_not_an_act_s_day_still_ends_the_list():
    act = '<a href="lov/2010-01-01-1">1 jan 2010 nr. 1</a>'
    assert _roles(f'Endret ved lov {act}. <a href="lov/2011-01-01-2">Lov om noe</a>.') == [("law:2010-01-01-1", "amending_act"), ("law:2011-01-01-2", "not_read")]
    assert _roles(f'Endret ved lov {act}. Noe annet <a href="lov/2011-01-01-2">1 jan 2011 nr. 2</a>.') == [("law:2010-01-01-1", "amending_act"), ("law:2011-01-01-2", "not_read")]


def test_og_and_a_number_in_a_plural_som_endret_ved_lover_is_one_more_bound_act_not_the_end_of_it():
    def act(date, number):
        return f'<a href="lov/{date}-{number}">{date} nr. {number}</a>'
    line = f"Endret ved lov {act('2005-06-17', 90)} som endret ved lover {act('2007-01-26', 3)} og 4, {act('2007-12-21', 127)} og {act('2008-06-20', 46)}, {act('2009-06-19', 50)}."
    assert [role for _, role in _roles(line)] == ["amending_act", "changed_the_amending_act", "changed_the_amending_act", "changed_the_amending_act", "amending_act"]
