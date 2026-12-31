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
