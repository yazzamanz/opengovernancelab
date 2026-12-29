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
  evFlow = () => ({ K: [0], law: [0], err: [0] }), burden = () => ({ forms: 4, co: 1, again: 3, twice: 2, sum: 8 }), evN = () => 10, fixAt = () => ["Riktig pris", "Slik"],
  RG = { svc: new Map([[0, [0]]]), form: new Map([[0, [7]]]) },
  S1 = { tjenester: { rows: [{ dep: 5, base: [0] }, { dep: 6, base: [1] }] }, tvillingen: { rows: [{ size: 30 }, { size: 1 }] },
    losninger: { rows: [{ sol: { ref: "liv", v: 0 }, base2: [0] }, { sol: { ref: "demo", v: "d" }, base2: [0] }] },
    feil: { rows: [{ doc: { i: 0 }, w: 2, dep: 3, wrong: "galt", fix: "rett", b: "ny" }, { doc: { i: 0 }, w: 1, dep: 3, wrong: "verst", fix: "rett" }, { doc: { i: 1 }, w: 3, dep: 4, wrong: "x", b: "ny" }] },
    lovlab: { rows: [{ kind: 0, name: "Loven § 1", doc: { i: 0 }, pro: "for", con: "mot", b: "ny tekst" }, { kind: 1, name: "Kan stå" }] },
    lover: { rows: [{ i: 0 }], actions: [{ id: "nyttar", rows: () => true }, { id: "gamle", rows: () => true, name: (L) => L.length + " gamle", fact: () => "f", read: "r", ask: "a" }] } },
  store = {}, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), formMin = () => 30, asks = () => ({ how: "s" }), times = (n, a, b) => n + " " + (n === 1 ? a : b),
  specOf = () => null, SOURCE = {}, lawUrl = String,
  U = [], surf = (id) => S1[id], depName = String, nodeId = (r) => r.n;
%s
const some = (n) => Array.from({ length: n }, (_, i) => ({ name: "n" + i, base: [0], doc: {} }));
const R = impRows();
S1.forbedring = { rows: R };
console.log(JSON.stringify(%s));
"""


WAY = _file("senere.js")[_file("senere.js").index("const IMPWAY = "):]   # what stands on the page before the part has come


def _case(what: str, own: str = "[]"):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node((FRAME % (WAY + _file("forbedring.js") + _file("forbedring-sak.js"), what)).replace("store = {}", "store = { own: " + own + " }"))
    assert done.returncode == 0, done.stderr[-900:]
    return json.loads(done.stdout)


def _rows() -> list[dict]:
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(FRAME % (WAY + _file("forbedring.js") + _file("forbedring-sak.js"), "R.map((r) => ({ t: r.imp, n: r.name, step: r.step, kk: r.kk, deps: r.deps, docs: r.docs, svc: r.svc, ev: r.ev, forms: r.forms, err: r.err, sol: r.sol.length, k: r.spec.k, sign: !!r.sign }))"))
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
    code = _file("senere.js")
    assert "const way = A.dept ? null" in code and 'S.cf.Departementer = { in: [dep] }' in code
    assert "impOf(r)" in _file("detaljer.js"), "a law, a service or a form shows the improvements it is part of"


def test_forbedre_stands_in_the_switch_of_five_surfaces_and_holds_four_parts():
    """The owner's picture of 29 December 2026: "Forbedre" at the top level of Borgerreisen, Lovverk, Tjenester, Forvaltningen and Kommune, with errors, prototypes and Lovlab in it."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = _file("senere.js")
    home = code[code.index("const IMPWAY = {"): code.index("function impGo() {")]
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
    assert '["Forbedre", "up"]' in switch and "has = hasJourney()" in switch, "it stands there before the part that draws it has come"


OWN = '[{ id: "deg 1", name: "Slipp å sende inn", wrong: "Vi sender det samme", fix: "Hent det selv", about: "A" }]'


def test_the_weight_is_made_of_four_counts_and_can_be_followed():
    """The owner on 29 December 2026: rank the improvements on impact, in hours, overhead and the errors that stay when nobody acts."""
    rows = _case("R.map((r) => ({ t: r.imp, w: r.w, place: r.place, parts: r.parts, hours: r.hours, over: r.over, key: r.key }))")
    assert _case("Object.values(WEIGH).reduce((n, w) => n + w[0], 0)") == 100
    assert sorted(r["place"] for r in rows) == list(range(1, 7)) and len({r["key"] for r in rows}) == 6
    assert [r["w"] for r in sorted(rows, key=lambda r: r["place"])] == sorted((r["w"] for r in rows), reverse=True)
    assert all(r["w"] == int(sum(r["parts"].values()) + 0.5) for r in rows)
    event = rows[0]
    assert (event["hours"], event["over"]) == (20, 60), "ten people, four forms of thirty minutes; and six turns each of coordination, repeating and checking"
    assert rows[1]["parts"]["feil"] == 3 + 8 and rows[1]["hours"] == 0, "the hours of a form are not claimed for tidying a law"


def test_every_improvement_has_more_than_one_way_each_with_for_and_against():
    for ways in _case("R.map((r) => waysOf(r))", OWN):
        assert len(ways) >= 2 and all(w["pro"] and w["con"] for w in ways)
        assert sum(bool(w.get("best")) for w in ways) <= 1 and ways[-1]["t"] == "La det være som i dag", "to do nothing is a way too, and is never what AI begins with"
        assert not ways[-1].get("best")


def test_the_table_of_a_case_holds_all_it_touches_and_nothing_else():
    got = _case("(S1.borgerreisen = { rows: some(1).map((r) => ({ ...r, e: LIV[0] })) }, S1.skjemaer = { rows: some(8) }, S1.departement = { rows: some(8).map((r, dep) => ({ ...r, dep })) }, "
                "R).map((r) => [caseRows(r).length, Object.keys(CASEK).reduce((n, g) => n + impRow[g](r).length, 0)])")
    assert all(a == b for a, b in got) and got[0][0] > 3


def test_ones_own_proposal_stands_among_the_others_and_is_not_said_to_be_ais():
    own = _case('R.filter((r) => r.imp === "folk").map((r) => [r.name, r.svc, r.docs, r.step, !!r.ai, howsOf(r), howsOf(R[0])])', OWN)
    assert len(own) == 1 and own[0][:5] == ["Slipp å sende inn", [0], [0], 0, False]
    assert own[0][5].startswith("Du har skrevet forslaget selv.") and not own[0][6].startswith("Du")
    code = _file("forbedring-sak.js")
    assert 'laget_av_ki: r.imp !== "folk"' in code and "store.own" in code and "fetch(" not in code, "it stays in the browser until the person sends it through the form"
    assert "Ikke skriv om enkeltpersoner." in code


def test_the_workbench_comes_when_it_is_asked_for_and_a_fault_can_be_tried_again():
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = _file("senere.js")
    gate = code[code.index("let IMPROVE = false"): code.index("const isImp = ")]
    done = run_node("""
let A = {}, asked = [], fail = true; const U = [], surf = (id) => U.find((u) => u.id === id), open = () => 0, journey = async () => asked.push("journey"),
  fetchPart = async (n) => { asked.push(n); if (fail) throw n; }, impSurface = () => ({ id: "forbedring" }), protoSurface = () => ({ id: "prototyper" }), impReady = async () => 0, caseReady = async (h) => h === "sak-a";
""" + gate + """
(async () => {
  const out = [await impGate("forbedring"), U.length, IMPROVE]; fail = false;
  out.push(await impGate("forbedring"), U.length, await impGate("sak-a"), await impGate("sak-gone"), U.length, asked.length);
  console.log(JSON.stringify(out));
})();""")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [False, 0, False, True, 2, True, False, 2, 4], "asked for once, twice only after a fault"
