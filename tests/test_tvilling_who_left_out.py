"""A choice of group or field says how many rows it leaves out because the data gives them none, and can show them (issue #1305).

A rule gets a group («Hvem det er for») and a field («Tema») only through a service that builds on it. Bokføringsloven has none in the data,
so choosing «Bedrifter og næringsdrivende» in Endringer used to drop it without a word. The page's own code is run in Node on the real
rows of the build of 30 December 2026, as data.json and org.json hold them: Bokføringsloven, which no service names, and Regnskapsloven,
which «Innsending av årsregnskap» and «Ettergivelse av forsinkelsesgebyr for årsregnskap» build on, both for «Bedrifter og næringsdrivende».
On the live data of that day the line says 315 of the 389 changes that begin on 1 January 2027; that count moves with the data and is not
held here.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
# data.json docs: [short title, kind, ministry, size, lov_id]; the index of each is its own in the build, kept so that the ties stay as they are
DOCS = {367: ["Bokføringsloven", 0, 4, 2557, "2004-11-19-73"], 289: ["Regnskapsloven", 0, 4, 4383, "1998-07-17-56"]}
# data.json services: [name, field, level, laws, slug, ...]; org.json s (bodies and roles) and a (groups) of the same two services
SERVICES = [["Ettergivelse av forsinkelsesgebyr for årsregnskap", "Starte og drive virksomhet", "stat", [289],
             "stat-ettergivelse-av-forsinkelsesgebyr-for-aarsregnskap"],
            ["Innsending av årsregnskap", "Starte og drive virksomhet", "stat", [289], "stat-innsending-av-aarsregnskap"]]
AN = ["Barn og unge", "Familier", "Studenter og lærlinger", "Eldre", "Syke og folk med funksjonsnedsettelse", "Arbeidstakere og arbeidssøkere",
      "Bedrifter og næringsdrivende", "Boligeiere og byggherrer", "Innvandrere og flyktninger", "Lag og foreninger", "Økonomisk vanskeligstilte",
      "Alle innbyggere", "Etterlatte"]
ROWS = [{"id": "e10208", "name": "Bokføringsloven", "kind": 0, "doc": 367}, {"id": "e-regnskap", "name": "Regnskapsloven", "kind": 0, "doc": 289}]


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    return code[code.index(start): code.index(end, code.index(start))]


def _run(body: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    docs = [DOCS.get(i) for i in range(max(DOCS) + 1)]
    who = _between("hvem-hvor.js", "function who(r) {", "/* What can be chosen")
    choose = _between("hvem-hvor.js", "function can() {", "/* The columns that say")
    through = _between("tabell.js", "function through(r, skip) {", "/* Under a ministry filter")
    program = f"""
const DATA = {{ docs: {json.dumps(docs)}, services: {json.dumps(SERVICES)} }};
const ORG = {{ an: {json.dumps(AN)}, s: [[[4, "a"], [71, "u"]], [[4, "a"], [71, "u"]]], a: [[6], [6]], d: {{ 289: [[4, "a"]], 367: [[4, "a"]] }}, o: [] }};
const V = DATA.services.map((q) => ({{ name: q[0], base: q[3] }})),
  surf = (id) => ({{ rows: V }}), orgAt = () => -1, depName = () => "", fltOk = () => true, colBy = () => null,
  nf = (n) => String(n), el = (t, a, ...k) => ({{ t, a, k: k.flat() }}), said = [], setWho = (k, v) => said.push([k, v]);
let WIX = null, A = {{ id: "lovendringer", rows: {json.dumps(ROWS)} }}, S = {{ kinds: new Set([0]), dep: "", cf: {{}}, aud: "", tema: "", org: "", place: "" }};
{who}
{choose}
{through}
const ids = () => A.rows.filter((r) => through(r)).map((r) => r.name), same = (L) => L;
{body}
"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def test_a_group_leaves_out_bokforingsloven_and_says_so():
    """«Bedrifter og næringsdrivende» keeps Regnskapsloven and leaves out Bokføringsloven. The line by the filters counts it and says why,
    and its button chooses the rows with no group, which shows Bokføringsloven and not Regnskapsloven."""
    out = _run("""
const all = ids();
S.aud = "Bedrifter og næringsdrivende";
const kept = ids(); WLEFT = whoLeft(same, same);
const line = whoLeftLine()[0], text = line.k.filter((x) => typeof x === "string").join("");
line.k.find((x) => x.t === "button").a.onclick();
S.aud = said[0][1];
const bare = ids(), after = whoLeft(same, same);
S.aud = ""; S.tema = "Starte og drive virksomhet";
const tema = whoLeft(same, same);
console.log(JSON.stringify({ all, kept, text, button: line.k.find((x) => x.t === "button").k, said, bare, after, tema }));
""")
    assert out["all"] == ["Bokføringsloven", "Regnskapsloven"]
    assert out["kept"] == ["Regnskapsloven"]
    assert out["text"] == "1 rad er holdt utenfor fordi ingen tjeneste i dataene knytter den til en brukergruppe. "
    assert out["button"] == ["Vis dem"]
    assert out["said"] == [["aud", "Uten brukergruppe i dataene"]]
    assert out["bare"] == ["Bokføringsloven"], "the rows with no group, and no other"
    assert out["after"] is None, "with the rows with no group shown, none is left out for that reason"
    assert out["tema"] == {"k": "tema", "n": 1}, "a field is tied the same way, through the services, and is told the same way"


def test_no_line_when_nothing_is_chosen_or_nothing_is_left_out():
    out = _run("""
const before = whoLeft(same, same);
A.rows = A.rows.filter((r) => r.name === "Regnskapsloven");
S.aud = "Bedrifter og næringsdrivende";
const none = whoLeft(same, same);
WLEFT = none;
console.log(JSON.stringify([before, none, whoLeftLine()]));
""")
    assert out == [None, None, []]


def test_the_count_takes_the_same_steps_as_the_table():
    """The other filters, the search and the period are taken before the rows are counted, so the line counts only what the choice alone
    keeps out; the choice itself is left out of the filters it is counted under."""
    narrow = _between("tilstand.js", "function narrow(jump) {", "function sorted()")
    # found takes the same steps through near; its search also records which words the AI word list linked, for the rows shown only (issue #1302)
    assert "found = near(base, finder(S.q, viaList));" in narrow and "vis = found.filter(late);" in narrow and "WLEFT = whoLeft(near, late);" in narrow
    assert "const near = (L, h = has) => L.filter((r) => (!F || F.has(r)) && h(r))," in narrow and "has = finder(S.q);" in narrow
    assert "whoOk(r, skip?.who) &&" in _between("tabell.js", "function through(r, skip) {", "/* Under a ministry filter")
    assert "...whoPills(),\n    ...whoLeftLine()," in (SRC / "tabell.js").read_text("utf-8"), "the line stands by the choice it is about"
