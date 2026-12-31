"""Analyser on /tvilling/: a figure the source does not give is no value, never 0, and the line under a ranked figure stays on a phone's screen (issue #1556, parts A and E).

Each test of a missing figure is run on the page's own code and on a mutant that brings back «|| 0»; the mutant must fail."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish.tvilling.demands import _reports

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
VARS, FLATER, FIGUR, STROMMER, KRAV = ((SRC / n).read_text("utf-8") for n in ("analyse-variabler.js", "analyse-flater.js", "analyse-flater-figur.js", "strommer.js", "krav.js"))


def _node(code: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(code)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


# ---- Fault 1: Departement, «Hvem kan spare bedriftene for mest tid?» ----
def _ministry_hours(variables: str):
    """Ministry 0 has a form with 50 000 hours and one with none, ministry 1 only a form with none, and ministry 2 no form at all."""
    return _node("""
const nf = (v) => String(v), noV = (v) => v == null || v === "", num = (s) => Math.round(Date.parse(s) / 864e5), TODAY = num("2026-12-31");
const DATA = { docs: [] }, ORG = null, KOM = null, who = () => ({ a: new Set(), f: new Set() }), colH = () => null, depName = (d) => "D" + d;
const U = [{ id: "lover", rows: [], cols: [] }, { id: "skjemaer", rows: [{ dep: 0, hours: 50000 }, { dep: 0, hours: 0 }, { dep: 1, hours: 0 }, { dep: -1, hours: 9 }] }], surf = (id) => U.find((u) => u.id === id);
let A = { rows: [] };
""" + variables + """
console.log(JSON.stringify([0, 1, 2].map((dep) => FV["@deptimer"].v({ dep }))));""")


def test_a_ministry_no_form_is_matched_to_has_no_hours_and_not_0():
    assert _ministry_hours(VARS) == [50, None, None]


def test_the_mutant_that_brings_back_or_0_fails():
    code = VARS.replace(".get(r.dep)),", ".get(r.dep) || 0),", 1)
    assert code != VARS, "the mutant is made from the line it should change"
    assert _ministry_hours(code) != [50, None, None]


def test_the_figure_leaves_out_a_row_without_the_figure_and_counts_it():
    """The axis turns an empty value into none, the figure keeps only rows that have it, and the line names how many are left out."""
    assert "val: (r) => ((v) => (noV(v) ? null : k ? v / k : v))(c.v(r))" in FLATER
    assert "y.val(r) != null" in FLATER[FLATER.index("n.has = R.filter(") :][:200]
    assert '" er ikke med i figuren, fordi det ikke står noe om dette for dem."' in FLATER
    # and with no ministry at all that has it, the axis is not offered, so no figure of zeros is drawn
    assert "has = (c) => c && A.rows.some((r) => !noV(c.v(r)))" in FLATER


# ---- Fault 3: Skjemaer, «Hvilke skjemaer er både lange og vanlige?» ----
def _minutes_online(page: str):
    column = re.search(r'\{ h: "Minutter på nett".*\},\n', page)
    assert column, "the column is there"
    return _node("const nf = (v) => String(v), c = " + column.group(0).rstrip().rstrip(",") + ";\n"
                 "console.log(JSON.stringify([{ min: 12 }, { min: 0 }, { min: null }, {}].map(c.v)));")


def test_a_form_with_no_time_online_has_no_place_on_the_axis():
    assert _minutes_online(STROMMER) == [12, None, None, None]


def test_the_mutant_that_draws_it_at_0_fails():
    code = STROMMER.replace("v: (r) => +r.min || null,", "v: (r) => +r.min || 0,", 1)
    assert code != STROMMER
    assert _minutes_online(code) != [12, None, None, None]


# ---- Fault 2: Krav, «Hvilke rapporter tar mest tid?» ----
class _Duties:
    def __init__(self, rows):
        self.rows = rows

    def has(self, name):
        return name == "kor_duties.json"

    def read(self, name):
        return self.rows


# The four reports the issue names, with their minutes by hand in Brønnøysund's Kommunalt rapporteringsregister (belastningsestimat.manuell), and one sent electronically
REPORTS = [("Utvidet ordning for tilrettelagt transport", 0, 900), ("Skjema for offentlig kontroll – floghavre", 0, 600), ("Registreringsskjema ved funn av floghavre", 0, 120),
           ("Sivil transportberedskap – Dokumentasjon", 0, 100), ("Elektronisk", 45, 60), ("Uten tid", 0, 0)]


def _report_rows():
    return _reports(_Duties([{"title": t, "owner_name": "ETATEN", "times_per_year": 1.0, "minutes_electronic": e, "minutes_paper": p, "submissions_per_year": 357, "legal_bases": 1,
                              "purpose": None, "register_page": "https://example.org", "approved_on": None} for t, e, p in REPORTS]))


def test_the_build_gives_the_minutes_by_hand_last_in_each_report():
    assert [r[3] for r in _report_rows()] == [e for _, e, _ in REPORTS] and [r[9] for r in _report_rows()] == [p for _, _, p in REPORTS]


def test_a_report_with_no_electronic_time_gets_its_minutes_by_hand_and_says_so():
    take = re.search(r"min: (.+),\n\s+hand: (.+),\n", KRAV)
    assert take, "the row takes its minutes in one place"
    got = _node(f"const rows = {json.dumps(_report_rows())};\n"
                f"console.log(JSON.stringify(rows.map(([n, by, times, min, , bases, what, u, on, hand]) => [{take.group(1)}, {take.group(2)}])));")
    assert got == [[900, True], [600, True], [120, True], [100, True], [45, False], [None, False]]
    assert 'nf(r.min) + (r.hand ? " for hånd" : "")' in KRAV, "the window of a report says the time is by hand"
    assert '" av rapportene har registeret ingen tid for å sende elektronisk. For dem er tiden registerets anslag for å gjøre det for hånd."' in FLATER, "and so does the figure"


# ---- Fault 21: the line under ranked figures at 375 px ----
def _ranked_line(width: int, count: int = 40):
    """The texts under the bars of «rangf», drawn with a width measured as 7 px a letter, a little wider than the page's own font."""
    start = FIGUR.index("  rangf(n, w) {")
    body = FIGUR[start : FIGUR.index("  /* How many have a high", start)].rstrip().rstrip(",")
    return _node("""
const FMAX = 20, textW = (t) => 7 * String(t).length, nf = (v) => String(v), cutW = (t) => t, fv = (v) => String(v), cv = (k) => k;
const tx = (x, y, t, o = {}) => ({ x, y, t }), sv = (...a) => null, el = () => null, row2 = () => null, tipOn = () => ({}), fOpen = () => ({}), fToneW = () => null, fTone = () => ({}), barH = () => "";
const fTitle = () => "", fU = () => "", xAxis = () => null, FNONE = () => null, rowN = (r) => "Rad " + r.v;
const scaleOf = (V, a, b) => (v) => a + ((b - a) * v) / Math.max(...V);
const frame = (w, h, title, ...kids) => ({ w, h, kids: kids.flat(9).filter((k) => k && k.t) });
const D = { """ + body.strip() + """ };
const rows = Array.from({ length: """ + str(count) + """ }, (_, i) => ({ v: 1000 - i }));
const f = D.rangf({ ym: { val: (r) => r.v, how: "sum" }, has: rows, hi: [], pick: null }, """ + str(width) + """);
console.log(JSON.stringify({ w: f.w, h: f.h, lines: f.kids.filter((k) => /høyeste|tabellen/.test(k.t)).map((k) => [k.x, k.y, k.t, k.x + textW(k.t)]) }));""")


@pytest.mark.parametrize("width", [343, 1200])
def test_the_line_under_the_bars_stays_inside_the_figure(width):
    f = _ranked_line(width)
    assert f["lines"], "the line is there"
    assert all(right <= f["w"] for *_, right in f["lines"]), f["lines"]
    assert all(y <= f["h"] for _, y, *_ in f["lines"]), "and inside its height"
    assert " ".join(t for _, _, t, _ in f["lines"]) == "De 20 høyeste av 40. Alle er i tabellen under."


def test_on_a_wide_figure_the_line_stays_one_line_under_the_bars():
    assert len(_ranked_line(1200)["lines"]) == 1 and len(_ranked_line(343)["lines"]) == 2


def test_the_surface_rows_and_the_figure_notes_take_the_minutes_by_hand():
    """QA on PR 1561: run the whole way the analysis «Hvilke rapporter tar mest tid?» takes, from krav.json's rows through kravRows() to the figure's own notes."""
    rows = [*_report_rows(), ["Utvidet TT, live form", "ETATEN", 1.0, None, 1, 0, None, "https://example.org", "2026-02-02", 900]]
    head = KRAV[: KRAV.index("function kravSurface()")]
    care = FLATER[FLATER.index("function fCare(n) {") :]
    care = care[: care.index("\n}\n") + 3]
    got = _node("""
const say = (d) => String(d), num = (s) => 0, madeBy = () => [], OPUS = "", up1 = (s) => s[0].toUpperCase() + s.slice(1), lawN2 = (s) => s, hrefs = () => ["", ""];
const DATA = { docs: [] }, nf = (v) => String(v), fCount = (n) => n + " krav", S = {}, A = { id: "krav" }, store = {}, fHueW = () => null, fAi = () => false, lower1 = (s) => s, asShown = (s) => s;
""" + head + "\nKRAV = " + json.dumps({"d": [], "p": [], "c": [], "cs": [], "r": rows}) + ";\n" + care + """
const R = kravRows().filter((r) => r.kind === 4), y = { h: "Minutter per rapport", how: "med", val: (r) => r.min ?? null }, has = R.filter((r) => y.val(r) != null);
console.log(JSON.stringify({ min: R.map((r) => y.val(r)), lowest: Math.min(...has.map(y.val)), care: fCare({ R, has, ym: y, F: {}, x: "rad", cat: null }) }));""")
    assert got["min"] == [900, 600, 120, 100, 45, None, 900]
    assert got["lowest"] == 45, "no report stands at 0"
    assert "For 5 av rapportene har registeret ingen tid for å sende elektronisk. For dem er tiden registerets anslag for å gjøre det for hånd." in got["care"]
    assert "1 av 7 krav er ikke med i figuren, fordi det ikke står noe om dette for dem." in got["care"]
