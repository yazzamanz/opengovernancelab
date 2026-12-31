"""Small faults from the AI testers' test of the new interface on 29 December 2026 (issue #1328)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site"


def _file(name: str) -> str:
    return (SITE / name).read_text("utf-8")


def _cut(code: str, begins: str, ends: str) -> str:
    start = code.index(begins)
    return code[start: code.index(ends, start) + len(ends)]


def _run(script: str):
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_year_the_reader_has_set_stays_when_another_picture_has_it():
    kept = "const keptT = " + _cut(_file("tvilling/src/start.js"), "(was) => (A.clk", "nowT()),")[:-1] + ";"
    got = _run("""
const A = { clk: null }, S = { from: 2026, to: 2046 }, nowT = () => 2026;
""" + kept + """
const out = [keptT(2040)];
S.to = 2030; out.push(keptT(2040));
S.to = 2046; A.clk = "life"; out.push(keptT(2040));
console.log(JSON.stringify(out));""")
    assert got == [2040, 2026, 2026]
    pick = _file("tvilling/src/tidslinje.js")
    assert pick.index("const was = S.t;") < pick.index("setClock(clockOf());", pick.index("const was = S.t;")) < pick.index("S.t = keptT(was);")


def test_compare_says_which_figure_and_which_year_over_the_picture():
    words = _cut(_file("tvilling/src/folk.js"), "  const count = vis.length", "words);\n  else") + _cut(_file("tvilling/src/folk.js"), ' $("say").replaceChildren(el("b", {}, count)', ";\n")
    got = _run("""
let said; const $ = () => ({ replaceChildren: (...n) => (said = n.join("")) }), el = (tag, at, text) => text, nf = String;
const say = (mode, id) => {
  const vis = [1, 2], A = { id, rows: [1, 2, 3], measure: () => ({ name: "Andel over 80 år" }), yr: () => "2040" }, S = { t: 0 }, words = "Hver prikk er en kommune.";
""" + words + """
  return said;
};
console.log(JSON.stringify([say("swarm", "kommune"), say("swarm", "min"), say("bars", "kommune")]));""")
    assert got == ["Andel over 80 år, 20402 i utvalget. Hver prikk er en kommune.", "2 i utvalgetHver prikk er en kommune.", "2 i utvalgetHver prikk er en kommune."]


def test_the_message_of_a_file_that_did_not_come_stays_and_is_said_again():
    pyramid = _file("tvilling/src/pyramide.js")
    toast = _cut(pyramid, "function toast(...n) {", "\n}\n") + _cut(pyramid, "function sayLost() {", "\n}\n")
    again = _cut(_file("tvilling/src/tilstand.js"), "  if (sayLost.was && A.id", "sayLost();\n")
    got = _run("""
let box, timer; const document = { body: { append() {} } }, $ = () => box, setTimeout = (f) => (timer = f), clearTimeout = () => {};
const el = (tag, at, text) => ({ tag, at, text, replaceChildren(...n) { this.kids = n; } });
box = el("div");
""" + toast + """
const words = () => (box.className ? box.kids.map((k) => k.text || k).join(" ") : "");
const NAV = [["Lovverk", ["lover"]]], U = [{ id: "tvillingen" }], open = (id) => { const A = U.find((u) => u.id === id) || U[0];
""" + again + """};
const out = [];
open("lover"); out.push(box.className || "");            // nothing was lost: nothing is said
sayLost(); timer(); out.push(words());
toast("Lenken er kopiert."); out.push(words()); timer(); out.push(words());
box.kids[1].at.onclick(); out.push(words());
open("tvillingen"); out.push(words()); open("lover"); out.push(words());
console.log(JSON.stringify(out));""")
    lost = "Noe av innholdet kom ikke fram. Last siden på nytt. Lukk"
    assert got == ["", lost, "Lenken er kopiert.", lost, "", "", lost]
    assert "  if (lost) sayLost();\n" in _file("tvilling/src/om.js")


def test_a_day_still_to_come_is_not_the_last_event_in_the_list_of_law_decisions():
    """Runs the list itself, so that the old line with last_event cannot come back unseen."""
    storting = _file("portal/src/storting.js")
    code = storting[storting.index("function caseDays("): storting.index("async function lawDecisionView(")]
    got = _run("""
let shown; const rows = [{ law_decision_id: "v", case_title: "Sak", votes: 2, last_event: "2027-04-01", events: [
  { step: "Lov", code: "LOVIKRAFT", date: "2027-04-01" }, { step: "Stortinget", code: "LOVVEDT", date: "2026-12-14" }] }];
const el = (tag, at, ...kids) => ({ tag, kids, append(...k) { kids.push(...k); } });
const words = (n) => (n == null ? "" : Array.isArray(n) ? n.map(words).join("") : n.kids ? words(n.kids) : String(n));
let today = "2026-12-30";
const osloDay = () => today, day = (d) => d, number = String, enc = String, link = (to, t) => t, decisionWords = String, actWords = String;
const api = async () => ({ data: rows, page: { law_decisions: 1, sessions_read: [] } });
const pageWatch = () => () => false, more = () => null, visit = () => {}, show = (...n) => (shown = words(n)), trailBar = () => null;
const sessionsRead = () => "", stortingRead = () => null, caveats = () => null, foot = () => {}, hearingsNow = async () => {};
""" + code + """
(async () => {
  const out = [];
  for (const d of ["2026-12-30", "2027-04-01"]) { today = d; await lawDecisionsView(); out.push(shown.slice(shown.indexOf(" · "), shown.indexOf(" · 2 voteringer"))); }
  console.log(JSON.stringify(out));
})();""")
    assert got == [" · siste hendelse i saken 2026-12-14 · neste dato i saken 2027-04-01 (Lov)", " · siste hendelse i saken 2027-04-01"]


def test_the_picture_of_a_thousand_begins_below_the_words_above_it():
    """The words take two lines more in a narrow window, and the heading «Tusen mennesker» lay under them."""
    fit = _cut(_file("tvilling/src/folk.js"), "function fitRooms(P, said = 0) {", "\n}\n")
    script = """const add = (l, f = x => x) => l.reduce((n, x) => n + f(x), 0), clamp = (n, a, b) => Math.max(a, Math.min(b, n)), LAGS = [0, 1, 2, 3, 4], ROOM = LAGS.map(k => [k, "Rom"]), g = { measureText: () => ({ width: 30 }) };
      let W = 966, H = 536; const five = [1, 1, 1, 1, 1], P = [{ tax: five, cost: five, pen: five, fig: [50, 119, 610, 162, 59] }];
      """ + fit + """
      const tops = [0, 60, 81, 115].map(said => { const f = fitRooms(P, said); return [said, f.top0, f.band[4].y]; }); W = 380; process.stdout.write(JSON.stringify([tops, fitRooms(P, 0).top0, fitRooms(P, 90).top0]));"""
    tops, small, small_words = _run(script)
    assert tops == [[0, 98, 98], [60, 98, 98], [81, 113, 113], [115, 147, 147]] and (small, small_words) == (92, 122)
    folk = _file("tvilling/src/folk.js")
    assert "top = Math.max(sm ? 96 : 84, saidTo() + 26)," in _cut(folk, "function drawLand(f) {", "\n}\n"), "the picture of what each age costs begins below them too"
    assert '$("say").offsetTop + $("say").offsetHeight' in folk and "FK.said !== said" in folk, "the picture is laid out anew when the words take another height"
