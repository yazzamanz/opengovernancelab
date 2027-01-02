"""The search of /tvilling/ finds anything: a section by its law and number, and a question in whole words by what it is about (sok.js).

The page's own code is run in Node. tests/search_every_surface.mjs tries the list itself in a browser, on every surface.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = (SRC / "sok.js").read_text("utf-8")


def _between(start: str, end: str) -> str:
    return CODE[CODE.index(start): CODE.index(end, CODE.index(start))]


def _run(program: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize("q, law, number", [
    ("barnehageloven § 8", "barnehageloven", "8"),
    ("barnehageloven §8", "barnehageloven", "8"),
    ("pbl 29-5", "pbl", "29-5"),
    ("§ 8 i barnehageloven", "barnehageloven", "8"),
    ("paragraf 19 a barnehageloven", "barnehageloven", "19a"),
    ("barnehageloven § 19 a", "barnehageloven", "19a"),
])
def test_a_section_is_named_by_its_law_and_number(q: str, law: str, number: str):
    asked = _run(f"""
let asked;
const finder = (name) => (asked = name, () => true), ranker = () => () => 0, isAmend = () => false, surf = () => ({{ rows: [{{ i: 0, kind: 0, size: 1 }}] }});
{_between("function sokCite(q)", "async function sokSection")}
const c = sokCite({json.dumps(q)});
console.log(JSON.stringify([asked, c && c.no]));""")
    assert asked == [law, number]


@pytest.mark.parametrize("q", ["barnehage", "§ 8", "2027", "1101"])
def test_other_words_name_no_section(q: str):
    assert _run(f"""
const finder = () => () => true, ranker = () => () => 0, isAmend = () => false, surf = () => ({{ rows: [{{ i: 0, kind: 0, size: 1 }}] }});
{_between("function sokCite(q)", "async function sokSection")}
console.log(JSON.stringify(sokCite({json.dumps(q)})));""") is None


def test_a_question_is_searched_by_what_it_is_about_and_the_list_says_so():
    program = f"""
const sokFind = (x) => (x === "barnehageplass" ? [{{ near: 1 }}] : []);
{_between("const SOKSMALL", "function sokCol")}
console.log(JSON.stringify([sokCore("Hvor søker jeg om barnehageplass?"), sokBest("Hvor søker jeg om barnehageplass?"), sokBest("zzzz")]));"""
    core, best, none = _run(program)
    assert core == "søker barnehageplass"
    assert best == {"x": "barnehageplass", "G": [{"near": 1}]}
    assert none == {"x": "zzzz", "G": []}
    assert "Ingen navn har alle ordene. Her er treffene på «" in CODE


def test_a_word_that_begins_a_name_goes_before_a_longer_one_found_inside_another():
    """«hvem må rydde snø»: «rydde» stands only inside «utrydde»."""
    program = f"""
const sokFind = (x) => ({{ rydde: [{{ near: 2 }}], snø: [{{ near: 1 }}], utstyr: [{{ near: 2 }}] }}[x] || []);
{_between("const SOKSMALL", "function sokCol")}
console.log(JSON.stringify(["hvem må rydde snø", "rydde utstyr"].map((q) => sokBest(q).x)));"""
    assert _run(program) == ["snø", "utstyr"]


def test_a_named_section_is_not_followed_by_hits_on_half_of_its_name():
    """«pbl 29-5» is the section; what only has «pbl», or the number inside a date, is not what was asked for."""
    assert "G2 = cited && words !== q ? [] : found2.G" in CODE
    assert 'cited && g.near > 1 && g.h === "Lover og forskrifter"' in CODE


def test_a_life_event_ai_chose_says_so_in_its_own_line():
    """Digdir has some of the life events on its list (d), AI chose the others, as chosenBy in liv.js says on Borgerreisen."""
    program = f"""
const OPUS = "M", LDAY = "D", sokLife = () => 0, EVF = {{ e: [{{ id: "a", w: "A", k: "", d: ["Digdir", "x"] }}, {{ id: "b", w: "B", k: "" }}] }};
const L = {_between("EVF.e.map((e) => ({ w: e.w", chr(10)).rstrip().rstrip(",")};
console.log(JSON.stringify(L.map((x) => x.ai)));"""
    assert _run(program) == ["", "Valgt av KI (M, D). Ikke validert"]


def test_the_rows_ai_wrote_say_so_in_the_list():
    """Rule 4 in AGENTS.md: the mark stands where the text stands, with the model and the date."""
    assert '["tjenester", "krav", "feil"].includes(id) ? u.mark : null' in CODE
    assert "kiWords(x.ai[2], x.ai[3])" in CODE
    assert '? "Laget av KI" : ""' in CODE, "a solution made by AI says so in its own line"
