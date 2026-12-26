"""Text that stands outside the sections of a document is there, whole and in the order of the source (issue #515)."""

from __future__ import annotations

import os
import re
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

from law_graph_agent import parser
from law_graph_agent.parser import parse_law_html
from law_graph_agent.private_persons import (
    NAME_LEFT_OUT, NAMES_HELD, NAMES_READ, is_about_private_persons, is_national_id, mark_of, names_held_in, names_in, names_to_read,
    without_held_names)
from test_corpus_regression import nlod_pack  # noqa: F401 - the fixture
from test_nested_lists import li, p

LAW = "law:2001-01-01-1"


def file(body: str) -> str:
    return ('<html><head><title>Prøvelov</title><base href="https://lovdata.no/"/></head><body><dl><dt class="dokid">DokumentID</dt><dd class="dokid">NL/lov/2001-01-01-1</dd>'
            f'<dt class="refid">RefID</dt><dd class="refid">lov/2001-01-01-1</dd></dl><main class="documentBody"><h1>Prøvelov</h1>{body}</main></body></html>')


def section(n: int) -> str:
    return (f'<article class="legalArticle" id="paragraf-{n}" data-name="§{n}"><h3 class="legalArticleHeader"><span class="legalArticleValue">§ {n}</span>. '
            f'<span class="legalArticleTitle">Navn</span></h3>{p(f"Ledd i {n}.")}</article>')


def part(anchor: str, heading: str, body: str, level: int = 2) -> str:
    return f'<section class="section" id="{anchor}" data-lovdata-URL="NL/lov/2001-01-01-1/{anchor.upper()}"><h{level}>{heading}</h{level}>{body}</section>'


def read(body: str) -> tuple[list[dict], dict]:
    graph = parse_law_html(file(body), source="nl/nl-20010101-001.xml")   # validated against the schema
    return [n for n in graph["nodes"] if n["type"] == "outside_text"], graph["meta"]


WHOLE = ('<article class="defaultP">Kunngjort i dag.</article>'
         + part("kapittel-1", "Kapittel 1. Om loven", p("Innledning.") + section(1) + '<article class="defaultP">Mellom.</article>' + section(2))
         + part("vedlegg-1", "Vedlegg 1<br/>Avgifter", p("Satser<sup class=\"footnotereference\">1</sup>:<ol>" + li("a.", p("lav")) + '<li data-name="b."></li></ol>')
                + "<table><tr><th>Vare</th><th>Kroner</th></tr><tr><td>Øl</td><td></td></tr></table>"
                + part("vedlegg-1-1", "Del A", "<blockquote>Sitat</blockquote>Løse ord.", 3) + part("vedlegg-1-2", "Del B (Opphevet)", "", 3))
         + '<article class="changesToParent">Endret ved lov.</article>')


def test_every_text_stands_in_order_with_its_headings_and_its_place_among_the_sections():
    found, meta = read(WHOLE)
    assert [(n["id"].removeprefix(f"outside_text:{LAW}:"), n["after_sections"], n["headings_above"], n["title"], n["part"], n["text"]) for n in found] == [
        ("dokument", 0, [], None, 1, "Kunngjort i dag."),
        ("kapittel-1", 0, [], "Kapittel 1. Om loven", 1, "Innledning."),
        ("kapittel-1--2", 1, [], "Kapittel 1. Om loven", 2, "Mellom."),
        ("vedlegg-1", 2, [], "Vedlegg 1 Avgifter", 1, "Satser:\na. lav\nb.\nVare | Kroner\nØl |"),
        ("vedlegg-1-1", 2, ["Vedlegg 1 Avgifter"], "Del A", 1, "Sitat\nLøse ord."),
        ("vedlegg-1-2", 2, ["Vedlegg 1 Avgifter"], "Del B (Opphevet)", 1, None),
    ]
    assert [n["ordinal"] for n in found] == [1, 2, 3, 4, 5, 6] and [n["tables"] for n in found] == [0, 0, 0, 1, 0, 0]
    assert meta["outside_text_left_out"] is False


def test_its_address_is_built_as_a_sections_is_and_the_text_of_the_document_itself_has_none():
    found = {n["title"]: n for n in read(WHOLE)[0]}
    assert found["Del A"]["lovdata_url"] == "https://lovdata.no/lov/2001-01-01-1/VEDLEGG-1-1" and found["Del A"]["lovdata_url_built_by"] == "connector"
    assert "lovdata_url" not in found[None]


def test_the_sections_and_the_edges_are_the_same_as_without_it(monkeypatch):
    with_it = parse_law_html(file(WHOLE), source="nl/nl-20010101-001.xml")
    monkeypatch.setattr(parser, "_outside_texts", lambda *_: ([], False))
    without = parse_law_html(file(WHOLE), source="nl/nl-20010101-001.xml")
    assert [n for n in with_it["nodes"] if n["type"] != "outside_text"] == without["nodes"] and with_it["edges"] == without["edges"]


def test_a_document_without_sections_keeps_the_words_that_stand_under_no_heading():
    found, meta = read(p("Hele loven i ett ledd."))
    assert [(n["text"], n["after_sections"]) for n in found] == [("Hele loven i ett ledd.", 0)] and not meta["outside_text_left_out"]
    found, meta = read(p("Først.") + part("del-1", "I", p("En del av loven, som er en seksjon i grafen.")) + p("Sist."))
    assert [(n["text"], n["after_sections"], n["part"]) for n in found] == [("Først.", 0, 1), ("Sist.", 1, 2)] and not meta["outside_text_left_out"]


@pytest.mark.parametrize("fault", [
    lambda blocks: [b for b in blocks if "Sitat" not in b[0]],                     # a block is dropped
    lambda blocks: [(b[0].replace("Sitat", "Sita"), *b[1:]) for b in blocks],      # a letter is dropped
    lambda blocks: blocks[::-1],                                                   # the order is changed
    lambda blocks: [*blocks, *[b for b in blocks if "Sitat" in b[0]]],             # a block stands twice
])
def test_a_word_that_is_dropped_moved_or_doubled_is_found(monkeypatch, fault):
    whole = parser._section_blocks
    monkeypatch.setattr(parser, "_section_blocks", lambda tag, **how: fault(whole(tag, **how)) if tag.name == "div" else whole(tag, **how))
    assert read(WHOLE)[1]["outside_text_left_out"] is True


def test_a_heading_that_is_dropped_is_found(monkeypatch):
    heading = parser._words_and_lists
    monkeypatch.setattr(parser, "_words_and_lists", lambda tag, **how: [] if tag.name == "h3" else heading(tag, **how))
    assert read(WHOLE)[1]["outside_text_left_out"] is True


LISTED = "<table><tr><td>1.</td><td>N.N.</td><td>Date of birth: 1 January 1900</td></tr></table>"


def test_a_list_of_private_persons_is_held_back_and_says_so():
    found, meta = read(section(1) + part("vedlegg-1", "Vedlegg 1", LISTED))
    assert [(n["title"], n["text"], n["withheld"], n["tables"]) for n in found] == [("Vedlegg 1", None, "private_persons", 0)]
    assert meta["outside_text_left_out"] is False   # it is compared with the file all the same


@pytest.mark.parametrize("heading, text, tables, held", [
    ("Vedlegg", "d.o.b: 01.01.00", 0, True), ("Vedlegg", "Født 1. januar 1900", 0, True), ("Vedlegg", "Passport no. A1234567", 0, True),
    ("Vedlegg IV List of natural and legal persons, entities and bodies", "Navn | Grunn", 1, True),
    ("Vedlegg VI. Personer omtalt i § 16", "x" * 1001, 0, True),
    ("Vedlegg I. Liste over fysiske og juridiske personer", "EUs konsoliderte liste er tilgjengelig her.", 0, False),   # only says where the list is
    ("Vedlegg VII. Liste over juridiske personer omtalt i § 8b", "Et selskap | Moskva", 1, False),
    ("Dyrepass", "Fødselsdato:\n6. Farge:", 0, False), ("Bevis", "3. innehaverens fødselsdato og fødested", 0, False),
    ("Dyrehelse", "Alle dyr født mellom 1. august 1995 og 1. august 1996", 0, False), ("Narkotika", "DOB\nDOC", 0, False),
    ("Til § 38 Rett til å få flyttet person fra listen", "Tekst.", 0, False),
])
def test_what_is_about_private_persons(heading, text, tables, held):
    assert is_about_private_persons(heading, text, tables) is held


def test_a_number_with_the_check_digits_of_a_national_id_is_held_back():
    made_for_tests = next(n for n in (f"018190{i:05d}" for i in range(100_000)) if is_national_id(n))   # 80 added to the month: no person has it
    assert is_about_private_persons("Vedlegg", f"Referansenummer | {made_for_tests[:6]} {made_for_tests[6:]}", 1)
    assert not is_about_private_persons("Vedlegg", "Varenummer | 99999999999", 1)


@pytest.mark.parametrize("words, held", [
    ("5. Etter ein søknad som prof. dr. Fornavn Etternavn og prof. dr. Annet Navn sende inn i medhald av artikkel 14", True),   # as in (EU) 1170/2011 (QA on #535)
    ("Etter en søknad fra Fornavn Etternavn inngitt i samsvar med artikkel 13", True), ("Etter ein søknad frå Fornavn M. Etternavn, send over i medhald av", True),
    ("Etter en søknad fra Et Selskap AB og Fornavn Etternavn inngitt", True),
    ("Etter en søknad fra Et Selskap GmbH inngitt", False), ("Etter ein søknad som Nordisk Sukker A/S sende inn", False),
    ("Etter en søknad fra Danone, inngitt", False), ("søknaden fra Kommisjonen om dette", False), ("Søknad om støtte fra Norge", False),
])
def test_an_applicant_that_may_be_a_person_is_held_back(words, held):
    assert is_about_private_persons("KOMMISJONSFORORDNING", words, 0) is held


def test_a_name_is_held_back_until_someone_has_read_it(monkeypatch):
    text, more = "Sorten ble dyrket av Kari Prøvesen.", "Sorten ble dyrket av Kari Prøvesen og Ola Prøvesen."
    where = "outside_text:forskrift:2001-01-01-1:vedlegg-1"
    assert names_in(more) == {"Kari Prøvesen", "Ola Prøvesen"} and is_about_private_persons("Vedlegg", text, 0, where)
    monkeypatch.setitem(NAMES_READ, "forskrift:2001-01-01-1:vedlegg-1", ("a: long dead", mark_of("Kari Prøvesen")))
    assert not is_about_private_persons("Vedlegg", text, 0, where)
    assert is_about_private_persons("Vedlegg", more, 0, where)                                  # one name more
    assert is_about_private_persons("Vedlegg", text.replace("Kari", "Ola"), 0, where)           # another name in its place
    assert is_about_private_persons("Vedlegg", text, 0, where + "-1")                           # the same name in another text
    assert is_about_private_persons("Vedlegg", text + " Født 1. januar 1900", 0, where)         # the list opens for names and nothing else


HELD_IN = "forskrift:2001-01-01-1:vedlegg-1"


@pytest.fixture
def held(monkeypatch):
    monkeypatch.setitem(NAMES_HELD, HELD_IN, ("a farm that goes by a person's name", f"{mark_of('Kari Prøvesen')} {mark_of('prof. dr. Ola Tenktesen')}"))


@pytest.mark.parametrize("text, shown, places", [
    ("FR 1 CE Kari Prøvesen – Pisciculture\nFR 2 CE Et Selskap SA", "FR 1 CE [navn utelatt] – Pisciculture\nFR 2 CE Et Selskap SA", 1),   # the rest of the entry stays
    ("Kari Prøvesen, Oslo. Kari Prøvesen, Bergen.", "[navn utelatt], Oslo. [navn utelatt], Bergen.", 2),
    ("Etter ein søknad som prof. dr. Ola Tenktesen og Kari Prøvesen sende inn i medhald av", "Etter ein søknad som [navn utelatt] og [navn utelatt] sende inn i medhald av", 2),
    ("Ingen navn her.", "Ingen navn her.", 0),
])
def test_a_name_that_was_read_and_may_not_be_shown_is_taken_out(held, text, shown, places):   # issue #546
    assert without_held_names(text, "outside_text:" + HELD_IN) == (shown, places)
    assert not is_about_private_persons("Vedlegg", shown, 0, "outside_text:" + HELD_IN)
    assert places == 0 or is_about_private_persons("Vedlegg", text, 0, "outside_text:" + HELD_IN)   # with the name in it, it may not be shown


@pytest.mark.parametrize("text", [
    "Kari Prøvesen og Ola Prøvemann.",                                   # a name nobody has read
    "Etter en søknad fra Kari Prøvesen og Etnavn Prøvemann, inngitt",    # an applicant nobody has read, with a given name the rule does not know
    "Kari Prøvesen. Senere skrev Prøvesen til dem.",                     # the surname stands alone in what is left
    "Kari Prøvesen. Senere skrev Kari til dem.",                         # and the given name (issue #843)
    "Kari Prøvesen, født 1. januar 1900",
    "Kari Prøvesen. Passport no. A1234567",
])
def test_the_whole_text_is_still_held_back_when_more_than_the_name_is_in_it(held, text):
    shown, _ = without_held_names(text, HELD_IN)
    assert is_about_private_persons("Vedlegg", shown, 0, HELD_IN)
    assert is_about_private_persons("Vedlegg", without_held_names(text, HELD_IN + "-1")[0], 0, HELD_IN + "-1")


@pytest.mark.parametrize("cell, held", [
    ("Etnavn Prøvemann, Veien 1, Oslo", True),                           # a given name the name rule does not know
    ("Etnavn Prøvemann, 1 rue de Paris, 75001 Paris, France", True),     # what shows an organisation stands in the address alone
    ("Et Selskap SA, Veien 1, Oslo og Etnavn Prøvemann, Veien 2, Oslo", True),
    ("Et Selskap SA, Veien 1, Oslo, og Etnavn Prøvemann, Veien 2, Oslo", True),
    ("Et Selskap SA og Etnavn Prøvemann, Veien 1, Oslo", True),
    ("Et Selskap SA, Veien 1, Oslo", False), ("Danone, Veien 1, Oslo", False), ("", False),
])
def test_an_applicant_in_a_table_that_may_be_a_person_holds_it_back(cell, held):   # issue #843
    for heading in ("Søker – adresse", "Søkjar – adresse", "Søker"):
        table = f"Søknad | {heading} | Påstand\nArtikkel 14 | {cell} | En påstand"
        assert is_about_private_persons("Vedlegg", table, 1, HELD_IN) is held, heading
    other = f"Søknad | Påstand | Søker\nArtikkel 14 | {cell} | Danone"   # not in the applicant's column
    assert not is_about_private_persons("Vedlegg", other, 1, HELD_IN)
    assert not is_about_private_persons("Vedlegg", f"Søknad | Søker\n1 | Danone\nNy tabell\nVare | Sted\n1 | {cell}", 2, HELD_IN)   # another table


def test_an_applicant_in_a_table_is_taken_out_as_in_the_recital(monkeypatch):   # numbers 5 and 37 in #834
    text = "Søknad | Søker – adresse | Påstand\nArtikkel 14 | Firma Int og Firma Holland, Veien 26, Oslo | En påstand"
    assert without_held_names(text, HELD_IN) == (text, 0)
    monkeypatch.setitem(NAMES_HELD, HELD_IN, ("an applicant no register has under that name", mark_of("Firma Int")))
    monkeypatch.setitem(NAMES_READ, HELD_IN, ("n: a word in a company's name that is shown", mark_of("Firma")))
    shown = text.replace("Firma Int", NAME_LEFT_OUT)
    assert without_held_names(text, HELD_IN) == (shown, 1) and not is_about_private_persons("Vedlegg", shown, 1, HELD_IN)
    more = text + "\nArtikkel 14 | Kari Prøvesen, Oslo | En påstand"   # a name nobody has read holds the whole table back
    assert is_about_private_persons("Vedlegg", without_held_names(more, HELD_IN)[0], 1, HELD_IN)


def test_a_word_of_the_name_may_stand_when_it_was_read_as_something_else(held, monkeypatch):
    text = "Kari Prøvesen lager snacks (Prøvesen-produkt)."
    assert without_held_names(text, HELD_IN) == (text, 0)
    monkeypatch.setitem(NAMES_READ, HELD_IN, ("n: the name of a product", mark_of("Prøvesen")))
    assert without_held_names(text, HELD_IN) == ("[navn utelatt] lager snacks (Prøvesen-produkt).", 1)
    assert not is_about_private_persons("Vedlegg", without_held_names(text, HELD_IN)[0], 0, HELD_IN)


def test_the_name_is_in_no_node_and_the_file_is_compared_with_the_name_in_it(monkeypatch):
    words = "<p>Anlegget til Kari Prøvesen i Oslo.</p>"
    before = read(section(1) + part("vedlegg-1", "Vedlegg 1", words))[0]
    assert [(n["text"], n["withheld"]) for n in before] == [(None, "private_persons")]
    monkeypatch.setitem(NAMES_HELD, before[0]["id"].removeprefix("outside_text:"), ("a farm that goes by a person's name", mark_of("Kari Prøvesen")))
    found, meta = read(section(1) + part("vedlegg-1", "Vedlegg 1", words))
    assert [(n["text"], n["names_left_out"], n.get("withheld")) for n in found] == [(f"Anlegget til {NAME_LEFT_OUT} i Oslo.", 1, None)]
    assert "Prøvesen" not in str(found) + str(meta) and meta["outside_text_left_out"] is False
    listed = read(section(1) + part("vedlegg-1", "Vedlegg 1. Liste over fysiske personer", "<table><tr><td>Kari Prøvesen</td></tr></table>"))[0]
    assert [(n["text"], n["withheld"], n.get("names_left_out")) for n in listed] == [(None, "private_persons", None)]   # a list of persons


@pytest.mark.parametrize("words", ["Forskriften gjelder på Jan Mayen.", "Karl Fischer-metoden", "Kongen kan gi forskrift.", "Per time"])
def test_words_that_only_look_like_a_name_are_let_through(words):
    assert names_in(words) == set()


@pytest.mark.parametrize("words", [
    "Olivier Prøvesen – Pisciculture", "Prøvesen, Kari", "Prøvesen, f. 1970", "Prøvesen (født 1970)", "statsråd Prøvesen", "dr. Prøvesen", "KARI HANSEN", "Kari von Prøvesen",
    "Jean-Claude Prøvesen",
])
def test_the_forms_a_name_can_have(words):   # those QA tried on #535 among them
    assert len(names_in(f"Anlegget drives av {words}.")) == 1 and is_about_private_persons("Vedlegg", words, 0, "outside_text:forskrift:2001-01-01-1:vedlegg-1")


def test_a_mark_is_of_the_whole_name():
    assert names_in("Potetsorten kom med Hans Michael Prøvesen til dalen.") == {"Hans Michael Prøvesen"}
    assert names_in("Etter Kari Ola T. Prøvesen, som døde.") == {"Kari Ola T. Prøvesen"}


def test_every_line_of_the_list_says_why():
    for key, (why, marks) in NAMES_HELD.items():
        assert len(why) > 20 and re.fullmatch(r"[0-9a-f]{8}(?: [0-9a-f]{8})*", marks) and key.startswith(("law:", "forskrift:")), key
        assert not set(marks.split()) & set(NAMES_READ.get(key, ("", ""))[1].split()), key   # a name is shown or it is not
    for key, (why, marks) in NAMES_READ.items():
        assert why[:3] in ("a: ", "b: ", "c: ", "o: ", "n: ") and len(why) > 6 and marks and key.startswith(("law:", "forskrift:", "prop:", "ot_prp:", "innst:")), key


def _held_for_a_name_alone(item: tuple[str, str]) -> list[str]:
    """The texts of a file that are held back only because nobody has read a name in them."""
    name, raw = item
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(parser, "is_about_private_persons", lambda *_: False)
        patch.setattr(parser, "without_held_names", lambda text, _: (text, 0))   # the source's own words
        found = [n for n in parse_law_html(raw, source=name, validate=False)["nodes"] if n["type"] == "outside_text" and n["text"]]
    out = []
    for n in found:
        key, words = n["id"].removeprefix("outside_text:"), (n["title"] or "", n["text"], n["tables"])
        read = " ".join(names.get(key, ("", ""))[1] for names in (NAMES_READ, NAMES_HELD)).split()
        new = [mark_of(who) for who in sorted(names_to_read(n["text"])) if mark_of(who) not in read]
        gone = sorted(set(NAMES_HELD.get(key, ("", ""))[1].split()) - {mark_of(who) for who in names_held_in(n["text"], key)})
        out += [f"{key}: held and not found: {' '.join(gone)}"] if gone else []   # the source writes the name in another way now: read it again
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("law_graph_agent.private_persons._has_a_name_nobody_read", lambda *_: False)
            other = is_about_private_persons(*words)
        out += [f"{key}: {' '.join(new)}"] if new and not other else []
    return out


@pytest.mark.parametrize("which", ["laws", "regulations"])
def test_every_name_in_a_shown_text_of_the_packs_has_been_read(which, request):
    """A new pack with a new name fails here. Read the name where it stands. When it may be shown (a private person who lives may not),
    give the text its line in NAMES_READ with the reason and the marks below; else give it a line in NAMES_HELD, and the name is taken out."""
    pack = request.getfixturevalue("nlod_pack") if which == "laws" else Path(os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")
    if not pack.exists():
        pytest.skip("Lovdata's pack of regulations is not here")
    with tarfile.open(pack, "r:bz2") as tar:
        files = [(m.name, tar.extractfile(m).read().decode("utf-8")) for m in tar if m.name.endswith(".xml")]
    with ProcessPoolExecutor(4) as pool:
        assert [line for lines in pool.map(_held_for_a_name_alone, files, chunksize=8) for line in lines] == []


def _faults(item: tuple[str, str]) -> tuple[int, list[str]]:
    name, raw = item
    graph = parse_law_html(raw, source=name, validate=False)
    return sum(1 for n in graph["nodes"] if n["type"] == "outside_text"), [name] if graph["meta"]["outside_text_left_out"] else []


def test_every_document_in_the_laws_pack_has_the_words_of_the_file_and_no_more(nlod_pack: Path):  # noqa: F811
    with tarfile.open(nlod_pack, "r:bz2") as tar:
        files = [(m.name, tar.extractfile(m).read().decode("utf-8")) for m in tar if m.name.endswith(".xml")]
    with ProcessPoolExecutor(4) as pool:
        found = list(pool.map(_faults, files, chunksize=8))
    assert [f for _, bad in found for f in bad] == [] and sum(n for n, _ in found) > 200
