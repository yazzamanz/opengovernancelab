"""What a section said before it changed, and what has changed since the reader was here (issue #466). The history is made up for
the test; a small build is exported with it and used in Chrome (``portal_history_run.html``). No network."""

from __future__ import annotations

import functools
import html
import json
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_guidance_documents import S1
from test_portal_kommune import needs_chrome
from test_portal_layout import CHROME, Quiet
from test_publish import make_build
from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
LAW = "law:2001-01-01-1"
DIFF = '((a, b) => el("p", {}, JSON.stringify(wordDiff(a, b))))'


def diff(before: str, after: str) -> list[list[str]]:
    return json.loads(text(render(DIFF, {"__args": [before, after]})))


def version(**changes) -> dict:
    return {"title": "Formål", "text": "Kommunen kan gi hjelp.", "seen_first": "2026-12-23", "seen_last": "2027-01-02", "seen_replaced_on": "2027-01-03", "section_gone": False, "our_reader_changed": False, **changes}


@needs_node
@pytest.mark.parametrize("before, after, parts", [
    ("Kommunen kan gi hjelp.", "Kommunen skal gi hjelp.", [["same", "Kommunen "], ["out", "kan"], ["in", "skal"], ["same", " gi hjelp."]]),
    ("Likt.", "Likt.", [["same", "Likt."]]),
    ("En to.", "En to. Tre fire.", [["same", "En to."], ["in", " Tre fire."]]),
    ("En to tre.", "En tre.", [["same", "En "], ["out", "to "], ["same", "tre."]]),
])
def test_the_difference_is_told_word_by_word(before, after, parts):
    assert diff(before, after) == parts


@needs_node
def test_both_wordings_can_be_read_out_of_the_difference():
    before = "Kommunen skal sørge for nødvendige tjenester.\nKongen kan gi forskrift om innholdet."
    after = "Kommunen skal sørge for forsvarlige og nødvendige tjenester.\nDepartementet gir forskrift om omfang og innhold."
    parts, squeeze = diff(before, after), lambda t: re.sub(r"\s+", " ", t).strip()
    assert squeeze("".join(w for k, w in parts if k != "in")) == squeeze(before) and squeeze("".join(w for k, w in parts if k != "out")) == squeeze(after)


@needs_node
def test_two_very_long_wordings_are_both_shown_whole():
    long = lambda word: " ".join(f"{word}{i}" for i in range(1500))
    assert diff(long("a"), long("b")) is None
    shown = text(render("diffText", {"__args": [long("a"), long("b")]}))
    assert shown.startswith("Før") and "Etter" in shown and "a1499" in shown and "b1499" in shown


@needs_node
def test_the_block_says_what_the_day_is_and_when_the_keeping_began():
    block = lambda versions: render("earlierWordings", {"__args": [{"since": "2026-12-23", "versions": versions}, {"title": "Formål", "text": "Kommunen skal gi hjelp."}]})
    said = text(block([version()]))
    assert "Endret 3.1.2027" in said and "ikke nødvendigvis dagen endringen ble vedtatt" in said and "siden 23.12.2026" in said and "lese lovteksten på en ny måte" not in said
    assert "kan komme fra oss og ikke fra loven" in text(block([version(our_reader_changed=True)]))
    assert block([]) is None and block([version(section_gone=True)]) is None


@needs_node
def test_each_wording_is_held_against_the_next_one():
    versions = [version(text="Kommunen bør gi hjelp.", seen_replaced_on="2027-02-01"), version()]
    said = text(render("earlierWordings", {"__args": [{"since": "2026-12-23", "versions": versions}, {"title": "Formål", "text": "Kommunen skal gi hjelp."}]}))
    assert "Kommunen børskal gi hjelp." in said and "Kommunen kanbør gi hjelp." in said and "(2)" in said


SINCE = '((days, base, pages, types) => el("p", {}, JSON.stringify(changedSince(days, base, lookedAt(pages, types)).map(r => ({ ...r, ids: r.ids ? [...r.ids] : undefined })))))'


@needs_node
def test_since_last_time_counts_what_the_reader_has_looked_at_and_nothing_older():
    day = lambda d, **c: {"day": d, "changed": {}, "new": {}, "gone": {}, "new_documents": [], "gone_documents": [], **c}
    days = [day("2027-01-05", changed={LAW: [S1, "s2"]}), day("2027-01-03", changed={LAW: [S1, "s3"]}), day("2026-12-24", changed={"law:x": ["gammel"]})]
    pages = [{"hash": "#document/" + LAW.replace(":", "%3A"), "label": "Prøveloven"}, {"hash": "#service-type/t1", "label": "Hjelp"}, {"hash": "#section/gammel", "label": "Gammel"}]
    types = [{"id": "t1", "label": "Hjelp", "legal_basis": [{"section_id": S1, "section_number": "1", "document_title": "Prøveloven", "document_short_title": "Prøveloven"}]}]
    rows = json.loads(text(render(SINCE, {"__args": [days, "2026-12-30", pages, types]})))
    by = {r.get("section") or r["document"]: r for r in rows}
    assert set(by) == {S1, LAW} and by[S1]["day"] == "2027-01-05" and by[S1]["why"] == "Hjelp" and sorted(by[LAW]["ids"]) == sorted([S1, "s2", "s3"])


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("history")
    database = load(make_build(tmp).write(tmp / "builds"), tmp / "served")
    import sqlite3
    now = sqlite3.connect(database).execute("SELECT title, text FROM section WHERE id = ?", (S1,)).fetchone()
    old = version(title=now[0], text="Gammelt ord først. " + now[1], seen_first="2020-01-01", seen_last="2020-01-02", seen_replaced_on="2020-01-03")
    history = {"format": 1, "since": "2020-01-01", "reader": "x", "documents": {}, "versions": {LAW: {S1: [old]}},
               "days": [{"day": "2020-01-03", "changed": {LAW: [S1]}, "new": {}, "gone": {}, "new_documents": [], "gone_documents": []}]}
    (tmp / "h.json").write_text(json.dumps(history), "utf-8")
    export(database, tmp / "dist", ROOT / "site" / "portal", section_history=tmp / "h.json")
    (tmp / "dist" / "run.html").write_text((ROOT / "tests" / "portal_history_run.html").read_text("utf-8").replace("SECTION", S1), "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    out = json.loads(html.unescape(re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S).group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
def test_a_first_visit_is_told_nothing_and_the_day_is_remembered(used):
    assert used["first"]["since"] is None and re.fullmatch(r"\d{4}-\d\d-\d\d", used["first"]["remembered"])


@needs_chrome
def test_the_sections_page_shows_what_was_taken_out_and_a_note_says_it_in_words(used):
    section = used["section"]
    assert section["summary"] == "Hva som er endret i teksten (1)" and section["del"] == ["Gammelt ord først."] and section["ins"] == []
    assert "[tatt ut: Gammelt ord først.]" in section["note"]


@needs_chrome
def test_a_reader_who_comes_back_is_told_what_changed_and_from_which_day(used):
    assert used["back"].startswith("Siden 1.1.2020") and "Én endring i lovteksten i det du sist har sett på:" in used["back"]   # not before the keeping began
    assert any(h.startswith("#section/") for h in used["links"]) and used["sameVisit"] == used["back"]
    assert "Vi har ikke sett noen endring i lovteksten i det du sist har sett på." in used["nothing"]
