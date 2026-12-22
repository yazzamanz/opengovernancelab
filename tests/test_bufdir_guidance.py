"""Bufdir's documents as rows: one per document and section, with no text republished (issue #152). No packs, no network."""

from __future__ import annotations

from bufdir import documents
from ogl_publish import bufdirguidance

from test_bufdir import CIRCULAR, CIRCULAR_PAGE, GUIDE, GUIDE_PAGE, LETTER, LETTER_PAGE
from test_guidance_citations import ACTS, FOSTER, NEW, SECTIONS, act, key

KOMMUNE = "law:2018-06-22-83"
ALL_ACTS = [*ACTS, act(KOMMUNE, "Lov om kommuner og fylkeskommuner (kommuneloven)", "Kommuneloven – koml", "2019-10-28")]
ALL_SECTIONS = [*SECTIONS, {"id": key(KOMMUNE, "25-1"), "document_id": KOMMUNE, "number": "25-1", "ordinal": 0, "status": "in_force"}]


def built() -> tuple[dict, dict]:
    records = [{**documents.read_page(markup, address), "provenance": {"retrieved_at": "2026-12-22T05:06:23Z"}}
               for markup, address in ((GUIDE_PAGE, GUIDE), (CIRCULAR_PAGE, CIRCULAR), (LETTER_PAGE, LETTER))]
    rows, counts = bufdirguidance.rows(records, ALL_ACTS, ALL_SECTIONS)
    return {(r["rundskriv"], r["section_id"]): r for r in rows}, counts


def test_a_row_is_one_document_and_one_section_with_the_documents_own_facts():
    rows, counts = built()
    row = rows["saksbehandlingsrundskrivet", key(FOSTER, "5")]
    assert (row["rundskriv_title"], row["document_kind"], row["published"], row["last_changed"]) == ("Barnevernsrundskrivet", "rundskriv", "2023-03-30", "2026-04-16")
    assert row["cited_as"] == "fosterhjemsforskriften § 5" and row["link_basis"] == "cited_in_text" and row["publisher_notice"] is None
    assert row["section_url"] == CIRCULAR + "#heading-contentlink-4252" and row["section_url"].startswith(bufdirguidance.ADDRESS_START)
    assert rows["saksbehandlingsrundskrivet", key(NEW, "1-3")]["link_basis"] == "publisher_link"
    assert len({r["id"] for r in rows.values()}) == len(rows) == counts["rows"]


def test_the_text_is_not_republished_and_what_is_not_linked_is_counted():
    rows, counts = built()
    assert all(r["comment"] is None and r["comment_characters"] == 0 for r in rows.values())
    assert counts["documents_read"] == 3 and counts["documents_with_a_link"] == 3 and counts["documents_with_a_notice_of_their_own"] == 1
    assert counts["citations_not_linked"] == {
        "name_not_in_the_data": 3,    # barnevernloven of 1992: twice in the guide, once in the letter
        "number_not_in_the_act": 1}   # § 3-1 in the title of the letter, which the act of this test does not have


def test_the_publishers_notice_stands_word_for_word_with_the_day_it_was_read():
    rows, _ = built()
    [row] = [r for (name, _), r in rows.items() if name.startswith("veileder_internkontroll")]
    assert row["section_id"] == key(KOMMUNE, "25-1") and row["publisher_notice_read"] == "2026-12-22"
    assert row["publisher_notice"].endswith("ny barnevernslov som trådte i kraft 1. januar 2023.")


def test_a_section_cited_more_than_once_lists_each_heading_once():
    rows, _ = built()
    row = rows["51377-2-2023", key(NEW, "12-5")]
    assert row["cited_places"] == [{"heading": "Det rettslige grunnlaget", "url": LETTER, "cited_as": "barnevernsloven § 12-5", "times": 1}]
    twice = {**documents.read_page(CIRCULAR_PAGE.replace("</main>", "<p>Se barnevernsloven § 1-3.</p></main>"), CIRCULAR), "provenance": {"retrieved_at": "2026-12-22T05:06:23Z"}}
    [row] = [r for r in bufdirguidance.rows([twice], ALL_ACTS, ALL_SECTIONS)[0] if r["section_id"] == key(NEW, "1-3")]
    assert [(p["heading"], p["times"]) for p in row["cited_places"]] == [("42.5 Valg av fosterhjem", 2)]
