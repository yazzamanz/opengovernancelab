"""What a section said before it changed, and what has changed since the reader was here (issue #466). The history is made up for
the test; a small build is exported with it and used in Chrome (``portal_history_run.html``). No network."""

from __future__ import annotations

import functools
import html
import json
import random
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
from test_rundskriv_comments_portal import NODE, needs_node, render, text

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


TEXTS = ["(1) Første ledd.\n(2) Andre ledd.", "Kommunen skal sørge for nødvendige tjenester, jf. § 3-2.\nKongen kan gi forskrift om innholdet.\n\na) æøå\nb) to  mellomrom", "a b c d e", "", "En."]


def altered(text_: str, draw: random.Random) -> str:
    """The text with words taken out, put in, moved or repeated, and with spaces and line breaks changed."""
    parts = re.findall(r"\s+|\S+", text_)
    for _ in range(draw.randint(1, 4)):
        at = draw.randrange(len(parts) + 1)
        what = draw.choice(["out", "in", "break", "space", "move", "again"])
        if what == "in" or not parts:
            parts[at:at] = [draw.choice(["nytt", "§ 3-2", "\n", " ", "(3)"])]
            continue
        at = min(at, len(parts) - 1)
        if what == "out":
            del parts[at]
        elif what == "move":
            parts.insert(draw.randrange(len(parts)), parts.pop(at))
        elif what == "again":
            parts.insert(at, parts[at])
        else:
            parts[at] = "\n" if what == "break" else " "
    return "".join(parts)


@needs_node
def test_both_wordings_can_be_read_out_of_the_difference_to_the_letter():
    """QA found line breaks lost (PR 507): a break that goes can change which part of a section is "andre ledd"."""
    draw = random.Random(466)
    pairs = [(TEXTS[0], "(1) Første ledd. (2) Andre ledd.\n(3) Nytt."), ("a b c d e", "a\nb c X e"), *((t, u) for t in TEXTS for u in TEXTS)]
    pairs += [(t, altered(t, draw)) for t in TEXTS for _ in range(120)]
    found = json.loads(text(render('(pairs => el("p", {}, JSON.stringify(pairs.map(([a, b]) => wordDiff(a, b)))))', {"__args": [pairs]})))
    for (before, after), parts in zip(pairs, found, strict=True):
        assert "".join(w for k, w in parts if k != "in") == before and "".join(w for k, w in parts if k != "out") == after, (before, after, parts)
        assert all(a[0] != b[0] for a, b in zip(parts, parts[1:]))


@needs_node
def test_a_line_break_that_goes_is_shown():
    shown = render('((a, b) => el("div", {}, diffText(a, b)))', {"__args": [TEXTS[0], "(1) Første ledd. (2) Andre ledd."]})
    assert "¶ er et linjeskift." in text(shown) and "tatt ut: ¶" in text(shown)


@needs_node
def test_only_a_laws_section_points_to_the_history_of_its_acts():
    block = lambda kind: text(render("earlierWordings", {"__args": [{"since": "2026-12-23", "versions": [version()]}, {"title": "Formål", "text": "Kommunen skal gi hjelp.", "kind": kind}]}))
    assert "«Paragrafens historikk»" in block("law") and "«Paragrafens historikk»" not in block("forskrift")


@needs_node
def test_two_very_long_wordings_are_both_shown_whole():
    long = lambda word: " ".join(f"{word}{i}" for i in range(2500))
    assert diff(long("a"), long("b")) is None
    shown = text(render("diffText", {"__args": [long("a"), long("b")]}))
    assert shown.startswith("Før") and "Etter" in shown and "a2499" in shown and "b2499" in shown


@needs_node
def test_the_block_says_what_the_day_is_and_when_the_keeping_began():
    block = lambda versions: render("earlierWordings", {"__args": [{"since": "2026-12-23", "versions": versions}, {"title": "Formål", "text": "Kommunen skal gi hjelp."}]})
    said = text(block([version()]))
    assert "Endret hos oss 3.1.2027" in said and "ikke nødvendigvis dagen endringen ble vedtatt" in said and "siden 23.12.2026" in said and "lese lovteksten på en ny måte" not in said
    assert "kan komme fra oss og ikke fra loven" in text(block([version(our_reader_changed=True)]))
    assert block([]) is None and block([version(section_gone=True)]) is None


@needs_node
def test_each_wording_is_held_against_the_next_one():
    versions = [version(text="Kommunen bør gi hjelp.", seen_replaced_on="2027-02-01"), version()]
    said = text(render("earlierWordings", {"__args": [{"since": "2026-12-23", "versions": versions}, {"title": "Formål", "text": "Kommunen skal gi hjelp."}]}))
    assert "Kommunen tatt ut: børsatt inn: skal gi hjelp." in said and "Kommunen tatt ut: kansatt inn: bør gi hjelp." in said and "(2)" in said


# `now` says which document each looked-at section stands in today, as the section's own answer does; null for nowhere.
LOOKED = "const looked = lookedAt(pages, types); for (const [id, s] of looked.sections) s.doc = id in now ? now[id] : null;"
SINCE = '((days, base, pages, types, now) => {' + LOOKED + ' return el("p", {}, JSON.stringify(changedSince(days, base, looked))); })'
BLOCK = '((days, pages, now) => { const types = []; ' + LOOKED + ' return sinceBlock({ since: "2026-12-01", days }, "2026-12-30", looked); })'
PAGE = {"section": {"hash": "#section/" + S1, "label": "§ 1 Prøveloven"}, "law": {"hash": "#document/" + LAW.replace(":", "%3A"), "label": "Prøveloven"}}


def day(d: str, **c) -> dict:
    return {"day": d, "changed": {}, "new": {}, "gone": {}, "new_documents": [], "gone_documents": [], **c}


@needs_node
def test_since_last_time_counts_what_the_reader_has_looked_at_and_nothing_older():
    days = [day("2027-01-05", changed={LAW: [S1, "s2"]}), day("2027-01-03", changed={LAW: [S1, "s3"]}), day("2026-12-24", changed={"law:x": ["gammel"]})]
    pages = [PAGE["law"], {"hash": "#service-type/t1", "label": "Hjelp"}, {"hash": "#section/gammel", "label": "Gammel"}]
    types = [{"id": "t1", "label": "Hjelp", "legal_basis": [{"section_id": S1, "section_number": "1", "document_title": "Prøveloven", "document_short_title": "Prøveloven"}]}]
    found = json.loads(text(render(SINCE, {"__args": [days, "2026-12-30", pages, types, {S1: LAW}]})))
    by = {r.get("section") or r["document"]: r for r in found["rows"]}
    assert found["count"] == 3 and set(by) == {S1, LAW} and by[S1]["day"] == "2027-01-05" and by[S1]["why"] == "Hjelp" and by[LAW]["changed"] == 2


@needs_node
def test_one_section_is_one_change_also_when_its_law_was_looked_at():
    said = text(render(BLOCK, {"__args": [[day("2027-01-05", changed={LAW: [S1]})], [PAGE["section"], PAGE["law"]], {S1: LAW}]}))
    assert "Én endring i det du sist har sett på:" in said and "paragraf er endret" not in said


@needs_node
@pytest.mark.parametrize("what, page, words", [
    ({"new": {LAW: ["s9"]}}, "law", "Én paragraf er ny."),
    ({"gone": {LAW: ["s2", "s3"]}}, "law", "2 paragrafnumre er borte, og paragrafene kan ha fått nye."),
    ({"gone": {LAW: [S1]}}, "section", "Står ikke lenger under dette nummeret. Den kan ha fått et nytt."),
    ({"gone_documents": [LAW]}, "law", "ikke lenger i Lovdatas samling hos oss. Vi vet ikke hvorfor."),
    ({"gone_documents": [LAW]}, "section", "ikke lenger i Lovdatas samling hos oss. Vi vet ikke hvorfor."),
])
def test_what_is_new_or_gone_is_never_called_no_change_and_never_repealed(what, page, words):
    said = text(render(BLOCK, {"__args": [[day("2027-01-05", **what)], [PAGE[page]], {}]}))
    assert words in said and "Vi har ikke sett noen endring" not in said and "opphevet" not in said


@needs_node
def test_the_last_thing_that_happened_is_what_is_told():
    days = [day("2027-01-05", gone={LAW: [S1]}), day("2027-01-04", changed={LAW: [S1]})]
    found = json.loads(text(render(SINCE, {"__args": [days, "2026-12-30", [PAGE["section"]], [], {}]})))
    assert found["count"] == 1 and found["rows"][0]["kind"] == "gone"


@needs_node
@pytest.mark.parametrize("page", ["law", "section"])
def test_a_law_that_left_and_came_back_is_told_as_that(page):
    days = [day("2027-01-07", new_documents=[LAW]), day("2027-01-06", gone_documents=[LAW])]
    said = text(render(BLOCK, {"__args": [days, [PAGE[page]], {S1: LAW}]}))
    assert "Var borte fra samlingen hos oss en tid og er tilbake. Vi vet ikke om teksten er endret." in said and "ikke lenger" not in said and "Vi har ikke sett" not in said


@needs_node
def test_a_law_and_a_regulation_of_one_date_and_number_are_not_taken_for_each_other():
    """LOV-1947-04-26-1 and FOR-1947-04-26-1 are both in the build, and their sections can have the same id (QA on PR 507)."""
    law, regulation, section = "law:1947-04-26-1", "forskrift:1947-04-26-1", "section:1947-04-26-1:paragraf-1"
    pages = [{"hash": "#section/" + section, "label": "§ 1 Lov om 1 og 17 mai"}]
    for what in ({"gone_documents": [regulation]}, {"changed": {regulation: [section]}}, {"gone": {regulation: [section]}}, {"new": {regulation: [section]}}):
        assert "Vi har ikke sett noen endring" in text(render(BLOCK, {"__args": [[day("2027-01-05", **what)], pages, {section: law}]})), what
    assert "Teksten er endret." in text(render(BLOCK, {"__args": [[day("2027-01-05", changed={law: [section]})], pages, {section: law}]}))
    both = [{"hash": "#document/" + regulation, "label": "Forskriften"}, *pages]
    found = json.loads(text(render(SINCE, {"__args": [[day("2027-01-05", changed={law: [section], regulation: [section]})], "2026-12-30", both, [], {section: law}]})))
    assert found["count"] == 2 and {r.get("doc") or r["document"] for r in found["rows"]} == {law, regulation}


@needs_node
@pytest.mark.parametrize("lost_it, left", [("law:1947-04-26-1", "forskrift:1947-04-26-1"), ("forskrift:1947-04-26-1", "law:1947-04-26-1")])
@pytest.mark.parametrize("apart", [False, True])
def test_a_section_one_document_lost_while_the_other_of_that_number_left_is_told_once_and_blames_neither(lost_it, left, apart):
    """The section stands nowhere now, and its id fits both documents (QA on PR 507, round 3)."""
    section = "section:1947-04-26-1:paragraf-1"
    pages = [{"hash": "#section/" + section, "label": "§ 1 Lov om 1 og 17 mai"}]
    days = [day("2027-01-06", gone_documents=[left]), day("2027-01-05", gone={lost_it: [section]})] if apart else [day("2027-01-05", gone={lost_it: [section]}, gone_documents=[left])]
    said = text(render(BLOCK, {"__args": [days, pages, {}]}))
    assert "Én endring i det du sist har sett på:" in said and said.count("§ 1 Lov om 1 og 17 mai") == 1
    assert "Vi vet ikke om det er paragrafen som er borte, eller hele loven eller forskriften." in said
    assert "ikke lenger i Lovdatas samling" not in said and "Se i loven" not in said
    looked_at_both = [{"hash": "#document/" + left, "label": "Den som gikk ut"}, *pages]
    found = json.loads(text(render(SINCE, {"__args": [days, "2026-12-30", looked_at_both, [], {}]})))
    assert found["count"] == 2 and [r["label"] for r in found["rows"] if r.get("left")] == ["Den som gikk ut"]


@needs_node
def test_a_section_is_told_once_when_both_documents_of_its_number_left():
    section = "section:1947-04-26-1:paragraf-1"
    days = [day("2027-01-05", gone_documents=["law:1947-04-26-1", "forskrift:1947-04-26-1"])]
    said = text(render(BLOCK, {"__args": [days, [{"hash": "#section/" + section, "label": "§ 1 Lov om 1 og 17 mai"}], {}]}))
    assert "Én endring i det du sist har sett på:" in said and said.count("§ 1 Lov om 1 og 17 mai") == 1


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("history")
    database = load(make_build(tmp).write(tmp / "builds"), tmp / "served")
    import sqlite3
    now = sqlite3.connect(database).execute("SELECT title, text FROM section WHERE id = ?", (S1,)).fetchone()
    old = version(title=now[0], text="Gammelt ord først.\n" + now[1], seen_first="2020-01-01", seen_last="2020-01-02", seen_replaced_on="2020-01-03")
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
    assert section["summary"] == "Hva som er endret i teksten (1)" and section["del"] == ["tatt ut: Gammelt ord først.¶"] and section["ins"] == []
    assert "[tatt ut: Gammelt ord først.]" in section["note"]


@needs_chrome
def test_a_reader_who_comes_back_is_told_what_changed_and_from_which_day(used):
    assert used["back"].startswith("Siden 1.1.2020") and "Én endring i det du sist har sett på:" in used["back"]   # not before the keeping began
    assert any(h.startswith("#section/") for h in used["links"]) and used["sameVisit"] == used["back"]
    assert "Vi har ikke sett noen endring i lovteksten i det du sist har sett på." in used["nothing"]


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")
def test_a_line_break_is_said_in_words_in_a_note():
    share = (ROOT / "site" / "portal" / "src" / "share.js").read_text("utf-8")
    line = next(row for row in share.splitlines() if 'node.matches("del, ins")' in row)
    script = "const say = inner => { const node = { matches: () => true, closest: () => null };" + line + "\n }; console.log(JSON.stringify([say('satt inn:  ¶\\n'), say('tatt ut:  Første ledd.¶\\n')]));"
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [" [satt inn: linjeskift] ", " [tatt ut: Første ledd.] "]
