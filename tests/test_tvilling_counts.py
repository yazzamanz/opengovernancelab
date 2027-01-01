"""Counts on /tvilling/ that said something else than they counted (issue #1308): laws "in force" that were not, Stortinget's passed changes and bills in one
figure, forms the front page left out without a word, and a part of a period called the whole."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish.steps.lawstack import acts_on_others, is_a_law
from ogl_publish.tvilling import rules
from ogl_publish.tvilling.common import Source

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _between(name: str, start: str, end: str) -> str:
    code = _file(name)
    return code[code.index(start): code.index(end, code.index(start))]


def _run(script: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _put(data: Path, name: str, value: Any) -> None:
    data.mkdir(parents=True, exist_ok=True)
    (data / name).write_text(json.dumps(value), "utf-8")


NODES = [
    {"id": "law:2000-01-01-1", "t": "law", "name": "Forvaltningsloven"},
    {"id": "law:2025-06-20-1", "t": "law", "name": "Forvaltningsloven", "in_force_state": "not_in_force"},
    {"id": "law:2020-01-01-2", "t": "law", "name": "Endringslov til skatteloven"},
    {"id": "law:2021-01-01-3", "t": "law", "name": "Lov om endring av juridisk kjønn"},
    {"id": "forskrift:2020-01-01-4", "t": "forskrift", "name": "Forskrift om noe", "in_force_state": "not_in_force"},
    {"id": "service:brreg:1", "t": "form", "name": "Et skjema"},
]


# --- what the build sends


def test_the_build_sends_which_laws_and_regulations_are_not_in_force(tmp_path: Path):
    _put(tmp_path / "data", "pyramid.json", {"nodes": NODES})
    assert rules.not_in_force(Source(tmp_path)) == [1, 4]


def test_laws_that_only_act_on_others_are_found_by_the_rule_the_stack_leaves_them_out_by(tmp_path: Path):
    _put(tmp_path / "data", "pyramid.json", {"nodes": NODES})
    assert rules.acting_on_others(Source(tmp_path)) == [2], "a law about changing one's legal gender is a law of its own"
    for name in ("Endringslov til skatteloven", "Lov om oppheving av ervervsloven mv.", "Straffelovens ikraftsettingslov"):
        assert acts_on_others(name) and not is_a_law(name)
    assert not acts_on_others("Lov om endring av juridisk kjønn") and is_a_law("Lov om endring av juridisk kjønn")


# --- what the page makes of it

ROLLER = _between("roller.js", "const bornOf = (r) => {", "  longW = () =>").rstrip().rstrip(",") + ";"
APART = _between("strommer.js", "const waitApart = ", "function sixSurfaces() {")
NOT_YET = _between("flater.js", "const notYet = (i) =>", "function surfaces() {")
NAME_OF = _between("flater.js", "  // A law or regulation that is passed and has not begun", "  const docRows = ")
PAGE = """
const T0 = Date.UTC(2014, 0, 1), num = (s) => Math.round((Date.parse(s) - T0) / 864e5), TODAY = num("2026-12-29"), OLD = num("1996-12-29"), nf = (n) => String(n);
const DATA = {
  docs: [["Forvaltningsloven", 0, 1, null, "2000-01-01-1"], ["Forvaltningsloven", 0, 1, null, "2025-06-20-1"], ["Endringslov til skatteloven", 0, 1, null, "2020-01-01-2"],
         ["Forskrift om noe", 1, 1, null, "2020-01-01-4"]],
  coming: [], nif: [1, 3], chg: [2],
};
const rows = DATA.docs.map((d, i) => ({ i, kind: d[1] }));
"""


def test_a_law_not_in_force_is_counted_apart_and_its_row_says_so():
    got = _run(PAGE + ROLLER + APART + NOT_YET + """
const same = new Map([["Forvaltningsloven", 2], ["Endringslov til skatteloven", 1], ["Forskrift om noe", 1]]);
""" + NAME_OF + """
const on = rows.filter(begun(TODAY)), laws = on.filter((r) => r.kind === 0), regs = on.filter((r) => r.kind === 1);
console.log(JSON.stringify({ laws: laws.map((r) => r.i), regs: regs.length, words: lawsApart(rows, on, laws.length, TODAY), reg: waitApart(rows, 1),
  names: DATA.docs.map((d, i) => nameOf(d, i)), earlier: rows.filter(begun(num("2020-06-01"))).map((r) => r.i) }));
""")
    assert got["laws"] == [0, 2] and got["regs"] == 0
    assert got["words"] == ". 1 til er vedtatt, men har ikke begynt å gjelde. 1 av de 2 bare endrer, opphever eller setter i kraft andre lover, etter navnet å dømme"
    assert got["reg"] == ". 1 til er vedtatt, men har ikke begynt å gjelde"
    assert got["names"][1] == "Forvaltningsloven (2025, vedtatt, ikke i kraft)" and got["names"][0] == "Forvaltningsloven (2000)"
    assert got["names"][3] == "Forskrift om noe (vedtatt, ikke i kraft)" and got["names"][2] == "Endringslov til skatteloven"
    assert 1 not in got["earlier"], "a law not in force today did not apply before today either"


def test_a_law_not_in_force_with_a_day_ahead_counts_from_that_day():
    got = _run(PAGE + ROLLER + """
DATA.coming = [[num("2027-01-01"), 1, "law:2025-06-20-2", ["starts"], "2027-01-01"]];
console.log(JSON.stringify([rows.filter(begun(TODAY)).map((r) => r.i), rows.filter(begun(num("2027-02-01"))).map((r) => r.i)]));
""")
    assert got == [[0, 2], [0, 1, 2]]


def test_the_count_says_how_it_counts_and_says_the_selection():
    code = _file("strommer.js")
    assert '"lover " + some + at + (now ? lawsApart(rows, on, l, s.t) : "")' in code
    assert 'some = rows.length < rules.length ? "i utvalget " : ""' in code
    assert "Lover som bare endrer andre lover, midlertidige lover og lover som ikke gjelder ennå, er ikke med" in _file("flater.js")
    assert '["Gjelder", "Vedtatt, ikke i kraft"]' in _file("flater.js")


STORTING = _between("pyramide.js", "const stortingWait = ", "/* The state's money:")
SEEN2 = _between("pyramide.js", "const seen2 = (L, d) => {", "/* How many there are of each")
TRYKK = _between("trykk.js", "C3 = isE ? [] :", "      law = (c) =>").rstrip().rstrip(",")


def test_the_two_figures_of_stortinget_are_the_windows_at_the_last_day():
    got = _run("""
const T0 = Date.UTC(2014, 0, 1), num = (s) => Math.round((Date.parse(s) - T0) / 864e5), TODAY = num("2026-12-29"), nf = (n) => String(n), isE = false;
const DATA = { docs: [["A", 0], ["B", 0], ["F", 1]],
  coming: [[num("2027-01-01"), 0, "law:2026-06-20-1", ["starts"], "2027-01-01"], [null, 1, "law:2026-06-20-2", ["changes"], null], [null, 0, "", ["changes"], null],
           [num("2027-01-01"), 2, "forskrift:2026-06-20-3", ["changes"], "2027-01-01"], [num("2026-01-01"), 0, "law:2025-06-20-4", ["changes"], "2026-01-01"]] };
const E = [{ wait: 1, kind: 3, bill: { ev: [["X", num("2026-11-01")]] } }, { wait: 1, kind: 3, bill: { ev: [] } }, { wait: 1, kind: 2 }];
const q = (name, D2, x, c) => { const L = D2.filter((d) => d != null).sort((p, z) => p - z); return { name, L, none: D2.length - L.length, x, c }; };
""" + SEEN2 + STORTING + "const W3 = E.filter((r) => r.wait && r.kind === 3), " + TRYKK + """;
const w = stortingWait(q, E, 0);
console.log(JSON.stringify({ last: stortingAt(w, TODAY), window: [dated.length, und.length, W3.length], before: stortingAt(w, num("2026-07-01")),
  short: stortingWords(stortingAt(w, TODAY), 50, (t) => t.length * 7), long: stortingWords(stortingAt(w, TODAY), 900, (t) => t.length * 7) }));
""")
    assert got["last"] == [got["window"][0] + got["window"][1], got["window"][2]] == [3, 2]
    assert got["before"] is None, "the data has only what waits today, so nothing is said of an earlier day (issue #1612)"
    assert got["short"] == ["3 vedtatt", "2 forslag"]
    assert got["long"] == ["3 endringer er vedtatt, men gjelder ikke ennå", "2 forslag er til behandling"]


def test_the_picture_no_longer_says_without_a_date_in_the_other_sense():
    code = _file("pyramide.js")
    assert "uten dato" not in code[code.index("const stortingWait"):code.index("/* The state's money:")]
    assert re.search(r'if \(isE && q\.none\) write\(nf\(q\.none\) \+ " uten dato"', code), "only the EU says it, about the day the EU adopted a rule"
    assert "vet vi ikke hvilken dag loven ble vedtatt." in code
    trykk = _file("trykk.js")
    assert '["Vedtatt, dagen er bestemt", nf(dated.length)]' in trykk and '["Vedtatt, dagen er ikke bestemt", nf(und.length)]' in trykk


FORMS = _between("losninger.js", "function addForms() {", "/* The window for a solution")


def test_the_caveat_on_the_front_page_says_how_many_forms_stand_there_as_solutions():
    """The front page counts the forms tied to a rule (821); those that are not (87) it shows as solutions. The caveat says so, and the numbers add up to all (908)."""
    got = _run("""
const nf = (n) => String(n), DATA = { docs: [["Et skjema", 4, 0, null, "service:brreg:1"]] };
const T = { src: "Lovdata.", rows: [{ i: 0, kind: 4 }] }, X = { rows: [] };
const F0 = [{ name: "Et skjema", in: true, links: [null, "https://x/skjema/1"] }, { name: "Innførselsdeklarasjon", in: false, links: [null, "https://x/skjema/2"] },
            { name: "Enhetsdokumentet", in: false, links: [null, "https://x/skjema/3"] }];
const surf = (id) => (id === "tvillingen" ? T : X), formRows = () => F0.map((f) => ({ ...f }));
""" + FORMS + """
addForms(); addForms();
console.log(JSON.stringify({ src: T.src, forms: T.rows.filter((r) => r.kind === 4).length, out: T.rows.filter((r) => r.in === false).length, all: F0.length }));
""")
    assert got["src"] == "Lovdata. 2 av 3 skjemaer bygger ikke på en lov eller forskrift i dataene våre. De står i tabellen som løsninger, ikke som skjemaer."
    assert got["forms"] + 2 == got["all"], "the forms counted as forms and those the sentence names are all the forms"


WHOLE = _between("tidslinje.js", "const wholeAhead = () => {", "/* Bills and rules from the EU wait")


def test_with_a_suggestion_on_the_line_by_the_date_says_the_part_of_the_whole():
    got = _run("""
const nf = (n) => String(n), checked = new Set(), lit = () => true, A = { only: 1 };
const S = { q: "", only: "", focus: new Set() };
const base = Array.from({ length: 10 }, (_, i) => ({ id: i, jan: i < 6, wait: i === 9 }));
const finder = () => () => true, changedIn = () => true;
""" + WHOLE + """
const off = wholeAhead(); S.focus = new Set(["nyttar"]);
console.log(JSON.stringify([off, wholeAhead()]));
""")
    assert got == ["", " av 9"]
    assert 'wholeAhead() + " endringer fram til " + short(S.to)' in _file("tidslinje.js")


def test_the_export_writes_both_lists_into_data_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """QA on #1379: replacing either list with [] in ``parts`` must fail a test. Every other part is stubbed; these two are read from the fixture."""
    _put(tmp_path / "data", "pyramid.json", {"nodes": NODES, "links": []})
    for name in ("short_ministries", "changes", "services", "stack", "eu_by_year", "bills", "circulars", "words", "notes", "documents"):
        monkeypatch.setattr(rules, name, lambda *a: [])
    monkeypatch.setattr(rules, "coming", lambda source: [])
    monkeypatch.setattr(rules, "eu_waiting", lambda source: {})
    data = rules.parts(Source(tmp_path), None)
    assert data["nif"] == [1, 4] and data["chg"] == [2]
    assert (len(data["nif"]), len(data["chg"])) == (2, 1), "one law and one regulation not in force; one law that only changes another"
