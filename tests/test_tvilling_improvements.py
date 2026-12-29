"""The owner on 29 December 2026: one workbench for improvements, reached from every surface, where an improvement is an object tied to laws, ministries, life events, forms and prototypes."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


FRAME = """
const DATA = { services: [["A", 0, 0, 0, "plass"], ["B", 0, 0, 0, "stat-pass"]], docs: [["Loven", 0, 3], ["Forskriften", 1, 4]] },
  LIV = [{ id: "bhg", w: "Begynner i barnehagen", d: 1 }], FULL = {}, WT2 = {}, WD = { demo: { d: { t: "Lavere pris", g: ["Et hull"], q: ["Et spørsmål"] } } },
  YA = 0, TODAY = 1, LDAY = "", OPUS = "", nf = String, about = String, low = (w) => w, lawN2 = (w) => w,
  evFlow = () => ({ K: [0], law: [0], err: [0] }), burden = () => ({ forms: 4, co: 1, again: 3, sum: 8 }), evN = () => 10, fixAt = () => ["Riktig pris", "Slik"],
  RG = { svc: new Map([[0, [0]]]), form: new Map([[0, [7]]]) },
  S1 = { tjenester: { rows: [{ dep: 5, base: [0] }, { dep: 6, base: [1] }] }, tvillingen: { rows: [{ size: 30 }, { size: 1 }] },
    losninger: { rows: [{ sol: { ref: "liv", v: 0 }, base2: [0] }, { sol: { ref: "demo", v: "d" }, base2: [0] }] },
    feil: { rows: [{ doc: { i: 0 }, w: 2, dep: 3, wrong: "galt", fix: "rett", b: "ny" }, { doc: { i: 0 }, w: 1, dep: 3, wrong: "verst", fix: "rett" }, { doc: { i: 1 }, w: 3, dep: 4, wrong: "x", b: "ny" }] },
    lovlab: { rows: [{ kind: 0, name: "Loven § 1", doc: { i: 0 }, pro: "for", con: "mot", b: "ny tekst" }, { kind: 1, name: "Kan stå" }] },
    lover: { rows: [{ i: 0 }], actions: [{ id: "nyttar", rows: () => true }, { id: "gamle", rows: () => true, name: (L) => L.length + " gamle", fact: () => "f", read: "r", ask: "a" }] } },
  U = [], surf = (id) => S1[id], depName = String, nodeId = (r) => r.n;
%s
const R = impRows();
console.log(JSON.stringify(R.map((r) => ({ t: r.imp, n: r.name, step: r.step, kk: r.kk, deps: r.deps, docs: r.docs, svc: r.svc, ev: r.ev, forms: r.forms, err: r.err, sol: r.sol.length, k: r.spec.k, sign: !!r.sign }))));
"""


def _rows() -> list[dict]:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(FRAME % _file("forbedring.js"))
    assert done.returncode == 0, done.stderr[-900:]
    return json.loads(done.stdout)


def test_an_improvement_knows_what_it_touches():
    rows = _rows()
    assert [r["t"] for r in rows] == ["hendelse", "rydding", "rydding", "lab", "demo", "ide"] and [r["k"] for r in rows] == list(range(6))
    event, law, regulation, lab, demo, idea = rows
    assert event["deps"] == [5, 3] and event["docs"] == [0] and event["svc"] == [0] and event["err"] == [0] and event["sol"] == 1 and event["sign"]
    assert law["n"] == "Rett 2 feil i Loven" and law["ev"] == [0] and law["forms"] == [7] and law["svc"] == [0], "tidying of a law is tied to the event it governs"
    assert demo["ev"] == [0] and demo["sol"] == 1 and lab["docs"] == [0]
    assert regulation["n"] == "Rett feilen i Forskriften" and idea["n"] == "1 gamle", "what only happens on a day is no improvement"


def test_how_far_it_has_come_is_not_said_to_be_more_than_it_is():
    event, law, regulation, lab, demo, idea = _rows()
    assert [r["step"] for r in (idea, law, regulation, lab, event, demo)] == [0, 1, 2, 2, 3, 4], "a law with one error that lacks a new text is still a proposal"
    code = _file("forbedring.js")
    assert '["Prøvd og vedtatt", "Ingen ennå"]' in code and "step: 5" not in code
    assert "Kroner er ikke regnet ut. Ingen har målt" in code and not re.search(r"spar(er|t|e)\b|gevinst(en)? er", code)


def test_the_ways_in():
    event, law, _, _, _, idea = _rows()
    assert event["kk"] == [0, 1, 2, 3, 4] and law["kk"] == [0, 1, 2, 4] and idea["kk"] == [1], "a service a kommune gives makes it the kommune's matter too"
    code = _file("forbedring.js")
    assert "const way = A.dept ? null" in code and 'S.cf.Departementer = { in: [dep] }' in code
    assert "impOf(r)" in _file("detaljer.js"), "a law, a service or a form shows the improvements it is part of"


def test_forbedre_stands_in_the_switch_of_five_surfaces_and_holds_four_parts():
    """The owner's picture of 29 December 2026: "Forbedre" at the top level of Borgerreisen, Lovverk, Tjenester, Forvaltningen and Kommune, with errors, prototypes and Lovlab in it."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = _file("forbedring.js")
    home = code[code.index("const IMPS = ["): code.index("function impGo() {")]
    done = run_node("""
const store = {}, NAV = [["Tvillingen", ["tvillingen"]], ["Borgerreisen", ["borgerreisen"]], ["Lovverk", ["lover", "lovendringer", "forbedring", "feil", "prototyper", "lovlab"]], ["Tjenester", ["tjenester"]],
  ["Forvaltningen", ["departement"]], ["Kommune", ["kommune"]]];
""" + home + """
const at = () => NAV.filter((n) => n[1].includes("lovlab")).map((n) => [n[0], n[1].length]), out = [IMPS, IMPHOMES.every((h) => NAV.some((n) => n[0] === h)), at()];
impHome("Kommune"); out.push(at()); impHome(); out.push(at()); impHome("Borgerreisen"); out.push(at(), NAV[2][1]);
console.log(JSON.stringify(out));""")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [["forbedring", "feil", "prototyper", "lovlab"], True, [["Lovverk", 6]], [["Kommune", 5]], [["Kommune", 5]], [["Borgerreisen", 5]], ["lover", "lovendringer"]], \
        "the four parts belong to one surface at a time, the one the reader came from"
    switch = _file("flere-valg.js")
    assert '["Forbedre", "up"]' in switch and "IMPS.filter((id) => surf(id))" in switch
