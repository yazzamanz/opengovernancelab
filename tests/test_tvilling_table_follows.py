"""The owner on 29 December 2026: details open in the standard panel at the right, with more in a window, and the table under the picture follows what is pressed in it."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"

# The page round the file, as small as it can be: 200 rows, of which every fourth belongs to one ministry
FRAME = """
let sel = null, shown = 60, tables = 0, drawn = 0, pilled = 0, playing = false;
const rows = { scrollTop: 0, clientHeight: 200,
  querySelector: () => ({ offsetHeight: 46 }),
  querySelectorAll: () => tabRows().slice(0, shown).map((r, i) => ({ offsetTop: 46 + i * 46, offsetHeight: 46, dataset: { id: r.id }, classList: { toggle: (c, on) => (r.on = on) } })) };
const $ = () => rows, S = { view: 0 }, FOLK = { s: [{ id: "school", n: "Grunnskole" }] }, HOLDS = { school: ["7", "9"] },
  RV = { direct: [] }, LIV = [], USESVC = {}, RG = { slug: new Map() }, graph = () => ({ then: (f) => f() }), docOf = (k) => k.slice(1), nodeId = (r) => r.id, nodeN = (id) => "Navn " + id,
  A = { id: "lover", rows: Array.from({ length: 200 }, (_, i) => ({ id: "d" + i, name: "Lov " + i, dep: i %% 4 })) },
  DEP = Array.from({ length: 10 }, (_, i) => "Dep" + i), depName = (d) => "Departement " + d, specOf = (r) => (r.t ? r : { t: "law", k: "l" + r.id.slice(1) });
let vis = [...A.rows];
const table = () => {
  if (playing && table.id === A.id) return; // the pointer is over the table
  table.id = A.id;
  tables++;
  drawn = tabRows().length;
  A.rows.forEach((r) => (r.on = false));
}, pills = () => pilled++;
%s
const say = [], look = (w) => say.push([w, tabRows().length, pkNow()?.w || null, A.rows.filter((r) => r.on).map((r) => r.id).join(), shown > 60, rows.scrollTop > 0]);
%s
console.log(JSON.stringify(say));
"""


def _follow(steps: str) -> list:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(FRAME % ((SRC / "bilde-tabell.js").read_text("utf-8"), steps))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_ministry_in_the_picture_leaves_its_own_rows_and_the_other_rows_come_back():
    got = _follow("""
pkFrom({ id: "st2", ghost: 1, dep: 2 }); look("one");
vis = vis.filter((r) => +r.id.slice(1) < 100); look("filtered");
pkOff(); look("off");
pkFrom({ id: "st2", ghost: 1, dep: 2 }); S.view = 1; look("another picture");
pkFrom({ id: "st9", ghost: 1, dep: 9 }); look("a ministry with no row here");
""")
    assert [x[:3] for x in got] == [["one", 50, "Departement 2"], ["filtered", 25, "Departement 2"], ["off", 100, None], ["another picture", 100, None], ["a ministry with no row here", 100, None]]


def test_a_row_far_down_is_drawn_marked_and_brought_into_view():
    got = _follow("""
sel = A.rows[150]; seeRow(sel); look("chosen");
rows.scrollTop = 0; shown = 60; sel = null;
pkFrom({ id: "w", ghost: 1, win: { t: "law", k: "l120" } }); look("a law that opens a window");
""")
    assert got == [["chosen", 200, None, "d150", True, True], ["a law that opens a window", 200, None, "d120", True, True]]


def test_a_row_that_is_already_seen_does_not_move_the_table():
    assert _follow("sel = A.rows[1]; seeRow(sel); look('near');") == [["near", 200, None, "d1", False, False]]


def test_what_people_use_leaves_the_laws_that_hold_it_up():
    got = _follow("""
pkFrom({ id: "fschool", ghost: 1, lag: { k: "folk", name: "Grunnskole" } }); look("school");
pkFrom({ id: "g0", ghost: 1, lag: { k: "folk", name: "De minste" } }); look("an age has no row of its own");
""")
    assert [x[:3] for x in got] == [["school", 2, "Grunnskole"], ["an age has no row of its own", 200, None]]


def _between(code: str, begins: str, ends: str) -> str:
    return code[code.index(begins): code.index(ends, code.index(begins))]


def test_the_cross_and_nullstill_bring_the_rows_back_also_while_the_timeline_plays():
    """The page opens playing, and the pointer is over the table when the cross is pressed. The words and the button are those of the page."""
    code = (SRC / "tabell.js").read_text("utf-8")
    pill = _between(code, "...(pkNow()?.ids\n      ? [", "...P2.map(")
    clear = _between(code, "function clearAll() {", "\n}\n") + "\n}"
    got = _follow("""
const el = (tag, o, ...kids) => ({ tag, ...o, kids }), ico = () => "x", shownPill = () => [%s][0],
  button = (p) => p.kids.find((k) => k.tag === "button"), press = () => pkFrom({ id: "st2", ghost: 1, dep: 2 });
let checked = new Set(), CTX, ctx0 = () => 0, carry = () => {}, store = {}, navN = () => "", navMark = () => {}, bar = () => {}, apply = () => table(), syncMany = () => {};
A.kinds = [];
table(); playing = true;
press(); say.push([drawn, shownPill().class]);
button(shownPill()).onclick(); say.push([drawn, pkNow()]);
press(); playing = false; clearAll(); say.push([drawn, pkNow()]);
%s
""" % (pill, clear))
    assert got == [[50, "fp pk"], [200, None], [200, None]]


def test_what_is_downloaded_is_what_the_table_shows():
    code = (SRC / "pyramide.js").read_text("utf-8")
    assert code.count("L = checked.size ? A.rows.filter((r) => checked.has(r.id)) : tabRows(),") == 2, "the file, and the text for one's own AI"


def test_the_menu_for_downloads_takes_the_rows_the_table_shows():
    """QA, 29 December 2026: the menu said 8 676 rows while the table showed 800. The page's own function is run here."""
    code = (SRC / "nedlasting.js").read_text("utf-8")
    picked = _between(code, "  picked = () =>", "\n  directOf")
    got = _follow("""
const checked = new Set(), %s;
say.push(picked().length);
pkFrom({ id: "st2", ghost: 1, dep: 2 }); say.push(picked().length);
checked.add("d1"); say.push(picked().length); checked.clear();
pkOff(); say.push(picked().length);
""" % picked.strip().rstrip(","))
    assert got == [200, 50, 1, 200], "all, those of the choice, those that are ticked, and all again"


def test_every_choice_goes_through_it():
    code = {n: (SRC / n).read_text("utf-8") for n in ("detaljer.js", "pyramide.js", "tabell.js")}
    assert code["detaljer.js"].count("if (sel) seeRow(sel);") == 2, "both ways a row is chosen"
    assert "\n  const r = near(e);\n  pkFrom(r);\n" in code["pyramide.js"]
    drawn = code["tabell.js"][code["tabell.js"].index("function table()"): code["tabell.js"].index("/* ---- one column's menu")]
    assert "T = tabRows()," in drawn and " vis" not in drawn, "the table draws the rows that belong to the choice"
    assert '"Fra bildet: "' in code["tabell.js"], "the reader sees why there are fewer rows"
def test_the_journey_is_followed_too():
    got = _follow("""
pkNode("d3"); look("a node that is a row");
RV.direct = [{ id: "d5" }, { id: "d6" }, { id: "x1" }]; pkNode("s1"); look("a node that is not");
pkNode(null); look("outside");
""")
    assert [x[:4] for x in got] == [["a node that is a row", 200, None, "d3"], ["a node that is not", 2, "Navn s1", ""], ["outside", 200, None, ""]]


def test_every_choice_on_the_journey_goes_through_it_too():
    code = {n: (SRC / n).read_text("utf-8") for n in ("detaljer.js", "pyramide.js", "reise-rom.js", "tabell.js", "livskvalitet.js")}
    assert code["detaljer.js"].count("if (sel) seeRow(sel);") == 2, "both ways a row is chosen"
    assert "pkFrom(r);" in code["pyramide.js"] and "if (!stay) pkNode(RV.id);" in code["reise-rom.js"]
    drawn = code["tabell.js"][code["tabell.js"].index("function table()"): code["tabell.js"].index("/* ---- one column's menu")]
    assert "T = tabRows()," in drawn and " vis" not in drawn, "the table draws the rows that belong to the choice"
    assert '"Fra bildet: "' in code["tabell.js"], "the reader sees why there are fewer rows"


def test_the_quality_of_life_uses_the_standard_panel_and_a_window():
    code = (SRC / "livskvalitet.js").read_text("utf-8")
    pick = code[code.index("function lkPick("): code.index("function lkTable(")]
    assert 'pickLag({ k: "qol"' in pick and "pkSet(" in pick and "lkEvents(g, s)" in pick
    assert 'openWin({ t: "qol", g, s })' in code and '"Se alle detaljer"' in code
    assert "lkSide(o)" in (SRC / "kart-lag.js").read_text("utf-8")
    assert "async qol(x)" in (SRC / "vindu-innhold.js").read_text("utf-8")
