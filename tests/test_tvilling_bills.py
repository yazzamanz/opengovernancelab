"""A bill in Forslag keeps the ministry the build tied it to, and each of its steps keeps its own name (issue #1313).

Both are run in Node on the page's own code. The rows are the two bills the testers saw, as data.json and six.json of the build of
29 December 2026 hold them: Prop. 34 L, on helligdagsfred, and Prop. 32 L, on arbeids- og velferdsforvaltningsloven.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
HOLY = "Endringer i lov om helligdager og helligdagsfred  (unntak for kinoforestillinger)"
NAV = "Endringer i arbeids- og velferdsforvaltningsloven (behandlingsansvar i arbeids- og velferdsforvaltningen)"
# six.json: [title, number, [code, day, step], may concern kommuner, link, state]
SIX_BILLS = [
    [HOLY, "Prop. 34 L (2026-2027)", [["FREMMET", "2026-12-11", "Lovforslag"], ["REFS", "2026-12-14", "Lovforslag"], ["SENDT", "2026-12-14", "Komitebehandling"],
                                      ["HOERFRIST", "2027-01-15", "Komitebehandling"], ["HOER", "2027-01-15", "Komitebehandling"]],
     False, "https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p=200585", "in_storting"],
    [NAV, "Prop. 32 L (2026–2027)", [["FREMMET", "2026-11-27", "Lovforslag"], ["REFS", "2026-12-01", "Lovforslag"], ["SENDT", "2026-12-01", "Komitebehandling"],
                                     ["HOERFRIST", "2026-12-16", "Komitebehandling"], ["HOER", "2026-12-16", "Komitebehandling"], ["AVGFRIST", "2027-02-09", "Komitebehandling"]],
     False, "https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p=200558", "in_storting"],
]
# data.json: the law [short title, kind, ministry, ...] and the bill [title, link, laws the build tied it to]
DOCS = [["Helligdagsfredloven", 0, 1, 2708, "1995-02-24-12"], ["Nav-loven", 0, 0, 4383, "2006-06-16-20"]]
DATA_BILLS = [[HOLY, "http://www.regjeringen.no/id/PRP202620270034000DDDEPIS", [0]], [NAV, "http://www.regjeringen.no/id/PRP202620270032000DDDEPIS", []]]
DEP = ["Arbeids- og inkluderings", "Barne- og familie"]


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    return code[code.index(start): code.index(end, code.index(start))]


def _run(body: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    grunn = _between("grunn.js", "const T0 = Date.UTC(", "// Stortinget's session begins")
    stortinget = _between("strommer.js", "const komiteSaid =", "  const stortinget = {").replace("const step =", "const step0 =", 1)
    bill_rows = _between("flater.js", "...DATA.bills.map((b, k) => ({", "  );\n  const LEV =").strip().removeprefix("...").rstrip(",")
    bills = _between("rader.js", "const BSTEP = {", "/* The picture of them")
    program = f"""
const EN = 0, asShown = (x) => x, DEP = {json.dumps(DEP)}, depName = (i) => (i < 0 ? "Uten departement" : DEP[i] + "departementet");
const DATA = {{ docs: {json.dumps(DOCS)}, bills: {json.dumps(DATA_BILLS)} }}, SIX = {{ bills: {json.dumps(SIX_BILLS)} }}, D = DATA.docs;
const laws0 = () => DATA.docs.map((_, i) => i), isAmend = () => false, lawN2 = (n) => n;
{grunn}
setToday("2026-12-30");
{stortinget}
const Z = {{ rows: bills, actions: [], kpis: () => [], facts: (r) => [] }},
  E = {{ rows: {bill_rows}, cols: [], kpis: () => [], facts: () => [], lists: () => [], src: "", actions: [], views: [] }},
  surf = (id) => (id === "stortinget" ? Z : E), S = {{ kinds: new Set() }}, QS = {{ lovendringer: [] }}, QI = {{ lovendringer: {{}} }},
  NAV = [["Lovverk", ["stortinget"]]], store = {{}}, hearingsToo = () => null;
{bills}
addBills();
{body}
"""
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def test_a_bill_keeps_the_law_and_the_ministry_the_build_tied_it_to():
    """Prop. 34 L names «lov om helligdager og helligdagsfred», which the page's own match on short titles does not find. The tie from the
    build gives Helligdagsfredloven and its ministry, so choosing Barne- og familiedepartementet shows the bill."""
    rows = _run('console.log(JSON.stringify(E.rows.map((r) => [r.name, r.base.map((i) => lawN2(DATA.docs[i][0])), r.dep >= 0 ? depName(r.dep) : null])));')
    assert rows == [[HOLY, ["Helligdagsfredloven"], "Barne- og familiedepartementet"], [NAV, [], None]]


def test_the_page_still_finds_a_law_by_its_short_title_when_the_build_gave_none():
    """The match on titles is an addition to the build's tie, never in place of it: «Nav-loven» in a title is found even with no tie."""
    global DATA_BILLS
    kept = DATA_BILLS
    DATA_BILLS = [kept[0], [NAV.replace("arbeids- og velferdsforvaltningsloven", "Nav-loven"), kept[1][1], []]]
    SIX_BILLS[1][0] = DATA_BILLS[1][0]
    try:
        rows = _run("console.log(JSON.stringify(E.rows.map((r) => [r.base, r.dep])));")
    finally:
        DATA_BILLS, SIX_BILLS[1][0] = kept, NAV
    assert rows == [[[0], 1], [[1], 0]]


def test_two_steps_on_one_day_keep_each_its_own_name():
    """Prop. 34 L has «REFS» and «SENDT» on 14 December, and «HOERFRIST» and «HOER» on 15 January. The window and the facts name each
    step by its own code, not by the first step with the same day."""
    window = (SRC / "vindu-innhold.js").read_text("utf-8")
    line = re.search(r'el\("h3", \{\}, say\(e\[1\]\)\), el\("p", \{\}, (.+?)\)\),\n', window)
    assert line, "the line of a step in the window of a bill"
    facts = _between("strommer.js", "    facts: (r) => [\n      [\"Fra\"", "    lists:").strip().removeprefix("facts: ").rstrip(",")
    said = _run(f"const facts = {facts}, o = Z.rows[0], r = o;\nZ.facts = facts;\n"
                f"console.log(JSON.stringify([o.ev.map((e) => {line[1]}), facts(o).filter((f) => !['Fra', 'Nummer', 'Komité'].includes(f[0]))]));")
    names = ["Lagt fram", "Referert i Stortinget", "Sendt til komité", "Frist for å bli hørt", "Høring i komiteen"]
    assert said[0] == names
    assert said[1] == [[n, d] for n, d in zip(names, ["11. desember 2026", "14. desember 2026", "14. desember 2026", "15. januar 2027", "15. januar 2027"], strict=True)]


def test_under_a_ministry_filter_the_table_says_how_many_bills_have_no_ministry():
    """Prop. 32 L has no ministry in the data of 29 December. With a ministry chosen the filter cannot show it, so the line under the table
    says how many bills are left out for that reason; with no ministry chosen, or none to count, the line is hidden.

    The page's own ``through`` decides which rows the other filters let through. Beside the two real bills stand three rows made for the
    test and never shown: a bill of ministry 0 (Arbeids- og inkluderingsdepartementet is 0, so it has a ministry), a row with no ministry that
    is not a bill, and a bill with no ministry of a kind the kind filter leaves out. None of the three may be counted."""
    told = _between("tabell.js", "function noDepBills() {", "const valW =")
    through = _between("tabell.js", "function through(r, skip) {", "/* Under a ministry filter")
    table = (SRC / "tabell.js").read_text("utf-8")
    shown = "\n".join(line for line in table.splitlines() if '$("nodep")' in line)
    assert shown.count("\n") == 1, "the two lines that fill the line under the table and hide it when it is empty"
    said = _run(f"""const A = E, whoOk = () => true, fltOk = () => true, nf = (n) => String(n), line = {{ textContent: "", hidden: true }}, $ = (id) => line;
{through}
{told}
E.rows.push({{ id: "t0", bill: {{}}, kind: 3, dep: 0 }}, {{ id: "t1", kind: 3, dep: -1 }}, {{ id: "t2", bill: {{}}, kind: 1, dep: -1 }});
Object.assign(S, {{ kinds: new Set([3]), cf: {{}}, city: "" }});
const out = [];
for (const dep of ["", "1", "0"]) {{
  S.dep = dep;
  {shown}
  out.push([dep, line.textContent, line.hidden, E.rows.filter((r) => through(r)).map((r) => r.id)]);
}}
E.rows = E.rows.filter((r) => r.dep >= 0);
S.dep = "1";
{shown}
out.push(["1, no bill without a ministry", line.textContent, line.hidden]);
console.log(JSON.stringify(out));""")
    one = "1 lovforslag har ikke noe departement i dataene, så de vises ikke når du velger departement. "
    assert said == [["", "", True, ["b0", "b1", "t0", "t1"]],
                    ["1", one, False, ["b0"]],
                    ["0", one, False, ["t0"]],
                    ["1, no bill without a ministry", "", True]]
    page = (SRC / "page.html").read_text("utf-8")
    assert '<p id="nodep" hidden></p>' in page
