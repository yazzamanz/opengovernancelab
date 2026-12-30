"""Min kommune on /tvilling/ (issue #1320): a national model shown as one kommune's cost, two counts of rules in January under nearly the same words,
and a table that said it had all we know without the state's grant."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node
from ogl_publish import serviceuse
from ogl_publish.steps import serviceuse as step
from ogl_publish.tvilling import kommuner
from ogl_publish.tvilling.common import Source

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _between(name: str, start: str, end: str) -> str:
    code = (SRC / name).read_text("utf-8")
    at = code.index(start)
    return code[at: code.index(end, at)]


def _run(script: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(script)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# --- the build says who gives each service

NOT_THE_KOMMUNES = {"upper_secondary": "fylkeskommune", "university": "stat", "hospital": "stat", "mental_health": "stat"}


def test_every_service_says_who_gives_it_and_four_are_not_the_kommunes():
    assert all(s["provider"] in serviceuse.PROVIDERS for s in serviceuse.SERVICES.values())
    assert {k: s["provider"] for k, s in serviceuse.SERVICES.items() if s["provider"] != "kommune"} == NOT_THE_KOMMUNES
    assert "provider" in [c.name for c in step.SERVICE_COST.columns]


def test_the_residents_by_age_carry_who_gives_each_service(tmp_path: Path):
    data = tmp_path / "data"
    data.mkdir()
    services = [{"service": k, "provider": s["provider"], "title": s["title"], "kroner_for_one": 1000, "many": s["many"], "what": s["what"], "links": [],
                 "ages": [{"age_from": 0, "age_to": None, "users": 10}]} for k, s in serviceuse.SERVICES.items()]
    (data / "service_use.json").write_text(json.dumps({"services": services}), "utf-8")
    out = kommuner.folk(Source(tmp_path), {"ages": {"from": 2026, "kommuner": {"4227": [[1] * 105]}}})
    assert {s["id"]: s["who"] for s in out["s"] if s["who"] != "kommune"} == NOT_THE_KOMMUNES


# --- the page: the model is said to be one, and the four are set apart

FOLK_S = [{"id": k, "who": s["provider"], "n": s["title"], "one": 1_000_000, "many": s["many"]} for k, s in serviceuse.SERVICES.items()]
STUBS = """
const FOLK = { s: %s }, nf = (n) => String(Math.round(n)), money = (n) => Math.round(n / 1e6) + " mill. kr", krn = (n) => Math.round(n) + " kr",
  add = (L, f = (x) => x) => L.reduce((n, x) => n + f(x), 0), pct = () => "som", penBy = () => [1], asShown = (t) => t;
""" % json.dumps(FOLK_S)
NOT_OWN = _between("folk.js", "const isKom = ", "function folkKpis()")
KPIS = _between("folk.js", "function folkKpis()", "const priceOf")


@pytest.mark.parametrize("code", ["4227", ""])
def test_the_first_figure_says_it_is_reckoned_and_that_the_kommune_does_not_pay_all(code: str):
    now = {"y": 2026, "kr": 782e6, "each": 1, "b": [], "layers": [0, 0, 1, 0, 5]}
    got = _run(STUBS + NOT_OWN + KPIS + """
const folkNow = () => ({ P: [NOW], first: NOW, now: NOW, code: CODE });
const NOW = %s, CODE = %s;
console.log(JSON.stringify([folkKpis()[0][1], notOwnSay()]));""" % (json.dumps(now), json.dumps(code)))
    line, say = got
    assert say == "Staten og fylket betaler videregående skole, universitet og høgskole, sykehus og psykisk helsevern for voksne."
    if code:
        assert line == "er beregnet kostnad for 11 tjenester i 2026. Kommunen betaler ikke alle"
    else:
        assert line == "koster 11 tjenester i 2026", "the whole country is no kommune"


CALC = (_between("flere-bilder.js", "const sayMark = ", "/* Which laws hold") + "const " + _between("flere-bilder.js", "  SHORT = {", "const factOf").strip().rstrip(";") + ";\n"
        + _between("flere-bilder.js", "function drawCalc()", "/* What one person"))


@pytest.mark.parametrize("code", ["4227", ""])
def test_regnestykket_for_a_kommune_says_it_is_reckoned_from_the_whole_country_and_marks_the_four(code: str):
    got = _run(STUBS + NOT_OWN + """
const said = [], labels = {}, A = { sim: 0 }, W = 1440, H = 800, C = { stage: 0, mute: 0, accent: 0 }, LAGS = [[0, 0, 0, 0, "a"]], hitsX = [];
const el = (t, o, ...k) => (t === "b" ? "<b>" + k.join("") + "</b>" : k.join(" ")), $ = () => ({ replaceChildren: (...k) => said.push(...k) }),
  kib = (t) => t, write = (t, x, y, o) => { if (typeof t === "string" && x < 400) labels[t] = o; }, tile2 = () => {}, dash = () => {}, toward = (k, v) => v,
  sums = () => [" mill.", (n) => String(Math.round(n / 1e6))], rgba = () => 0, folkWait = () => false, factOf = () => null;
const rows = FOLK.s.map((v) => ({ v, n: 10, by: [10] })), folkRows = () => rows,
  folkNow = () => ({ first: {}, now: { y: 2026 }, name: "Kvinesdal", code: CODE }), CODE = %s;
""" % json.dumps(code) + CALC + """
drawCalc();
console.log(JSON.stringify({ said, labels: Object.fromEntries(Object.entries(labels).map(([t, o]) => [t, !!o.soft])) }));""")
    head, labels = got["said"][0], got["labels"]
    if code:
        assert head == "<b>Kvinesdal, 2026: om lag 110 mill. kr, regnet ut fra tall for hele landet</b>"
        assert got["said"][1].startswith("Dette er ikke kommunens regnskap. Staten og fylket betaler videregående skole")
        assert {t for t, soft in labels.items() if soft} == {"Videregående (fylket)", "Høyere utdanning (staten)", "Sykehus (staten)", "Psykisk helsevern (staten)"}
        assert labels["Grunnskole"] is False, "the kommune's own services stand as before"
    else:
        assert head == "<b>Kvinesdal, 2026: 110 mill. kr</b>" and not any(t.endswith(")") for t in labels)
    assert "snitt i hele landet" in json.dumps(got["said"]), "the price of one is the country's too"


def test_hver_voksen_says_the_same_for_a_kommune():
    code = _between("flere-bilder.js", "function drawCross()", "/* Who needs it")
    assert '(kom ? "om lag " : "")' in code and "(kom ? ROUGH : \"\")" in code and "...notAcc(code)" in code and "snWho(q.v)" in code


# --- one count of the rules that change in January, for the desk and the fact

JAN = _between("kommune.js", "const soonOf = ", "/* The state's grant")
FACT = _between("samme-tid.js", "        fact: (L2) => {\n          const [a, b] = janSplit(", "        read: \"Nettsider")


def test_the_fact_says_what_it_counts_and_its_first_number_is_the_desks():
    # docs 0-3 rest on the kommune's services; 4-6 on none, 4 and 5 with a possible duty for kommuner; 7 changes later; 3 has no change at all
    got = _run("""
const NY = 100, nf = (n) => String(n), KOM = { duty: { 4: 2, 5: 1 } }, c = "4227",
  KMD = { t: [{}, {}] }, topic = (k) => ({ com: k ? [2, 0] : [0, 1, 2, 7] }),
  CB = new Map([[0, [110]], [1, [130]], [2, [90]], [4, [120]], [5, [125]], [6, [129]], [7, [400]]]), comeBy = () => CB;
""" + JAN.rstrip().rstrip(",;") + ";\nconst F = {" + FACT + "};\n" + """
const rows = [0, 1, 2, 4, 5, 6].map((di) => ({ di }));
console.log(JSON.stringify({ desk: janSplit(c)[0], fact: F.fact(rows) }));""")
    assert sorted(got["desk"]) == [0, 1, 2]
    assert got["fact"] == ("3 lover og forskrifter bak kommunale tjenester har vedtatte endringer. 3 til står ikke bak en kommunal tjeneste. "
                           "2 av dem kan ha plikter for kommuner.")
    desk = _between("kommune.js", "function deskDraw", "Penger fra staten")
    assert "jan = janSplit(c)[0]" in desk and "nyt = all.filter((d) => jan.includes(d))" in desk and '"Endres i januar (" + nf(nyt.length)' in desk


# --- the state's grant is a row of the table, with the desk's words

GRANT = _between("kommune.js", "const grantKr = ", "function placeRow")
ROWS = _between("samme-tid.js", "  /* The state's grant and its change: on the desk", "  const at = new Map(KOM.stid")
FINDER = _between("tilstand.js", "  wordsIn = (r) => {", "let found = []")
WORDS = (SRC.parents[1] / "portal" / "src" / "words.js").read_text("utf-8")


@pytest.mark.parametrize("q", ["rammetilskudd", "staten"])
def test_a_search_on_min_kommune_finds_the_grant_with_the_desks_value(q: str):
    got = _run("""
const nf = (n, d = 0) => n.toFixed(d), krn = (n) => n + " kr", ECON = "Økonomi og gjeld", DATA = { money: { years: [2026, 2027] } }, EN = false, asShown = (t) => t,
  servicesOf = () => [], lawWords = () => [], c = "4227", M = { g: [303000, 5570, 9000, "https://www.regjeringen.no/h-3"] }, R = [], row = (id, kind, name, o) => R.push({ id, kind, name, ...o });
""" + WORDS + GRANT + "{\n" + ROWS + "}\nconst " + FINDER.strip().rstrip(";") + ";\n" + """
console.log(JSON.stringify({ found: R.filter(finder(%s)), desk: [grantKr(M.g), grantChange(M.g)] }));""" % json.dumps(q))
    found, desk = got["found"], got["desk"]
    assert found and found[0]["kind"] == 0 and found[0]["here"] == desk[0] == "303 mill. kr", "kind 0 is «Tall»"
    assert any(r["here"] == desk[1] == "+5570000 kr" for r in found) or q == "staten"
    assert all(r["links"][1] == "https://www.regjeringen.no/h-3" for r in found), "the source goes with the row"
    desk_code = _between("kommune.js", "function deskDraw", "Egne regler og tjenester")
    assert "grantKr(g)" in desk_code and "grantChange(g)" in desk_code, "the desk writes the grant with the same words"


def test_the_table_no_longer_says_it_has_all_we_know():
    assert "Tabellen har alt vi vet" not in (SRC / "samme-tid.js").read_text("utf-8")
