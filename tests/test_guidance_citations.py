"""Which sections a guide cites in its own text, and what is not linked (issue #152). No packs, no network."""

from __future__ import annotations

import pytest

from ogl_publish import guidancecitations as gc

NEW, OLD_ADMIN, NEXT_ADMIN = "law:2021-06-18-97", "law:1967-02-10-0", "law:2025-06-20-81"
FOSTER, RIGHTS, CHILDREN = "forskrift:2023-10-13-1632", "forskrift:2022-12-20-2358", "law:1981-04-08-7"


def act(key: str, title: str, short: str | None, begins: str | None) -> dict:
    return {"id": key, "kind": key.split(":")[0], "lov_id": key.split(":")[1], "title": title, "short_title": short, "date_in_force_raw": begins}


ACTS = [act(NEW, "Lov om barnevern (barnevernsloven)", "Barnevernsloven – bvl", "2023-01-01, 2023-07-01, Kongen bestemmer"),
        act(OLD_ADMIN, "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)", "Forvaltningsloven – fvl", "1970-01-01"),
        act(NEXT_ADMIN, "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)", "Forvaltningsloven", "Kongen bestemmer"),
        act(CHILDREN, "Lov om barn og foreldre (barnelova)", "Barnelova – bl", "1982-01-01"),
        act(FOSTER, "Forskrift om fosterhjem", None, "2024-01-01, 2026-07-01"),
        act(RIGHTS, "Forskrift om barns rettigheter i barnevernsinstitusjon", None, "2023-01-01")]
NUMBERS = {NEW: ("1-3", "1-8", "2-1", "4-2", "12-5"), OLD_ADMIN: ("16", "17"), NEXT_ADMIN: ("16", "17"), CHILDREN: ("47",), FOSTER: ("5",), RIGHTS: ("2", "9", "9")}


def key(document: str, number: str, n: int = 0) -> str:
    return f"section:{document.split(':')[1]}:paragraf-{number}" + (f"-{n}" if n else "")


SECTIONS = [{"id": key(d, number, numbers[:i].count(number)), "document_id": d, "number": number, "ordinal": i, "status": "in_force"}
            for d, numbers in NUMBERS.items() for i, number in enumerate(numbers)]


def read(*texts: str, date: str | None = "2026-04-16", changed: str | None = None, names=(), links=()) -> gc.Read:
    passages = [{"heading": "1.1 Emne", "anchor": "h-1", "in_heading": False, "text": t, "links": list(links)} for t in texts]
    return gc.read({"document_date": date, "last_changed": changed, "names": list(names), "passages": passages}, gc.sources_of(ACTS, SECTIONS))


def test_a_citation_by_name_is_linked_with_its_words_and_the_heading_it_stands_under():
    got = read("Vedtaket følger av barnevernsloven § 2-1 andre ledd, jf. § 1-3.")
    assert got.places == [
        {"section_id": key(NEW, "2-1"), "document_id": NEW, "cited_as": "barnevernsloven § 2-1", "passage": 0, "heading": "1.1 Emne", "anchor": "h-1", "link_basis": "cited_in_text"},
        {"section_id": key(NEW, "1-3"), "document_id": NEW, "cited_as": "§ 1-3", "passage": 0, "heading": "1.1 Emne", "anchor": "h-1", "link_basis": "cited_in_text"}]
    assert not got.not_linked


def test_the_act_of_1992_is_not_taken_for_the_act_of_2021():
    got = read("Plikten følger av barnevernloven § 2-1 andre ledd.", date="2022-03-02")
    assert not got.places and got.not_linked == {"name_not_in_the_data": 1}


@pytest.mark.parametrize("date, changed, linked", [
    ("2022-06-30", None, False),            # before the act began to apply: the words mean an older act, or a draft
    ("2023-01-01", None, True),
    ("2022-06-30", "2024-01-15", True),     # the later of the two dates
])
def test_a_name_is_linked_only_to_an_act_that_applied_on_the_documents_date(date, changed, linked):
    got = read("Se barnevernsloven § 4-2.", date=date, changed=changed)
    assert [p["section_id"] for p in got.places] == ([key(NEW, "4-2")] if linked else [])
    assert got.not_linked == ({} if linked else {"act_not_begun_on_the_date": 1})


def test_a_document_without_a_date_gives_no_link_by_name():
    assert read("Se barnevernsloven § 4-2.", date=None).not_linked == {"document_without_a_date": 1}


def test_a_name_two_acts_share_is_the_one_that_applies():
    got = read("Foreldrene skal varsles, jf. forvaltningsloven § 16.")
    assert [p["section_id"] for p in got.places] == [key(OLD_ADMIN, "16")]   # the act of 2025 is passed and not in force


def test_a_name_in_the_other_written_standard_is_the_same_act():
    assert [p["section_id"] for p in read("Innsyn etter barneloven § 47.").places] == [key(CHILDREN, "47")]


def test_a_short_name_counts_when_the_document_explains_it():
    text = "Kravet står i fosterhjemsforskriften § 5 første ledd."
    assert read(text).not_linked == {"name_not_in_the_data": 1}
    by_link = [{"name": "fosterhjemsforskriften", "href": "https://lovdata.no/dokument/SF/forskrift/2023-10-13-1632"}]
    assert [p["section_id"] for p in read(text, names=by_link).places] == [key(FOSTER, "5")]
    in_brackets = [{"name": "rettighetsforskriften", "before": "Se forskrift om barns rettigheter i barnevernsinstitusjon av 20. desember 2022"}]
    assert [p["section_id"] for p in read("Se rettighetsforskriften § 2.", names=in_brackets).places] == [key(RIGHTS, "2")]
    older = [{"name": "rettighetsforskriften", "before": "forskrift om rettigheter og bruk av tvang under opphold i barneverninstitusjon"}]
    assert read("Se rettighetsforskriften § 2.", names=older).not_linked == {"name_not_in_the_data": 1}    # the one of 2011 is not in the data
    assert read("Se rettighetsforskriften § 2.", names=[*in_brackets, *older]).not_linked == {"name_not_in_the_data": 1}   # two acts by one name


def test_the_short_names_of_one_document_are_not_used_for_the_next():
    sources = gc.sources_of(ACTS, SECTIONS)
    passage = {"heading": None, "anchor": None, "in_heading": False, "text": "Se fosterhjemsforskriften § 5.", "links": []}
    document = {"document_date": "2026-01-01", "last_changed": None, "passages": [passage]}
    explained = {**document, "names": [{"name": "fosterhjemsforskriften", "href": "https://lovdata.no/dokument/SF/forskrift/2023-10-13-1632"}]}
    assert len(gc.read(explained, sources).places) == 1 and not gc.read({**document, "names": []}, sources).places


def test_the_documents_own_link_to_the_section_is_kept_as_the_basis():
    href = "https://lovdata.no/dokument/NL/lov/2021-06-18-97/KAPITTEL_1#%C2%A71-3"
    got = read("Se barnevernsloven §§ 1-3 og 1-8.", links=[{"text": "1-3", "href": href}])
    assert [(p["section_id"], p["link_basis"]) for p in got.places] == [(key(NEW, "1-3"), "publisher_link"), (key(NEW, "1-8"), "cited_in_text")]
    # a link says which act it is, whatever the date; and a link whose words name something else than the section is no citation of it
    assert [p["link_basis"] for p in read("Se § 1-3.", date=None, links=[{"text": "§ 1-3", "href": href}]).places] == ["publisher_link"]
    assert not read("Følger av integreringsloven, og § 7 i den.", links=[{"text": "integreringsloven", "href": href}]).places


@pytest.mark.parametrize("text, reason", [
    ("Planen skal endres, jf. § 8-5 andre ledd.", "no_act_named"),
    ("Se barnevernsloven § 99-9.", "number_not_in_the_act"),
    ("Se forskrift om barns rettigheter i barnevernsinstitusjon § 9.", "number_twice_in_the_act"),
    ("Vedtak om opphold i utlandet § 3-3.", "not_read"),
])
def test_what_cannot_be_linked_is_counted_by_reason(text, reason):
    got = read(text)
    assert not got.places and got.not_linked == {reason: 1} and reason in gc.REASONS and got.left[0]["cited_as"] in text
