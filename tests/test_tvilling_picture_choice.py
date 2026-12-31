"""Issue #1323: a choice made in the picture holds for every count a reader sees or copies, not only for the table.

The table showed 552 rows from the picture's choice of a ministry, while the AI file said "hele utvalget", the copied link text said 8 676 and the link
opened all the rows. And rows ticked by hand were named after the search that was on when the file was made, not the one they were found by.
The page's own functions are run in Node, with the rest of the page made as small as it can be."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _text(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _between(code: str, begins: str, ends: str) -> str:
    at = code.index(begins)
    return code[at: code.index(ends, at)]


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


# 200 rows: every fourth belongs to ministry 2, the first 100 have the search word
ROWS = """
const DEP = ["Arbeids- og inkluderings", "Barne- og familie", "Kunnskaps", "Klima- og miljø"],
  A = { id: "tvillingen", name: "Tvillingen", title: "Alt", src: "Kilden.", kinds: [["Lov"]], cols: [], views: [["Bilde"]],
    rows: Array.from({ length: 200 }, (_, i) => ({ id: "d" + i, name: "Lov " + i, dep: i % 4 === 3 && i < 80 ? -1 : i % 4 })) },
  depName = (d) => (d < 0 ? "Uten departement" : DEP[d] + "departementet"), FOLK = { s: [] }, HOLDS = {}, LIV = [];
let S = { view: 0, from: 1, t: 2, dep: "", kinds: new Set([0]), q: "skole" }, vis = A.rows.filter((r) => +r.id.slice(1) < 100), shown = 60, sel = null; const ownP = () => S;
const $ = () => ({ scrollTop: 0, querySelectorAll: () => [] }), pills = () => {}, table = () => {}, specOf = (r) => ({ t: "row" });
"""
PICTURE = _text("bilde-tabell.js")
FILES = _between(_text("pyramide.js"), "const BYAI =", "/* ---- Views with a name")
PAGE = """
const nf = (n) => String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, " "), say = (d) => "dag " + d, num = () => 99, iso = () => "2025-01-01",
  fOf = () => null, fWords = () => "", focus = () => [], kiWords = () => "KI", readOn = () => "", MIXED = "modellene", LES = "", SOURCE = {},
  refText = () => "", DATA = { docs: [] }, shownCols = () => [];
let checked = new Set();
"""


def _ai(steps: str) -> dict:
    got = _run(ROWS + PICTURE + PAGE + FILES + steps)
    assert isinstance(got, dict)
    return got


def _lines(text: str) -> list[str]:
    return [x for x in text.split("\n") if x.startswith("- ") and ": " in x][:8]


def test_the_ai_file_names_the_choice_in_the_picture_and_counts_its_rows():
    got = _ai("""
pkFrom({ id: "st2", ghost: 1, dep: 2 });
const [text, n] = context().slice(1);
console.log(JSON.stringify({ text, n, table: tabRows().length }));
""")
    assert got["n"] == got["table"] == 25
    assert "- Fra bildet: Kunnskapsdep." in got["text"]
    assert "- Rader: 25, utvalget fra bildet" in got["text"]
    assert "hele utvalget" not in got["text"]


def test_rows_ticked_by_hand_are_not_given_the_search_that_is_on_now():
    got = _ai("""
checked = new Set(["d150", "d151"]);
pkFrom({ id: "st2", ghost: 1, dep: 2 });
const [text, n] = context().slice(1);
console.log(JSON.stringify({ text, n }));
""")
    assert got["n"] == 2
    assert "- Rader: 2, valgt for hånd" in got["text"]
    for gone in ("Søk:", "skole", "Departement:", "Typer:", "Fra bildet"):
        assert gone not in got["text"].split("## Kilder")[0], gone


def test_without_a_choice_the_file_says_as_before():
    got = _ai("""console.log(JSON.stringify({ text: context()[1] }));""")
    assert "- Søk: skole" in got["text"] and "- Rader: 100, hele utvalget" in got["text"] and "Fra bildet" not in got["text"]


def test_a_view_carries_the_ministry_and_the_receiver_gets_the_same_rows():
    """The sender's view, saved or shared, holds what was pressed. The receiver's table makes the same choice when it is drawn."""
    got = _ai("""
pkFrom({ id: "st2", ghost: 1, dep: 2 });
const how = PK.how, sent = tabRows().length;
// the receiver: nothing chosen in the picture
PK = null;
PKW = { a: "tvillingen", p: JSON.parse(JSON.stringify(how)) };
const made = pkPut(PKW.p);
console.log(JSON.stringify({ how, sent, made, got: tabRows().length, w: pkNow()?.w, waits: PKW }));
""")
    assert got["how"] == {"d": "Kunnskaps"}, "the ministry by its name, not its place in the list"
    assert got["made"] is True and got["got"] == got["sent"] == 25 and got["w"] == "Kunnskapsdep."
    assert got["waits"] is None


def test_a_service_waits_for_its_figures_and_a_name_not_in_the_build_is_left_out():
    got = _ai("""
FOLK.wait = 1;
PKW = { a: "tvillingen", p: { u: "Grunnskole" } };
const early = pkPut(PKW.p), waits = !!PKW;
FOLK.wait = 0;
const late = pkPut(PKW.p);
PKW = { a: "tvillingen", p: { d: "Ikke et departement" } };
const odd = pkPut(PKW.p);
console.log(JSON.stringify({ early, waits, late, odd, left: PKW, rows: tabRows().length }));
""")
    assert got == {"early": False, "waits": True, "late": False, "odd": False, "left": None, "rows": 100}


def test_the_table_makes_the_choice_that_came_with_the_view():
    code = _text("tabell.js")
    drawn = _between(code, "function table()", "const R = $(\"rows\")")
    assert "if (PKW.a !== A.id) PKW = null;" in drawn and "else if (pkPut(PKW.p)) return;" in drawn
    assert "PK = PKW = null;" in _between(code, "function clearAll() {", "\n}\n")
    put = _between(_text("pyramide.js"), "function putView(o, name, mine) {", "putView.hold = 1;")
    assert "PKW = o.p && typeof o.p === \"object\"" in put
    view = _between(_text("pyramide.js"), "function viewNow(only) {", "\n}\n")
    assert "if (pk?.ids && pk.how) o.p = pk.how;" in view, "both «Del visningen» and «Del bare filtrene»"


MENU = _between(_text("pyramide.js"), "function shareMenu() {", "for (const [id, f, at] of [")
WORDS = _between(_text("pyramide.js"), "/* A choice in the picture that a link", "  autoName = () =>").rstrip().rstrip(",") + ";"


def _menu(steps: str) -> dict:
    got = _run(ROWS.replace("const $ = () =>", "let $ = () =>") + PICTURE + """
const nf = (n) => String(n), isAna = () => false, fltOn = () => [], fOf = () => null, focus = () => [], FN = {}, ico = () => "i",
  el = (t, o, ...k) => ({ t, o, k: k.flat() }), p = { replaceChildren: (...k) => (p.k = k.filter(Boolean)), hidePopover: () => {} },
  sent = [], share = (o, name, words, n) => sent.push({ o, words, n }), viewNow = (only) => ({ i: A.id, s: {}, ...(PK?.how ? { p: PK.how } : {}) });
$ = () => p;
""" + WORDS + MENU + steps + """
const text = (x) => (typeof x === "string" ? x : (x.k || []).map(text).join(""));
p.k.filter((x) => x.t === "button").forEach((b) => b.o.onclick());
console.log(JSON.stringify({ sent, said: p.k.filter((x) => x.t === "p").map(text) }));
""")
    assert isinstance(got, dict)
    return got


def test_the_copied_text_counts_the_rows_the_link_opens():
    got = _menu("""S.q = ""; pkFrom({ id: "st2", ghost: 1, dep: 2 }); shareMenu();""")
    for x in got["sent"]:
        assert x["n"] == 25 and "Fra bildet: Kunnskapsdep." in x["words"] and x["o"]["p"] == {"d": "Kunnskaps"}
    assert not any("følger ikke med" in s for s in got["said"])


def test_a_choice_the_link_cannot_carry_is_said_and_left_out_of_the_words_and_the_count():
    """A place on the journey or a square of quality of life is chosen without `how`: the link opens all the rows, and the menu says so."""
    got = _menu("""S.q = ""; pkSet("Barnehage", A.rows.slice(0, 7)); shareMenu();""")
    for x in got["sent"]:
        assert x["n"] == 100 and not any("Fra bildet" in w for w in x["words"]) and "p" not in x["o"]
    assert any("«Barnehage»" in s and "følger ikke med lenken" in s and "alle 100 radene" in s for s in got["said"])


def test_the_download_window_and_the_file_name_of_ticked_rows_leave_the_search_out():
    code = _text("nedlasting.js")
    pack = _between(code, "async function pack() {", "\n}\n")
    name = re.search(r"\n    name = (.*),\n", pack)[1]
    window = _between(pack, "checked.size\n        ? el(", "body,")
    got = _run(
        """const A = { id: "lover" }, surfN = () => "Lover og forskrifter", autoName = () => "Lov, barnehage", nf = String,
  filterW = () => ["Type: Lov", "Søk: barnehage"], el = (t, o, ...k) => k.join("");
const out = [];
for (const [checked, n] of [[new Set(["a", "b"]), 2], [new Set(["a"]), 1], [new Set(), 9]]) out.push([%s, %s]);
""" % (name, window.rstrip().rstrip(","))
        + _between(_text("pyramide.js"), "  slug = (n) =>", "  bn2 = ").replace("  slug = (n) =>", "function slug(n) { return (").rstrip().rstrip(",")
        + "); }\nconsole.log(JSON.stringify(out));"
    )
    assert got == [
        ["lover-og-forskrifter-2-valgte", "2 valgt for hånd"],
        ["lover-og-forskrifter-1-valgt", "1 valgt for hånd"],
        ["lover-og-forskrifter-lov-barnehage", "Type: Lov · Søk: barnehage"],
    ]


def test_a_ministry_the_receivers_build_lacks_chooses_nothing_and_not_the_rows_without_a_ministry():
    """QA on #1429: a renamed or split ministry is not found by name. It must not fall to -1, the rows with no ministry."""
    got = _ai("""
const out = [];
for (const d of ["Ukjent departement", "-"]) {
  PK = null;
  PKW = { a: "tvillingen", p: { d } };
  const made = pkPut(PKW.p);
  out.push([d, made, tabRows().length, pkNow()?.w || null, PKW]);
}
console.log(JSON.stringify({ out }));
""")
    unknown, none = got["out"]
    assert unknown == ["Ukjent departement", False, 100, None, None], "nothing is chosen, and the view opens with all its rows"
    assert none[1] is True and none[2] == 20 and none[3] == "Uten departement", "the rows without a ministry are still a choice of their own"
