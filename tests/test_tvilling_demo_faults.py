"""Faults a demo of the live site showed on 31 December 2026, in /tvilling/ (issue #1302 for the search itself)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _read(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _node(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("row, few_row, snug_row, classes", [
    (1300, 900, 1100, []),           # it all has room
    (1437, 900, 1200, ["snug"]),     # a kommune is chosen on a laptop of 1366 px: the words of the tools give way, and the menu stays
    (1900, 900, 1500, ["snug", "few"]),
])
def test_a_chosen_kommune_does_not_take_the_menu_away_on_a_laptop(row: int, few_row: int, snug_row: int, classes: list[str]):
    code = _read("samme-tid.js")
    fit = code[code.index("function navFit() {"):code.index("function menuFill() {")].split("/* ")[0]
    got = _node(f"""
const C = new Set(), top = {{ clientWidth: 1366, get scrollWidth() {{ return C.has("few") ? {few_row} : C.has("snug") ? {snug_row} : {row}; }},
  classList: {{ remove: (...k) => k.forEach((x) => C.delete(x)), toggle: (k, on) => (on ? C.add(k) : C.delete(k)), contains: (k) => C.has(k) }} }};
const $ = (id) => (id === "top" ? top : {{ matches: () => false }});
{fit}
navFit(); navFit();
console.log(JSON.stringify([...C]));""")
    assert got == classes


def test_an_age_between_two_phases_of_life_has_a_phase():
    folk, liv = _read("reise-folk.js"), _read("liv.js")
    seg = re.search(r"const SEG = (\[\n.*?\n  \])", folk, re.S)
    near = re.search(r"near = (\(a\) => SEG\.\w+\(.*?\));", liv)
    assert seg and near
    got = _node(f"const SEG = {seg.group(1)}, near = {near.group(1)}; console.log(JSON.stringify([0, 5, 5.5, 6, 39.5, 80, 101].map(near)));")
    assert got == [0, 0, 0, 1, 3, 6, 6], "5,5 years gave no phase, and the ways in the room stopped"


def test_the_choice_of_kommune_takes_a_space_and_is_met_without_norwegian_letters():
    code, tree = _read("kart-filter.js"), _read("samme-tid.js")
    assert "value: fqW," in code and "fqW = e.target.value;" in code, "«Møre og» lost its space at every key"
    assert "bare(r.name).includes(fq)" in tree and "bare(f).includes(fq)" in tree


def test_a_place_the_map_does_not_have_is_said():
    code = _read("kart.js")
    go = code[code.index("function goTo(w) {"):code.index("// A layer is drawn once")]
    assert "bare(n[0]) === q" in go and 'toast("Vi fant ikke «"' in go


def test_the_search_is_one_press_away_on_a_phone():
    assert 'id: "topq"' in _read("om.js") and "onclick: toSearch" in _read("om.js")
    assert "onfocus: () => setTimeout(searchUp, 0)" in _read("tabell.js")
    css = _read("stil-meny.css")
    assert re.search(r"#top #topq \{\n  display: none;", css) and re.search(r"max-width: 760px\) \{\n  #top #topq \{\n    display: grid;", css)


@pytest.mark.parametrize("q, found", [("tromso", ["Tromsø"]), ("4601", ["Bergen"]), ("bergen kommune", ["Bergen"]), ("aalesund", ["Ålesund"]),
                                      ("barnehage i Tromsø", ["Tromsø"]), ("en time", []), ("Oslo", ["Oslo - Oslove"])])
def test_the_portals_search_finds_a_kommune_by_number_and_without_norwegian_letters(q: str, found: list[str]):
    code = (SRC.parents[1] / "portal" / "src" / "find.js").read_text("utf-8")
    kommuner = [{"code": c, "name": n} for c, n in (("4601", "Bergen"), ("5501", "Tromsø"), ("1508", "Ålesund"), ("1121", "Time"), ("0301", "Oslo - Oslove"))]
    got = _node(code[code.index("function kommunerFor("):code.index("async function allKommuner(")]
                + f"console.log(JSON.stringify(kommunerFor({json.dumps(kommuner)}, {json.dumps(q)}).map((k) => k.name)));")
    assert got == found


# --- the figures of the front page (issues #1612 and #1613) ---------------------------------------------------------------

def _src(name: str) -> str:
    return (Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src" / name).read_text("utf-8")


def test_changes_are_counted_out_of_the_laws_and_regulations_only():
    flater, line = _src("flater.js"), _src("tidslinje.js")
    assert "isRule = (r) => r.i != null && D[r.i][1] < 2" in flater and "nf(inCount(R, s))" in flater and '"av " + nf(R.length) + " lover og forskrifter "' in flater
    assert '", av " + nf(rows.length)' not in flater
    assert "v: (r) => (isRule(r) ? inPeriod(r) : null)" in flater, "a guide or a form has no count of changes, and gets no 0"
    assert 'A.id === "tvillingen"' in line[:line.index('" berørt"')][-400:]


def test_a_curve_by_year_ends_at_the_last_whole_year():
    flater = _src("flater.js")
    code = flater[flater.index("const perYear = (rows) => {"):flater.index("const change = (a, b)")]
    got = _node("""
const T0 = Date.UTC(2014, 0, 1), num = (s) => Math.round((Date.parse(s) - T0) / 864e5), TODAY = num("2027-01-01"), B = { years: ["2024", "2025", "2026", "2027"] },
  year = (t) => new Date(T0 + t * 864e5).getUTCFullYear();
""" + code + """
console.log(JSON.stringify(perYear([{ hits: [num("2024-05-01"), num("2026-12-31"), num("2027-01-01")] }])));
""")
    assert got == [1, 0, 1]


def test_named_and_not_named_eu_rules_are_set_against_each_other_over_the_same_years():
    folk = _src("folk.js")
    code = folk[folk.index("  euAt = (a, b) => {"):folk.index("let drawnow = 0;")].rstrip().rstrip(";")
    got = _node("""
const T0 = Date.UTC(2014, 0, 1), num = (s) => Math.round((Date.parse(s) - T0) / 864e5), yearOf = (t) => new Date(T0 + t * 864e5).getUTCFullYear(), euFrom = () => 2024, S = { to: num("2026-06-01") };
const DATA = { euin: { 2017: 100, 2024: 5, 2026: 2 }, eu: ["2024-02-01", "2025-02-01", "2026-02-01", "2026-12-01"].map((d) => ["", "", num(d)]) };
const""" + code + """;
const pick = (a, b) => (({ n, both, w, w0 }) => [n, both, w, w0])(euAt(num(a), num(b)));
console.log(JSON.stringify([pick("2017-01-02", "2026-06-01"), pick("2026-01-02", "2026-06-01"), pick("2017-01-02", "2020-06-01")]));
""")
    assert got == [[107, 7, 3, 2024], [2, 2, 1, 2026], [100, 0, 0, 2024]]


def test_the_picture_says_named_and_says_what_is_only_known_today():
    code = _src("pyramide.js")
    assert '" i bruk"' not in code and '" venter"' not in code
    assert "now: b.every((r) => bornOf(r) == null)" in code and 'past && t.now ? " i dag" : null' in code
    assert '["Vi har bare det", "som venter i dag"]' in code and "på denne dagen.\")" not in code


# --- the search and the figures that were out of sight (issue #1614) ------------------------------------------------------

def test_a_law_found_by_its_text_stands_after_those_found_by_name_with_the_most_hits_first():
    state = _src("tilstand.js")
    code = state[state.index("const hasLaws = () =>"):state.index("let byText = new Set();")]
    got = _node("""
const A = { id: "tvillingen" }, S = { q: "sykepenger" }, DATA = { docs: [["a", 0], ["b", 1], ["c", 0], ["d", 2]] };
let sokText = null;
const finder = (q) => (r) => r.name.includes(q), rows = [["folketrygdloven", 0], ["forskrift om sykepenger", 1], ["skatteloven", 2], ["veileder", 3], ["skjema"]].map(([name, i]) => ({ name, i }));
""" + code + """
const seen = () => rows.filter(meets()).map((r) => [r.i, textHits(r)]), out = [seen()];
sokText = { q: "sykepenger", laws: new Map([[0, 82], [1, 2], [3, 9]]) };
out.push(seen());
sokText.q = "noe annet";
out.push(seen());
console.log(JSON.stringify(out));
""")
    assert got == [[[1, 0]], [[0, 82], [1, 2]], [[1, 0]]], "only a law or a regulation, and only for the words that were searched"
    assert "byText.has(r) ? 3 : rank(r)" in state and "textHits(b) - textHits(a)" in state


def test_the_reader_is_told_how_the_text_of_the_laws_is_searched():
    table, search = _src("tabell.js"), _src("sok.js")
    assert 'ask("Søk i teksten til lovene")' in table and '" treff i teksten"' in table
    assert "Trykk Enter for å søke også i teksten til lovene." in search, "a phone was not told"


def test_figures_that_are_out_of_sight_are_said_and_can_be_opened():
    css, state = _src("stil-flater.css"), _src("tilstand.js")
    assert "#kpis:not(.all) .kpi:nth-child(n + 4)" in css
    assert '"Vis " + more + " tall til"' in state and '"Vis færre tall"' in state
