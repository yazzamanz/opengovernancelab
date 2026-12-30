"""What readers met first on the page on 29 December 2026: the opening play held the answers back (#1298), money lost its first digits (#1311), and nothing said what the page is (#1325)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
SRC = SITE / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _function(name: str, head: str) -> str:
    code = _file(name)
    return code[code.index(head): code.index("\n}\n", code.index(head)) + 3]


def _run(script: str):
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_one_who_begins_to_ask_ends_the_play_at_the_last_day():
    got = _run("""
let playing = true, held = false, marks = 0; const S = { t: 4, to: 9, tf: 3 }, mark = () => marks++; let A = {}; const out = [];
""" + _function("tabell.js", "function playOut() {") + """
playOut(); out.push([playing, held, S.t, S.tf, marks]);
S.t = 5; playOut(); out.push([S.t, marks]);
A = { clk: "work" }; playing = true; playOut(); out.push([playing, S.t]);
console.log(JSON.stringify(out));""")
    assert got[0] == [False, True, 9, None, 1]
    assert got[1] == [5, 1], "a day the reader has chosen stays"
    assert got[2] == [False, 5], "a surface whose clock is not a day is stopped where it is"


def test_the_search_the_period_and_a_suggestion_all_end_the_play_before_they_ask():
    code = _file("tabell.js")
    assert re.search(r"oninput: \(e\) => \{\s*playOut\(\);\s*S\.q = ", code)
    assert re.search(r"onclick: \(\) => \{\s*playOut\(\);\s*S\.only = ", code)
    follow = _function("forslag.js", "function follow(list) {")
    assert follow.index("playOut();") < follow.index("apply();")
    assert '$("foc").scrollIntoView' in follow[follow.index("apply();"):], "on a phone the table stands below the screen"


def test_only_the_numbers_over_the_pyramid_change_while_it_plays():
    """The line had a button in it that was made anew three times a second: neither a click nor the Tab key could reach it."""
    code = _function("pyramide.js", "function coneKey() {")
    early = code[: code.index('$("say").replaceChildren(')]
    assert "b.textContent = n[i]" in early and "return;" in early[early.index("b.textContent"):]
    assert '$("now").setAttribute("aria-live", playing ? "off" : "polite")' in _file("tidslinje.js")


def test_a_figure_that_has_no_room_is_left_out_and_never_cut():
    code = _file("pyramide.js")
    begins = code.index("fit = (z) => {")
    fit = code[begins: code.index("\n          },", begins) + 12]
    got = _run("""
const g = { font: "", measureText: (t) => ({ width: t.length * 7 }) }, W = 900, side = "in", b4 = 1, x = { a: [2] }, k = 0, pctW = () => " (+22,9 %)", now = "596", t2 = "485 → 596 mrd. (+22,9 %)";
const out = [200, 150, 70, 30, 9].map((X) => { let """ + fit.rstrip().rstrip(",") + """; return fit(14); });
console.log(JSON.stringify(out));""")
    assert got == ["485 → 596 mrd. (+22,9 %)", "596 mrd. (+22,9 %)", "596 mrd.", "596", ""]
    assert "t: t2, x: X" not in code, "no figure is drawn before it is measured"


def test_a_number_partly_under_the_last_column_is_not_shown():
    """25,9 read as 25 (#1311)."""
    got = _run("""
const box = (l, r, num) => ({ cls: new Set(num ? ["num"] : []), getBoundingClientRect: () => ({ left: l, right: r }), get classList() { return { contains: (c) => this.cls.has(c), add: (c) => this.cls.add(c), remove: (c) => this.cls.delete(c) } } });
let innerWidth = 1440;
const head = [box(0, 300), box(300, 400, 1), box(400, 500, 1), box(460, 552)], row = head.map(() => box(0, 0)), seen = new Set(),
  R = { scrollLeft: 0, clientWidth: 552, scrollWidth: 592, classList: { toggle: (c, on) => (on ? seen.add(c) : seen.delete(c)) },
    querySelectorAll: (q) => (q === ".cut" ? [...head, ...row].filter((c) => c.cls.has("cut")) : q === "tr" ? [{ children: head }, { children: row }] : head) },
  $ = () => R, look = () => [row.map((c) => c.cls.has("cut")), seen.has("more")], out = [];
""" + _function("tabell.js", "function half() {") + """
half(); out.push(look());
R.scrollLeft = 40; half(); out.push(look());
R.scrollLeft = 0; innerWidth = 390; half(); out.push(look());
console.log(JSON.stringify(out));""")
    none = [False] * 4
    assert got == [[[False, False, True, False], True], [none, False], [none, False]], "whole at the end of the table, and on a phone, where nothing stands still"
    code = _file("tabell.js")
    assert code.count("half();") >= 2 and 'new ResizeObserver(cols2).observe($("rows"))' in code


def test_every_surface_says_in_sight_what_the_page_is():
    page = _file("page.html")
    line = page[page.index('<p id="beta">'): page.index("</p>", page.index('<p id="beta">'))]
    assert "Betaversjon. Privat initiativ, ikke en offentlig tjeneste." in line
    before = page[: page.index('<p id="beta">')]
    assert before.count("<dialog") == before.count("</dialog>"), "in the page, not in a window that is closed"
    assert '$("betam").onclick = () => omOpen();' in _file("om.js")
    css = "".join(p.read_text("utf-8") for p in SRC.glob("*.css"))
    assert not re.search(r"#beta[^{}]*\{[^}]*display:\s*none", css)


def test_after_pause_everything_is_counted_to_the_same_day():
    """Issue #1299: the headline said 204 and the line at the date 290, and the table held the count of the whole period."""
    start = _file("pyramide.js")
    press = start[start.index('$("play").onclick = () => {') + len('$("play").onclick = '): start.index("\n};\n", start.index('$("play").onclick = () => {')) + 2]
    got = _run("""
let playing = true, held = false, last = 0, sel = null, osel = null, seen = []; const S = { from: 0, to: 9, t: 4, tf: 4.6 }, wake = () => {};
const narrow = () => seen.push("all to " + S.t), detail = () => seen.push("details");
""" + _function("tilstand.js", "function settle() {") + "const press = " + press + """;
const out = []; press(); out.push([playing, held, seen]); seen = []; sel = {}; playing = true; press(); out.push(seen); seen = []; osel = {}; playing = true; press(); out.push(seen);
seen = []; press(); out.push([playing, held, seen]);
console.log(JSON.stringify(out));""")
    assert got == [[False, True, ["all to 4"]], ["all to 4", "details"], ["all to 4"], [True, False, ["all to 4"]]]
    assert "playing ? tick(now) : settle();" in _file("folk.js"), "and when the play ends by itself"


def test_a_file_taken_while_it_plays_holds_what_the_table_shows():
    code = _function("nedlasting.js", "async function pack() {")
    first = code[code.index("  if (playing) {"): code.index("  const L = picked()")]
    got = _run("""
let playing, held, seen, A; const S = {}, mark = () => {}, settle = () => seen.push(S.t);
""" + _function("tabell.js", "function playOut() {") + """
const at = (a, on) => { A = a; playing = on; held = false; seen = []; Object.assign(S, { t: 4, to: 9, tf: 4.6 });
""" + first + """
return [playing, held, S.t, S.tf, seen]; };
console.log(JSON.stringify([at({}, true), at({ yearly: ["2026"] }, true), at({}, false)]));""")
    assert got[0] == [False, True, 9, None, [9]], "the last day, as the table had it"
    assert got[1] == [False, True, 4, None, [4]], "a year on the map stays"
    assert got[2] == [False, False, 4, 4.6, []], "a day the reader stopped at stays"


def test_the_details_say_which_days_they_count():
    """Issue #1299: «Ingen i perioden du har valgt» stood of a law changed last week, when the reader had only pressed Pause."""
    code = _file("detaljer.js")
    part = code[code.index("  const P1 = ownP(),"): code.index("  if (r.places && !r.sol) {")]
    got = _run("""
const el = (t, a, ...k) => k.flat(3).filter((x) => x != null).join(" | "), say = (d) => "dag " + d, nf = String, whole = false, A = {};
const at = (hits, t) => { const r = { hits }, H = [], ownP = () => ({ from: 1, to: 9, t });
""" + part + """
return H.filter(Boolean); };
console.log(JSON.stringify([at([0, 3, 7, 8], 5), at([7], 5), at([3, 7], 9)]));""")
    assert got[0] == ["Endringer fra dag 1 til dag 5 (1)", "dag 3", "I hele perioden, fram til dag 9: 3."]
    assert got[1] == ["Endringer fra dag 1 til dag 5 (0)", "Ingen mellom disse datoene.", "I hele perioden, fram til dag 9: 1."]
    assert got[2] == ["Endringer fra dag 1 til dag 9 (2)", "dag 7 | dag 3"], "with the whole period counted there is no second line"
