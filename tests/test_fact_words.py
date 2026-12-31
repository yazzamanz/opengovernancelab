"""The source's own words for a fact, looked up when the build runs (issue #669). Nothing is fetched here."""

from __future__ import annotations

import contextlib
import json
import socket
import struct
import sys
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish import factwords
from ogl_publish.build import BuildFailed
from ogl_publish.factwords import Words, faults, is_place, key, rows_with, sentence_with
from ogl_publish.issuefacts import Facts
from ogl_publish.kommunebrief import check, proof_faults

from test_kommune_brief import figures, held, with_briefs  # noqa: F401
from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fact_words  # noqa: E402

DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
URL = "https://example.no/budsjett"   # the address of the fact "bygg" in the small brief
PLACE = {"words": ["vedtar et nytt bygg"]}
SAID = "Kommunestyret vedtar et nytt bygg."


def looking(*places: dict) -> dict:
    """The small brief, with the fact "bygg" looked up in the places."""
    brief = held()
    del brief["facts"]["bygg"]["passages"]
    brief["facts"]["bygg"]["find"] = list(places)
    return brief


def read(words: list[str] | None, place: dict = PLACE, why: str | None = None, day: str | None = "2026-12-27") -> dict:
    return {"key": key(URL, place), "url": place.get("url", URL), "words": words, "read_on": day, "why": why}


def bygg(row: dict) -> dict:
    return next(f for f in row["facts"] if f["id"] == "bygg")


# --- what a sentence and a line are ---------------------------------------------------------------------------------------

def test_the_whole_sentence_is_shown_and_never_the_fragment_alone():
    page = ["Budsjett 2027", "Planen er stram. Kommunestyret vedtar et nytt\u00a0bygg, 3. mai 2027.12 Det koster mye."]
    assert sentence_with(page, "vedtar et nytt bygg") == "Kommunestyret vedtar et nytt bygg, 3. mai 2027.", "without the number of the footnote"
    assert sentence_with(["5.1 Nye bygg Kommunestyret vedtar et nytt bygg."], "Kommunestyret vedtar") == SAID, "a heading is no part of the sentence"
    assert sentence_with(page, "river et bygg") is None


def test_a_fragment_that_fits_two_places_proves_nothing():
    assert sentence_with(["Vi bygger nå. Vi bygger siden."], "bygger") is None
    assert sentence_with(["Vi bygger nå.", "Vi bygger nå."], "bygger") == "Vi bygger nå.", "the same sentence twice is one"
    lines = ["3336 Rollag 5", "33361 Rollag 4"]
    assert rows_with(lines, "3336") is None and rows_with(lines, "3336", every=True) == lines


def test_what_a_long_report_says_again_is_the_same_sentence():
    """Issue #1050: Riksrevisjonen's reports say each conclusion in a list, in a heading with a number and in the text."""
    report = ["1.2 Oversikten er for dårlig ...................... 8", "Konklusjoner • Oversikten er for dårlig • Kravene er mange o Særlig for små kommuner", "5.1 Oversikten er for dårlig", "Oversikten er for dårlig."]
    assert sentence_with(report, "Oversikten er") == "Oversikten er for dårlig.", "with its full stop, where one of the places has it"
    assert sentence_with(["5.1 Oversikten er for dårlig", "Oversikten er for dårlig."], "er for dårlig") == "Oversikten er for dårlig."
    assert sentence_with(report, "Kravene er") == "Kravene er mange", "a point in a list ends where the next begins"
    assert sentence_with(report[:1], "Oversikten er") is None, "the list of contents says nothing"
    assert sentence_with(["Vi ber om at staten", "Vi ber om at staten og kommunen"], "Vi ber om at staten") == "Vi ber om at staten", "the fragment alone comes first"
    assert sentence_with(["Systemet ved St. Olavs hospital truet sikkerheten."], "Systemet ved") == "Systemet ved St. Olavs hospital truet sikkerheten."


def test_a_line_of_a_table_is_shown_whole():
    assert rows_with(["Bø", "Bømlo"], "Bø") == ["Bø"], "a line that is the name and nothing more"
    assert rows_with(["Nr | Navn | Sone", " | | Rollag | 5 | "], "Rollag") == ["Rollag | 5"]


# --- the gate ---------------------------------------------------------------------------------------------------------------

def test_the_words_the_program_found_stand_beside_the_fact_with_the_day_and_the_other_place(figures):  # noqa: F811
    other = {"url": "https://example.no/tabell.csv", "title": "Tabellen", "rows": ["Bygg | 12"]}
    row, reasons = check(looking(PLACE, other), figures, words=Words([read([SAID]), read(["Bygg | 12"], other, day="2026-12-25")]))
    fact = bygg(row)
    assert reasons == [] and fact["passages"] == [SAID, "Bygg | 12"] and (fact["proof"], fact["no_proof"]) == ("words", None)
    assert fact["read_on"] == "2026-12-25", "the oldest of the days"
    assert fact["also"] == [{"title": "Tabellen", "url": "https://example.no/tabell.csv"}]


@pytest.mark.parametrize("given, why", [([], "not_read"), ([read(None, why="not_found", day=None)], "not_found")])
def test_a_fact_whose_source_did_not_give_the_words_says_so(figures, given, why):  # noqa: F811
    row, reasons = check(looking(PLACE), figures, words=Words(given))
    assert reasons == [] and (bygg(row)["proof"], bygg(row)["no_proof"], bygg(row)["passages"]) == (None, why, [])


def test_a_row_over_several_lines_goes_on_to_the_line_that_ends_it():
    lines = ["2025–2026 8 Et tilbod for barn som gjer", "gjenteken kriminalitet", "Nei", "2025–2026 9 Noe annet Nei", "2025–2026 10 Uten slutt", *["mer"] * 6]
    assert rows_with(lines, "2025–2026 8", until="Nei") == ["2025–2026 8 Et tilbod for barn som gjer gjenteken kriminalitet Nei"] and rows_with(lines, "2025–2026 9", until="Nei") == ["2025–2026 9 Noe annet Nei"]
    assert rows_with(lines, "2025–2026 10", until="Nei") is None and rows_with(lines, "2025–2026", until="Nei") is None
    assert is_place({"rows": ["2025–2026 8"], "until": "Nei"}) and not is_place({"words": ["2025–2026 8"], "until": "Nei"}) and not is_place({"rows": ["12"], "every": True, "until": "Nei"})
    assert key(URL, {"rows": ["12"]}) != key(URL, {"rows": ["12"], "until": "Nei"})


def test_a_paragraph_of_a_section_ends_where_the_next_number_begins():
    said = "(1) Kommunen kan gi forskrift etter § 1-1 .\n(2) Avgiften gjelder for alle. (3) Den er lav."
    assert sentence_with([said], "Avgiften gjelder") == "Avgiften gjelder for alle." and sentence_with([said], "kan gi forskrift") == "(1) Kommunen kan gi forskrift etter § 1-1 ."


def test_half_a_proof_is_none(figures):  # noqa: F811
    row, _ = check(looking(PLACE, {"words": ["står ikke der"]}), figures, words=Words([read([SAID])]))
    assert bygg(row)["passages"] == [] and bygg(row)["no_proof"] == "not_read"


TABLES = {
    "kommune_outlook_measure": [{"id": "dsb-ros", "asked": "Når ble analysen gjort?"}],
    "kommune_outlook_figure": [{"measure_id": "dsb-ros", "region_code": "0301", "text": "2024"}, {"measure_id": "dsb-ros", "region_code": "9999", "text": "2019"}],
    "ministry_consultation": [{"id": "c1", "title": "Høring om bygg", "deadline": "2027-03-19", "list_saved": "2026-12-25"}],
    "section": [{"id": "s1", "document_id": "law:x", "number": "11", "text": "Et organ kan bruke systemer.\nDet skal si fra.", "lovdata_url": "https://lovdata.no/x/§11"}],
    "document": [{"id": "law:x", "title": "Lov om prøver", "short_title": "Prøveloven", "eli": "https://lovdata.no/x", "in_force_state": "not_in_force", "date_in_force_raw": "Kongen bestemmer"}],
}
LAW = {"section_id": "s1", "words": ["kan bruke systemer"], "in_force_state": "not_in_force"}


def test_what_the_build_holds_is_looked_up_there(figures):  # noqa: F811
    words = Words(rows=lambda name: TABLES.get(name, []), answered_on="2026-12-24")
    row, reasons = check(looking({"answers": ["dsb-ros"]}), figures, words=words)
    assert reasons == [] and bygg(row)["passages"] == ["Når ble analysen gjort? 2024"] and bygg(row)["read_on"] == "2026-12-24"
    row, reasons = check(looking(LAW, {"consultation": "c1"}), figures, words=words)
    assert reasons == [] and bygg(row)["passages"] == ["Et organ kan bruke systemer.", "I kraft fra: Kongen bestemmer", "Høring om bygg Frist: 2027-03-19"]
    assert bygg(row)["also"] == [{"title": "Prøveloven § 11", "url": "https://lovdata.no/x/§11"}]


def test_a_law_that_has_come_into_force_takes_the_summary_out(figures):  # noqa: F811
    """The sentence says that the law does not apply yet, so it would be wrong, and not only without proof."""
    now = {**TABLES, "document": [{**TABLES["document"][0], "in_force_state": "in_force"}]}
    row, reasons = check(looking(LAW), figures, words=Words(rows=lambda name: now.get(name, [])))
    assert row is None and reasons == ["law_in_another_state: bygg"]


def test_a_fact_that_is_true_in_force_or_not_stays_when_the_law_comes_into_force(figures):  # noqa: F811
    now = {**TABLES, "document": [{**TABLES["document"][0], "in_force_state": "in_force"}]}
    row, reasons = check(looking({**LAW, "in_force_state": "any"}), figures, words=Words(rows=lambda name: now.get(name, [])))
    assert reasons == [] and bygg(row)["passages"] == ["Et organ kan bruke systemer."]
    assert check(looking({**LAW, "in_force_state": "any", "section_id": "gone"}), figures, words=Words(rows=lambda name: now.get(name, [])))[0] is None


# --- the hard check ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fact, wrong", [
    ({}, ["fact_without_proof"]), ({"passages": []}, ["fact_without_proof"]), ({"passages": [SAID]}, []), ({"ssb": {"contents": ["KOSx"]}}, []), ({"find": [PLACE]}, []),
    ({"no_proof": "refused"}, []), ({"no_proof": "not_read"}, ["reason_not_known"]), ({"no_proof": "refused", "find": [PLACE]}, ["more_than_one_proof"]),
    ({"find": [{"words": ["n"]}]}, ["place_not_read"]), ({"find": [{"words": [SAID], "said": SAID}]}, ["place_not_read"]), ({"find": [{"words": [SAID], "url": "https://example.no"}]}, ["place_not_read"]),
    ({"find": [{"section_id": "s1", "words": [SAID]}]}, ["place_not_read"]),
    ({"no_proof": "refused", "asked_on": "2026-12-29"}, []), ({"no_proof": "refused", "asked_on": "29.12.2026"}, ["asked_on_not_read"]),
    ({"passages": [SAID], "asked_on": "2026-12-29"}, ["asked_on_not_read"]),
])
def test_a_fact_has_one_proof_or_says_plainly_why_not(fact: dict, wrong: list[str]):
    assert faults({"source": "plan", "statement": "Et bygg.", **fact}) == wrong


def test_a_fact_without_proof_stops_the_build_and_the_note_counts_the_rest(tmp_path: Path):
    brief = held()
    del brief["facts"]["bygg"]["passages"]
    build = with_briefs(tmp_path / "none", brief)
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert len(failed) == 2 and failed[0] == "kommune brief: every fact in the drafts has the source's own words, an exact address at SSB or a reason why not"
    with pytest.raises(BuildFailed, match="fact_without_proof: bygg"):
        build.write(tmp_path / "builds")
    brief["facts"]["bygg"]["no_proof"] = "refused"
    build = with_briefs(tmp_path / "said", brief)
    assert [c for c in build.checks if not c["passed"]] == []
    assert build.notes["kommune_brief"]["proof"] == {"facts": 6, "words": 1, "ssb": 3, "worked_out": 1, "without": ["0301 bygg: refused"]}


def test_the_day_the_site_said_no_goes_with_the_fact_to_the_page(tmp_path: Path):
    brief = held()
    del brief["facts"]["bygg"]["passages"]
    brief["facts"]["bygg"].update(no_proof="refused", asked_on="2026-12-29")
    build = with_briefs(tmp_path, brief)
    build.write(tmp_path / "builds")
    facts = build.rows("kommune_brief")[0]["facts"]
    assert next((f["no_proof"], f["asked_on"]) for f in facts if f["id"] == "bygg") == ("refused", "2026-12-29")
    assert [f["id"] for f in facts if "asked_on" in f] == ["bygg"]


def test_no_summary_says_regjeringen_said_no_unless_it_was_asked():
    """Issue #1134. No program that reads for the summaries asks regjeringen.no, so «refused» needs the day somebody did."""
    briefs = [d for line in DRAFTS.read_text("utf-8").splitlines() if (d := json.loads(line))["kind"] in ("kommune_brief", "country_brief", "ministry_brief")]
    said = {f"{b['id']} {n}": f.get("asked_on") for b in briefs for n, f in b["facts"].items()
            if f.get("no_proof") == "refused" and "regjeringen.no" in str(f.get("url", b["sources"][f["source"]]["url"]))}
    assert said == {"country_brief-EAK budsjett": "2026-12-29", "kommune_brief-3212 budsjett27": "2026-12-29"}


def test_every_fact_in_the_repositorys_summaries_has_its_proof():
    """What the build holds hard, seen before a build. Two facts rest on a circular at regjeringen.no and one on a Danish newspaper; both sites refuse programs."""
    briefs = [d for line in DRAFTS.read_text("utf-8").splitlines() if (d := json.loads(line))["kind"] in ("kommune_brief", "country_brief", "ministry_brief")]
    assert len(briefs) > 36 and [(b["id"], wrong) for b in briefs if (wrong := proof_faults(b))] == []
    assert sorted(f"{b['id']} {n}" for b in briefs for n, f in b["facts"].items() if f.get("no_proof")) == ["country_brief-EAK budsjett", "kommune_brief-3212 budsjett27", "ministry_brief-Landbruks- og matdepartementet dansk"]


def test_no_fact_about_loans_in_robek_rests_on_the_file_that_is_closed_to_programs():
    """Issue #1042: Statsforvalteren's file is closed by robots.txt. An open NOU says the same, and so does kommuneloven § 28-3, which the build holds."""
    briefs = {d["region_code"]: d for line in DRAFTS.read_text("utf-8").splitlines() if (d := json.loads(line))["kind"] == "kommune_brief"}
    for code in ("1515", "1517", "5610"):
        fact = briefs[code]["facts"]["sf-lan"]
        assert "statsforvalteren.no" not in briefs[code]["sources"][fact["source"]]["url"]
        assert [p.get("section_id") for p in fact["find"]] == [None, "section:2018-06-22-83:kapittel-8-kapittel-2-paragraf-3"]


def test_the_nou_read_in_a_copy_names_the_copy_and_its_edition():
    """AGENTS.md rule 2: regjeringen.no answers a program with a robot check, so NOU 2026: 12 is read in YS's copy. The file says which day it was handed over."""
    drafts = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines()]
    told = json.loads((ROOT / "scripts" / "kommune_briefs" / "kommuner.json").read_text("utf-8"))
    named = [s for d in [*drafts, told] if isinstance(d.get("sources"), dict) for s in d["sources"].values() if "NOU-2026-12" in s.get("url", "")]
    assert len(named) > 7 and {(s["publisher"], s["title"]) for s in named} == {("Helsereformutvalget, i kopi hos YS", "NOU 2026: 12 Én helsetjeneste, avgitt 2. november 2026")}


def test_every_fact_a_new_summary_may_name_says_where_its_words_stand():
    """The facts for all kommuner that scripts/kommune_briefs/brief.py puts into a line of the drafts: without a proof the build would stop on the line."""
    sys.path.insert(0, str(ROOT / "scripts" / "kommune_briefs"))
    import brief

    held_facts = json.loads((ROOT / "scripts" / "kommune_briefs" / "kommuner.json").read_text("utf-8"))
    assert [n for n, f in held_facts["for_all"].items() if faults(f)] == []
    wrong = [(code, name) for code, k in held_facts["kommuner"].items() for name, said in k["facts"].items() if not all(map(is_place, brief._find(name, said, code, k["name"])))]
    assert wrong == []


# --- the program that reads -------------------------------------------------------------------------------------------------

PAGE = f"<html><body><h2>Bygg</h2><p>{SAID} Det koster.</p><table><tr><th>Nr</th><th>Navn</th></tr>\n<tr><td>12</td>\n<td>Bygg &amp; vei</td></tr></table></body></html>".encode()


def places(*more: dict) -> dict:
    return fact_words.places([looking(PLACE, *more)])


def test_the_program_finds_the_sentence_and_the_row_and_asks_for_a_page_once():
    asked = []
    rows = fact_words.run(places({"rows": ["12 | Bygg"]}), date(2026, 12, 27), get=lambda url: asked.append(url) or PAGE)
    assert asked == [URL] and sorted(w for r in rows for w in r["words"]) == ["12 | Bygg & vei", SAID]
    assert {r["read_on"] for r in rows} == {"2026-12-27"} and {r["why"] for r in rows} == {None}


def test_only_the_places_outside_the_build_are_asked_for():
    assert places({"answers": ["dsb-ros"]}, {"consultation": "c1"}, LAW).keys() == {key(URL, PLACE)}


def test_a_line_break_in_the_html_does_not_end_a_sentence():
    """Stortinget's pages break the lines of the HTML in the middle of a sentence (issue #1050)."""
    page = b"<html><h2>Vedtak</h2>\n<p>Kommunestyret vedtar\r\n et nytt\n bygg.</p><div>Neste<p>Saken er ferdig.</p></div></html>"
    assert fact_words.text_of(URL, lambda _: page)[0] == ["Vedtak", "Kommunestyret vedtar et nytt bygg.", "Neste", "Saken er ferdig."]


def test_the_wait_between_two_questions_is_as_long_as_the_site_asks_for(monkeypatch):
    waits, asking = [], fact_words.asking
    monkeypatch.setattr(fact_words.time, "sleep", waits.append)
    monkeypatch.setattr(asking, "delay", lambda url: 5.0)
    monkeypatch.setattr(asking, "get", lambda url: PAGE)
    monkeypatch.setattr(fact_words.run, "__defaults__", (None, asking.get, fact_words.PAUSE))
    monkeypatch.setattr(fact_words.text_of, "__defaults__", (asking.get,))
    fact_words.run(places({"url": "https://example.no/to", "title": "To", "words": [SAID]}), date(2026, 12, 27))
    assert waits == [5.0]


def test_the_site_says_in_robots_txt_how_long_to_wait(monkeypatch):
    import urllib.robotparser

    rules = urllib.robotparser.RobotFileParser()
    rules.parse(["User-agent: *", "Crawl-delay: 5"])
    monkeypatch.setattr(fact_words.asking, "_rules", lambda root: ("", rules))
    assert fact_words.asking.delay(URL) == 5.0 and fact_words.asking.delay("https://lovdata.no/x") == 0.0


def _refuses(url: str) -> bytes:
    raise OSError("no")


def test_a_source_that_does_not_answer_leaves_a_reason_and_what_was_read_before_is_used_for_a_time(tmp_path: Path):
    day, folder = date(2026, 12, 1), str(tmp_path)
    assert [(r["words"], r["why"]) for r in fact_words.run(places(), day, folder, _refuses)] == [(None, "not_read")]
    assert fact_words.run(places(), day, folder, lambda _: PAGE)[0]["words"] == [SAID]
    asked = []
    assert fact_words.run(places(), day + timedelta(days=5), folder, lambda url: asked.append(url) or PAGE)[0]["read_on"] == "2026-12-01" and asked == []
    late = fact_words.run(places(), day + timedelta(days=20), folder, _refuses)[0]
    assert (late["words"], late["read_on"]) == ([SAID], "2026-12-01"), "with the day it was read"
    assert fact_words.run(places(), day + timedelta(days=31), folder, _refuses)[0]["why"] == "not_read"


def test_a_source_that_has_changed_its_words_is_not_quoted_from_before(tmp_path: Path):
    fact_words.run(places(), date(2026, 12, 1), str(tmp_path), lambda _: PAGE)
    row = fact_words.run(places(), date(2026, 12, 10), str(tmp_path), lambda _: b"<html><p>Bygget er utsatt.</p></html>")[0]
    assert (row["words"], row["why"], row["read_on"], row["missing"], row["new"]) == (None, "not_found", None, ["vedtar et nytt bygg"], False), "it fitted before: the source has changed"


def test_a_place_that_has_never_fitted_is_new_and_one_that_fitted_once_is_remembered_however_old(tmp_path: Path):
    """Issue #1287: only a fragment that has never fitted is a typo; a page someone else edited must not stop the build."""
    folder, changed = str(tmp_path), lambda _: b"<html><p>Bygget er utsatt.</p></html>"
    assert "new" not in fact_words.run(places(), date(2026, 12, 1), folder, changed, pause=0)[0], "no earlier run: nobody can tell"
    assert fact_words.run(places(), date(2026, 12, 2), folder, changed, pause=0)[0]["new"] is True, "an earlier run, and it never fitted"
    fact_words.run(places(), date(2026, 12, 3), folder, lambda _: PAGE, pause=0)
    for day in (date(2026, 12, 10), date(2027, 3, 1)):   # asked again after six days, and again after the words are too old to be used
        assert fact_words.run(places(), day, folder, changed, pause=0)[0]["new"] is False


def test_the_fragment_that_fits_no_place_is_named_and_one_that_fits_is_not():
    place = {"words": ["vedtar et nytt bygg", "vedtar et nyt bygg"], "rows": ["12 | Bygg", "13 | Bygg"]}
    assert factwords.missing_at(place, [SAID, "12 | Bygg | 4"]) == ["vedtar et nyt bygg", "13 | Bygg"]
    assert factwords.missing_at(PLACE, [SAID, SAID.replace(".", " i år.")]) == ["vedtar et nytt bygg"], "two sentences that differ: no one place"
    assert "missing" not in fact_words.run(places(), date(2026, 12, 1), get=_refuses, pause=0)[0], "a source that did not answer says nothing of the fragments"


@contextlib.contextmanager
def local_site(monkeypatch, port: int = 0):
    """A site on this machine, on ``port`` or a free one, whose robots.txt no test has read. It does to each request for a page what stands next in ``answers``: "reset", "close" or a status code. ``robots`` holds the same for robots.txt, which else answers."""
    monkeypatch.setattr(fact_words.asking, "PAUSE", 0)
    fact_words.asking._rules.cache_clear()   # robots.txt is kept by address, and a port comes back (issue #1482)
    for name in ("http_proxy", "HTTP_PROXY", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(name, raising=False)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            rules = self.path == "/robots.txt"
            (self.server.asked_robots if rules else self.server.asked).append(self.path)
            todo = (self.server.robots.pop(0) if self.server.robots else 200) if rules else self.server.answers.pop(0)
            if isinstance(todo, int):
                return self.answer(todo, b"User-agent: *\nDisallow: /closed\n" if rules else PAGE)
            if todo == "reset":   # lingering for no time sends a reset instead of an orderly end
                self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                self.connection.close()
            self.close_connection = True

        def answer(self, status, body):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as site:
        site.asked, site.answers, site.asked_robots, site.robots = [], [], [], []
        threading.Thread(target=site.serve_forever, daemon=True).start()
        yield site
        site.shutdown()


@pytest.fixture
def server(monkeypatch):
    with local_site(monkeypatch) as site:
        yield site


@pytest.mark.parametrize("answers, path, asked, words, why", [
    (["reset", 200], "/a", 2, [SAID], None),
    (["reset", "reset"], "/a", 2, None, "not_read"),
    (["close"], "/a", 1, None, "not_read"),
    ([403], "/a", 1, None, "not_read"),
    ([429], "/a", 1, None, "not_read"),
    ([503], "/a", 1, None, "not_read"),
    ([], "/closed", 0, None, "not_read"),
])
def test_a_reset_connection_is_asked_once_more_and_nothing_else_is(server, answers: list, path: str, asked: int, words, why):
    server.answers = list(answers)
    url = f"http://127.0.0.1:{server.server_port}{path}"
    (row,) = fact_words.run({"k": (url, PLACE)}, date(2026, 12, 27), pause=0)
    assert (len(server.asked), row["words"], row["why"]) == (asked, words, why)


@pytest.mark.parametrize("robots, path, asked_robots, asked, words", [
    (["reset"], "/a", 2, 1, [SAID]),
    (["reset"], "/closed", 2, 0, None),
    (["reset", "reset"], "/a", 2, 0, None),
    (["close"], "/a", 1, 0, None),
    ([403], "/a", 1, 0, None),
    ([429], "/a", 1, 0, None),
])
def test_robots_txt_is_asked_once_more_after_a_reset_and_still_obeyed(server, robots: list, path: str, asked_robots: int, asked: int, words):
    server.robots, server.answers = list(robots), [200]
    (row,) = fact_words.run({"k": (f"http://127.0.0.1:{server.server_port}{path}", PLACE)}, date(2026, 12, 27), pause=0)
    assert (len(server.asked_robots), len(server.asked), row["words"]) == (asked_robots, asked, words)


def test_a_second_server_on_the_same_port_is_asked_for_its_own_robots_txt(monkeypatch):
    """Issue #1482: the first server's robots.txt closes it, and that answer must not stand for the next one."""
    port, told = 0, []
    for robots in (403, 200):
        with local_site(monkeypatch, port) as site:
            port, site.robots, site.answers = site.server_port, [robots], [200]
            (row,) = fact_words.run({"k": (f"http://127.0.0.1:{port}/a", PLACE)}, date(2026, 12, 27), pause=0)
            told.append((len(site.asked_robots), len(site.asked), row["words"]))
    assert told == [(1, 0, None), (1, 1, [SAID])]


def test_the_ministries_site_and_lovdata_are_never_asked():
    for url in ("https://www.regjeringen.no/no/x", "https://lovdata.no/x"):
        with pytest.raises(OSError):
            fact_words.text_of(url)


# --- the audit's own words when the page of its recommendation does not answer (issue #1499) ----------------------------------

RECOMMENDATION = "https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Innstillinger/Stortinget/2025-2026/inns-202526-083s/"
AUDIT = {"id": "storting:audit:12", "recommendation_url": RECOMMENDATION, "conclusions": [{"text": "Elever og lærere mangler læremidler i skolen. Manglene er størst i grunnskolen.", "items": []}],
         "advice": [{"kind": "item", "text": "Riksrevisjonen anbefaler at Kunnskapsdepartementet", "items": ["sørger for bedre tilgang på tilpassede læremidler"]}],
         "graded_sentences": [{"text": "Det er ikke tilfredsstillende at mange skoler mangler bøker.", "items": []}]}
WHOLE = {"url": RECOMMENDATION + "?all=true", "title": "Hele innstillingen på én side", "words": ["Manglene er størst i grunnskolen", "sørger for bedre tilgang"]}


def audited(*read: dict, audits: tuple[dict, ...] = (AUDIT,)) -> Words:
    return Words(read, rows=lambda name: list(audits) if name == factwords.AUDITS else [], audits_read_on="2026-12-30")


def test_when_the_page_does_not_answer_the_words_come_from_the_audit_row_and_the_fact_says_so():
    seen = audited().of({"find": [WHOLE]}, RECOMMENDATION, "")
    assert seen["passages"] == ["Manglene er størst i grunnskolen.", "sørger for bedre tilgang på tilpassede læremidler"] and seen["no_proof"] is None
    assert seen["audit"] == ["storting:audit:12"] and seen["read_on"] == "2026-12-30" and seen["places"][0]["read_on"] == "2026-12-30"
    graded = {**WHOLE, "words": ["Det er ikke tilfredsstillende at mange skoler"]}
    assert audited().of({"find": [graded]}, RECOMMENDATION, "")["passages"] == ["Det er ikke tilfredsstillende at mange skoler mangler bøker."], "a graded passage is Riksrevisjonen's own words too"
    did_not_answer = {"key": key(RECOMMENDATION, WHOLE), "url": WHOLE["url"], "words": None, "read_on": None, "why": "not_read"}
    assert audited(did_not_answer).of({"find": [WHOLE]}, RECOMMENDATION, "")["audit"] == ["storting:audit:12"]


def test_the_page_comes_first_and_a_page_that_lost_the_words_is_not_saved_by_the_audit():
    answered = {"key": key(RECOMMENDATION, WHOLE), "url": WHOLE["url"], "words": ["Fra siden."], "read_on": "2026-12-31", "why": None}
    assert (lambda s: (s["passages"], s["audit"], s["read_on"]))(audited(answered).of({"find": [WHOLE]}, RECOMMENDATION, "")) == (["Fra siden."], [], "2026-12-31")
    gone = {**answered, "words": None, "read_on": None, "why": "not_found"}
    assert (lambda s: (s["passages"], s["no_proof"], s["audit"]))(audited(gone).of({"find": [WHOLE]}, RECOMMENDATION, "")) == ([], "not_found", [])


@pytest.mark.parametrize("place, audits", [
    ({**WHOLE, "words": ["står ikke i revisjonen"]}, (AUDIT,)),   # a fragment the audit does not have: never a guess
    ({**WHOLE, "words": ["Manglene er størst i grunnskolen", "står ikke i revisjonen"]}, (AUDIT,)),   # half a proof is none
    ({**WHOLE, "url": "https://www.stortinget.no/annen/?all=true"}, (AUDIT,)),   # no audit has this page
    (WHOLE, ({**AUDIT, "recommendation_url": None},)),
    ({"url": WHOLE["url"], "title": WHOLE["title"], "rows": ["Manglene"]}, (AUDIT,)),   # the lines of a table are not in an audit row
    ({**WHOLE, "words": ["mangler"]}, ({**AUDIT, "conclusions": [{"text": "Elever mangler bøker.", "items": []}, {"text": "Lærere mangler tid.", "items": []}]},)),   # two places
])
def test_a_fact_with_no_tie_to_an_audit_stays_not_read(place: dict, audits: tuple[dict, ...]):
    seen = audited(audits=audits).of({"find": [place]}, RECOMMENDATION, "")
    assert (seen["passages"], seen["no_proof"], seen["audit"]) == ([], "not_read", [])


def test_a_riksrevisjonen_fact_looks_on_its_recommendation_or_on_the_report_the_committee_has_not_yet_dealt_with():
    """The tie is by address. A fact that looks in the report itself (``/dokumentserien/``) or its case has no recommendation yet, so no audit row has its words,
    and it says «not_read» when stortinget.no does not answer. Any other address would miss the audit's words without a reason."""
    briefs = [json.loads(line) for line in DRAFTS.read_text("utf-8").splitlines() if '"ministry_brief"' in line]
    places = [p.get("url", b["sources"][f["source"]]["url"]) for b in briefs for f in b["facts"].values() if b["sources"][f["source"]]["publisher"] == "Riksrevisjonen" for p in f.get("find", [])]
    tied = [u for u in places if "/Publikasjoner/Innstillinger/" in u]
    assert tied and [u for u in places if u not in tied and "/dokumentserien/" not in u and "/Saker/Sak/" not in u] == []


# --- the page ---------------------------------------------------------------------------------------------------------------

@needs_node
@pytest.mark.parametrize("fact, said, not_said", [
    ({"passages": [SAID], "proof": "words", "no_proof": None, "also": [{"title": "Tabellen", "url": "https://example.no/tabell.csv"}]}, ["Står i kilden", f"«{SAID}»", "Se også", "Tabellen"], "Ikke vist"),
    ({"passages": [], "proof": None, "no_proof": "refused", "also": []}, ["Ikke vist med kildens ord", "slipper ikke programmet vårt inn", "Åpne kilden og se selv."], "Står i kilden"),
    ({"passages": [], "proof": None, "no_proof": "refused", "asked_on": "2026-12-29", "also": []}, ["slapp ikke programmet vårt inn da vi spurte 29.12.2026", "Åpne kilden og se selv."], "slipper ikke"),
    ({"passages": [], "proof": None, "no_proof": "not_read", "also": []}, ["Ikke vist med kildens ord", "svarte ikke da siden ble laget"], "Står i kilden"),
    ({"passages": [], "proof": None, "no_proof": "not_found", "also": []}, ["Ikke vist med kildens ord", "fant ikke igjen ordene"], "Står i kilden"),
    ({"passages": [SAID], "proof": "words", "no_proof": None, "also": [], "audit": ["storting:audit:7"]}, ["Står i kilden", f"«{SAID}»", "Stortingets nettside svarte ikke", "det Riksrevisjonen selv skriver i den samme innstillingen"], "Ikke vist"),
    ({"passages": [SAID], "proof": "words", "no_proof": None, "also": [], "audit": []}, ["Står i kilden"], "Stortingets nettside svarte ikke"),
])
def test_the_page_shows_the_words_or_says_why_it_cannot(fact: dict, said: list[str], not_said: str):
    whole = {"id": "bygg", "statement": "Et bygg er vedtatt.", "from": "source", "publisher": "Prøve kommune", "title": "Budsjett", "url": URL, "read_on": "2026-12-27", "exact": [], "worked_out": False, **fact}
    shown = text(render("(f => kiProof(f))", {"__args": [whole]}))
    assert all(words in shown for words in said) and not_said not in shown, shown


def test_stortingets_list_of_decisions_gives_one_line_for_each_decision():
    page = """<?xml version="1.0"?><stortingsvedtak_oversikt><stortingsvedtak_liste><stortingsvedtak><stortingsvedtak_tekst>&lt;p&gt;
      Stortinget ber om &amp;quot;noe&amp;quot;.&lt;/p&gt;&lt;p&gt;Det haster.&lt;/p&gt;</stortingsvedtak_tekst></stortingsvedtak></stortingsvedtak_liste></stortingsvedtak_oversikt>""".encode()
    assert fact_words.text_of("https://data.stortinget.no/x", lambda _: page)[1] == ['Stortinget ber om "noe". Det haster.']


def test_a_table_that_sets_the_whole_page_is_not_read_as_a_row():
    page = b"<html><table><tr><td><h3>Article 1</h3><p>A ship is a ship.</p></td></tr></table></html>"
    assert "A ship is a ship." in " ".join(fact_words.text_of(URL, lambda _: page)[0])


def test_what_a_ministrys_issues_are_tied_to_is_read_too():
    asked = fact_words.issue_places([{"kind": "ministry_issues"}])
    assert fact_words.issue_places([{"kind": "ministry_brief"}]) == {} and len(asked) > 400
    assert not [u for u, _ in asked.values() if "regjeringen.no" in u or "lovdata.no" in u] and {u.split("?")[0] for u, _ in asked.values()} >= {"https://data.stortinget.no/eksport/stortingsvedtak"}


def test_what_the_work_a_ministry_could_ease_rests_on_is_read_too():
    """Issue #1121: a build with only the work that could be eased still reads the words its figures stand in, at UDI's own copy and not at regjeringen.no."""
    asked = fact_words.issue_places([{"kind": "ministry_work"}])
    assert asked == fact_words.issue_places([{"kind": "ministry_issues"}]) and "https://www.udi.no/globalassets/om-udi/arsrapport-2025.pdf" in {u for u, _ in asked.values()}


def test_the_central_banks_file_of_rates_gives_a_line_for_each_day_and_currency():
    page = b'<?xml version="1.0"?><gesmes:Envelope><Cube><Cube time="2026-12-23"><Cube currency="USD" rate="1.0678"/><Cube currency="NOK" rate="10.625"/></Cube>\n<Cube time="2026-12-22"><Cube currency="NOK" rate="10.6"/></Cube></Cube></gesmes:Envelope>'
    assert fact_words.text_of(URL, lambda _: page)[1] == ["2026-12-23 | USD | 1.0678", "2026-12-23 | NOK | 10.625", "2026-12-22 | NOK | 10.6"]


# --- each source keeps its own words (issue #1097) ----------------------------------------------------------------------------

NEW_ACT = {**TABLES, "section": [{**TABLES["section"][0], "document_id": "law:2025-06-20-81"}], "document": [{**TABLES["document"][0], "id": "law:2025-06-20-81"}],
           "ministry_consultation": [{**TABLES["ministry_consultation"][0], "url": URL + "/"}]}


def places_of(figures, *find: dict, given=(), **tables) -> dict:  # noqa: F811
    held_here = {**NEW_ACT, **tables}
    row, reasons = check(looking(*find), figures, words=Words(given, rows=lambda name: held_here.get(name, [])))
    assert reasons == []
    return bygg(row)


def test_a_law_and_a_consultation_are_two_proofs_with_two_sources(figures):  # noqa: F811
    fact = places_of(figures, LAW, {"consultation": "c1"})
    law, consultation = fact["places"]
    assert (law["from"], law["title"], law["url"]) == ("law", "Prøveloven, lov 20.6.2025 nr. 81 § 11", "https://lovdata.no/x/§11")
    assert law["words"] == ["Et organ kan bruke systemer."] and law["in_force"] == {"state": "not_in_force", "next": None, "raw": "Kongen bestemmer", "decree": None}
    assert consultation["from"] == "consultation" and consultation["words"] == ["Høring om bygg Frist: 2027-03-19"] and consultation["read_on"] == "2026-12-25"
    assert [consultation[k] for k in ("publisher", "title", "url")] == [fact[k] for k in ("publisher", "title", "url")], "the fact names the same page"
    assert fact["also"] == [{"title": law["title"], "url": law["url"]}], "never the short name alone: the act in force has the same"


def test_a_consultation_the_fact_does_not_name_has_its_own_name_and_address(figures):  # noqa: F811
    elsewhere = [{**TABLES["ministry_consultation"][0], "url": "https://www.regjeringen.no/no/id1/"}]
    page, consultation = places_of(figures, PLACE, {"consultation": "c1"}, given=[read([SAID])], ministry_consultation=elsewhere)["places"]
    assert (page["from"], page["words"], page["url"], page["read_on"]) == ("source", [SAID], URL, "2026-12-27")
    assert (consultation["publisher"], consultation["title"], consultation["url"]) == ("regjeringen.no", "Høring om bygg", "https://www.regjeringen.no/no/id1/")


def test_pages_beside_the_facts_own_page_stay_in_its_line_and_a_fact_without_words_has_no_place(figures):  # noqa: F811
    other = {"url": "https://example.no/tabell.csv", "title": "Tabellen", "rows": ["Bygg | 12"]}
    place, = places_of(figures, PLACE, other, given=[read([SAID]), read(["Bygg | 12"], other, day="2026-12-25")])["places"]
    assert place["words"] == [SAID, "Bygg | 12"] and place["read_on"] == "2026-12-25" and place["also"] == [{"title": "Tabellen", "url": other["url"]}]
    assert places_of(figures, PLACE)["places"] == []


def test_a_row_of_a_ministrys_issues_has_the_fields_of_the_contract_and_no_places():
    row = {"id": "x", "url": "https://lovdata.no/x/§11", "publisher": "Lovdata", "title": "Prøveloven § 11", "find": [LAW]}
    seen = Facts([row], Words(rows=lambda name: NEW_ACT.get(name, []))).seen("x")
    assert seen["passages"][0] == "Et organ kan bruke systemer." and seen["also"] == [] and "places" not in seen


def test_the_name_of_an_act_has_its_date_and_number():
    name = lambda i: factwords.act_name({"id": i, "title": "Lang tittel", "short_title": None})  # noqa: E731
    assert name("law:1967-02-10-0") == "Lang tittel, lov 10.2.1967" and name("forskrift:2006-12-15-1456") == "Lang tittel, forskrift 15.12.2006 nr. 1456" and name("law:x") == "Lang tittel"


def lines(fact: dict) -> list[str]:
    drawn = render("(f => kiProofs([[f, null]], true))", {"__args": [fact]})
    return [" ".join(text(li).split()) for li in drawn["children"]]


@needs_node
def test_the_page_draws_the_law_as_the_law_and_the_consultation_on_its_own_line(figures):  # noqa: F811
    fact = places_of(figures, LAW, {"consultation": "c1"})
    law, consultation = lines(fact)
    assert law == "Står i loven: «Et organ kan bruke systemer.» Prøveloven, lov 20.6.2025 nr. 81 § 11, ikke i kraft (Lovdata skriver «I kraft fra: Kongen bestemmer»)."
    assert consultation == f"Står i kilden: «Høring om bygg Frist: 2027-03-19» {fact['publisher']}, {fact['title']} (lest 25.12.2026)."


@needs_node
def test_the_page_says_nothing_of_a_law_in_force_and_never_that_a_law_a_decree_set_in_force_is_not(figures):  # noqa: F811
    any_state = {**LAW, "in_force_state": "any"}
    in_force = [{**NEW_ACT["document"][0], "in_force_state": "in_force", "date_in_force_raw": "2026-01-01"}]
    assert lines(places_of(figures, any_state, document=in_force)) == ["Står i loven: «Et organ kan bruke systemer.» Prøveloven, lov 20.6.2025 nr. 81 § 11."]
    decree = [{"document_id": "law:2025-06-20-81", "state": "set", "date": "2026-12-01", "in_part": False, "decrees": []}]
    said, = lines(places_of(figures, any_state, in_force_decree=decree))
    assert "§ 11, helt eller delvis satt i kraft ved forskrift fra 1.12.2026" in said and "ikke i kraft" not in said


@needs_node
def test_a_per_cent_sign_set_apart_belongs_to_its_figure():
    is_table = lambda words: render("(w => el('p', {}, String(fromTable(w))))", {"__args": [words]})["children"] == ["true"]  # noqa: E731
    assert is_table("3212 Nesodden 3 2,5 % 21,9 % -132,9 %") and is_table("3212 Nesodden 3 2,5\u00a0% 21,9\u00a0% −132,9\u00a0%")
    assert not is_table("Andelen øker fra 2,5 % i 2025 til 21,9 % i 2040.") and not is_table("Den er 12 %, 14 % og 17 % i de tre kommunene.")
