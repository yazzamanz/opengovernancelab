"""Høyesterett's decisions as the court presents them: what is read, and that no person is (issue #153). No network.

The page is put together after the layout of the court's own pages; the case, the company and the people in it are made up.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from domstol import rulings
from domstol.__main__ import Fetcher, SourceError, run_decisions

BASE = "https://www.domstol.no/no/hoyesterett/avgjorelser/"
FULL, OLD_SHAPE, COMMITTEE = (f"{BASE}avgjorelser-2026/hoyesterett---sivil/hr-2026-9001-a/", f"{BASE}2022/hoyesterett---straff/hr-2022-9002-a/", f"{BASE}avgjorelser-2026/ankeutvalget/hr-2026-9003-u/")


def page(number: str = "HR-2026-9001-A", day: str = "26. juni 2026", more: str = "") -> str:
    return f"""<html><body><nav><p>Meny § 1</p></nav><main id="main"><h1>Kommunen kunne kreve betaling for prøving</h1>
<p>H&oslash;yesteretts dom {day}, {number}, (sak nr. 26-000001SIV-HRET), anke over Prøve lagmannsretts dom.</p>
<p>Prøvestad kommune (advokat Kari Testesen) mot A (advokat Per Testesen – rettslig medhjelper: advokat Anne Testesen)</p>
<p>Saken gjelder om kommunen kunne kreve betaling etter prøveloven § 1 da innbyggeren ba om prøving.</p>
<p>Vitnet i saken var Ola Fiktiv Testesen, som forklarte seg om prøvingen etter § 2 i loven.</p>{more}
<p><a href="/globalassets/hr.pdf">Les avgjørelsen fra Høyesterett (PDF)</a></p>
<p><strong>Rettsomr&aring;de</strong>: Forvaltningsrett. Prøveloven § 1</p>
<p><strong>N&oslash;kkelavsnitt</strong>: 41&ndash;42.</p>
<p><strong>Dommere</strong>: Testesen, Prøvesen, Eksempel</p></main></body></html>"""


def test_the_courts_own_words_are_read_and_no_person_is():
    record = rulings.read_page(FULL, page())
    assert (record["number"], record["kind"], record["published"], record["key_paragraphs"]) == ("HR-2026-9001-A", "Dom", "2026-06-26", "41–42")
    assert record["document_title"] == "Kommunen kunne kreve betaling for prøving" and record["area"] == "Forvaltningsrett. Prøveloven § 1"
    assert record["summary"] == ["Saken gjelder om kommunen kunne kreve betaling etter prøveloven § 1 da innbyggeren ba om prøving."]
    assert record["paragraphs_dropped"] == 1, "the paragraph with a full name is left out, and counted"
    whole = json.dumps(record, ensure_ascii=False)
    assert not any(word in whole for word in ("Testesen", "Prøvesen", "Eksempel", "advokat", "sak nr"))
    assert [p["heading"] for p in record["passages"]] == ["area", "summary"]


def test_a_decision_from_before_the_court_took_names_out_is_not_read():
    assert rulings.read_page(OLD_SHAPE, page("HR-2021-9001-A", "31. oktober 2021")) is None
    assert rulings.read_page(OLD_SHAPE, page("HR-2021-9001-A", "1. november 2021"))["published"] == rulings.FIRST_DAY


@pytest.mark.parametrize("text, person", [
    ("Saken ble reist av Ola Fiktiv Testesen mot kommunen.", True), ("Anken gjelder vedtaket til Prøvestad kommune og Statens vegvesen.", False),
    ("Avgjørelsen bygger på praksis fra Den europeiske menneskerettsdomstol.", False), ("Høyesterett viste til Prøvestad Kommune i saken.", False),
    ("To dommere var uenige, og dommer Testesen mente at kravet var ugyldig.", True), ("Alle dommerne i Høyesterett var enige.", False)])
def test_what_looks_like_a_person(text: str, person: bool):
    assert rulings.looks_like_a_person(text) is person


DISSENT = ("To dommere tok dissens når det gjaldt spørsmålet om Jehovas vitner utsetter sine medlemmer for et utilbørlig press mot å melde seg ut, "
           "og dermed krenker medlemmenes rett til fri utmelding.")   # HR-2026-1009-A, the court's own words


@pytest.mark.parametrize("line", [DISSENT, "Dette er i strid med Grunnloven § 97, som verner borgerne mot å gi lover tilbakevirkende kraft.", "Anken forkastes.",
                                  "I og med at frifinnelsen bygde på en uriktig lovanvendelse, blir dommen opphevet.", "Utsorteringen er i tråd med Riksadvokatens direktiv fra 9. juni 2021.",
                                  "A og B er gårdbrukere. De la om til økologisk drift."])
def test_a_sentence_of_the_summary_is_kept_also_when_it_has_the_words_of_a_party_line(line):
    record = rulings.read_page(FULL, page(more=f"<p>{line}</p>"))
    assert line in record["summary"] and record["paragraphs_dropped"] == 1, "the one that is left out is the one with a full name"


@pytest.mark.parametrize("line, counted", [
    ("A mot Prøvestad kommune (advokat Per Testesen)", 0), ("Påtalemyndigheten mot A (advokat Per Testesen)", 0), ("A, B og C mot staten v/Prøvedepartementet", 0),
    ("II.", 0), ("Les avgjørelsen fra Høyesterett (HR-2026-9001-A) i sin helhet", 0), ("Nøkkelavsnitt 23 og 29", 0),
    ("Bakgrunn for Prøvesaken", 1), ("Advokat Per Testesen uttalte at vedtaket var i strid med loven.", 1)])
def test_a_line_that_is_left_out_is_counted_unless_it_is_the_parties_the_judges_or_a_link(line, counted):
    record = rulings.read_page(FULL, page(more=f"<p>{line}</p>"))
    assert len(record["summary"]) == 1 and record["paragraphs_dropped"] == 1 + counted


@pytest.mark.parametrize("head", [
    "<p>Høyesteretts ankeutvalgs kjennelse 26. juni 2026,</p><p>HR-2026-9001-U, (sak nr. 26-1SIV-HRET), sivil sak, anke over dom.</p>",   # as HR-2024-2388-U
    "<p>Høyesteretts ankeutvalgs kjennelse26. juni 2026, HR-2026-9001-U, (sak nr. 26-1SIV-HRET), sivil sak, anke over dom.</p>",          # as HR-2024-2299-U
    "<p>Høyesteretts ankeutvalgs kjennelse, 26.juni 2026, HR-2026-9001-U (sak nr. 26-1SIV-HRET), sivil sak, anke over dom.</p>",          # as HR-2023-766-A
])
def test_the_line_with_the_number_and_the_date_is_read_in_the_ways_the_court_writes_it(head):
    """Eleven of 420 pages were not read on 23 December 2026, and the run stopped: the line was split in two, or had no space before the day or the month."""
    title = "Høyesteretts dom 26. juni 2024 (HR-2024-9009-A) omgjøres ikke"   # as HR-2025-452-U: a title with a number and a date of its own
    record = rulings.read_page(OLD_SHAPE, f"<main><h1>{title}</h1>{head}<p>Kommunen fikk medhold i at kravet var foreldet.</p></main>")
    assert (record["number"], record["kind"], record["published"], record["document_title"]) == ("HR-2026-9001-U", "Kjennelse", "2026-06-26", title)
    assert record["summary"] == ["Kommunen fikk medhold i at kravet var foreldet."] and record["paragraphs_dropped"] == 0


def test_a_page_in_another_layout_is_not_guessed_at():
    for markup in ("<p>Ingen main</p>", "<main><h1>Tittel</h1><p>Uten nummer og dato</p></main>"):
        with pytest.raises(rulings.LayoutChanged):
            rulings.read_page(FULL, markup)


SITEMAP = "".join(f"<url><loc>{a}</loc><lastmod>{d}T10:00:00Z</lastmod></url>" for a, d in (
    (COMMITTEE, "2026-07-01"), (OLD_SHAPE, "2022-03-01"), (FULL, "2026-06-26"), (f"{BASE}2019/hoyesterett---sivil/hr-2019-1-a/", "2019-01-01"),
    ("https://www.domstol.no/no/oslo-tingrett/", "2026-01-01"), ("https://www.domstol.no/globalassets/hr.pdf", "2026-01-01")))


def test_only_the_decisions_pages_are_listed_the_full_bench_first():
    assert [a for a, _ in rulings.addresses(SITEMAP)] == [FULL, COMMITTEE, OLD_SHAPE]


PAGES = {rulings.SITEMAP: SITEMAP, FULL: page(), COMMITTEE: page("HR-2026-9003-U"), OLD_SHAPE: page("HR-2022-9002-A", "1. mars 2022")}


def run(tmp_path: Path, monkeypatch, pages=PAGES, **options):
    monkeypatch.setattr("domstol.__main__.FEWEST_LISTED", 1)
    waits: list[float] = []
    fetcher = Fetcher(tmp_path / "cache", http=lambda a: (200, pages[a].encode()) if a in pages else (404, b""), sleep=waits.append)
    manifest = run_decisions(tmp_path / "out", tmp_path / "cache", fetcher=fetcher, **options)
    return manifest, [json.loads(line) for line in (tmp_path / "out" / "court_decisions.jsonl").read_text("utf-8").splitlines()], fetcher, waits


def test_a_run_waits_between_pages_and_the_next_asks_only_for_what_is_new(tmp_path, monkeypatch):
    manifest, first, fetcher, waits = run(tmp_path / "a", monkeypatch, most=2, retrieved_at="2026-12-20T00:00:00Z")
    assert manifest["ok"] and manifest["left_for_the_next_run"] == 1 and len(first) == 2 and waits == [3.0, 3.0]
    manifest, second, fetcher, _ = run(tmp_path / "b", monkeypatch, before=first, retrieved_at="2026-12-27T00:00:00Z")
    assert fetcher.requested == [rulings.SITEMAP, OLD_SHAPE] and len(second) == 3 and manifest["kept_from_before"] == 2
    changed = {**PAGES, rulings.SITEMAP: SITEMAP.replace("2026-06-26T", "2026-08-01T")}
    _, _, fetcher, _ = run(tmp_path / "c", monkeypatch, pages=changed, before=second)
    assert fetcher.requested == [rulings.SITEMAP, FULL], "a page the court has changed is read again"


def test_nothing_but_a_decisions_page_is_asked_for_and_a_no_stops_the_run(tmp_path, monkeypatch):
    fetcher = Fetcher(tmp_path, http=lambda a: (403, b""))
    for address in ("https://www.domstol.no/globalassets/hr.pdf", "https://lovdata.no/dokument/HRSIV/avgjorelse/hr-2026-1-a"):
        with pytest.raises(SourceError, match="not a page"):
            fetcher.get(address)
    with pytest.raises(SourceError, match="403"):
        fetcher.get(FULL)
    assert fetcher.requested == [FULL]
