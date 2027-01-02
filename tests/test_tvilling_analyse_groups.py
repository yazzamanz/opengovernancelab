"""Analyser on /tvilling/: groups that are one body are counted as one where the registers say so, the answer says where a split may change the order,
a question about the fewest is answered with the fewest, and a share says what it is a share of (issue #1556, part C: faults 13 to 16).

The page's own analyse-flater.js runs in node, with the few helpers it takes from other files stubbed."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FLATER, LOSNINGER = ((SRC / n).read_text("utf-8") for n in ("analyse-flater.js", "losninger.js"))
WORDS = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
STUBS = """const Y10 = 0, TODAY = 0, nf = (v) => String(Math.round(v)), add = (L) => L.reduce((a, b) => a + (+b || 0), 0), asShown = (x) => x, say = (x) => x, iso = (x) => x,
  lower1 = (s) => s[0].toLowerCase() + s.slice(1), listW = (L) => L.join(" og "), midOf = (V) => ({ q2: V[0] });
let A = { id: "tjenester", rows: [], kinds: [] }, S = { kinds: new Set() }, sel = null,
  DATA = { services: [["a", "Helse og omsorg", "kommune"], ["b", "Helse og sykdom", "stat"], ["c", "Barnehage", "kommune"], ["d", "Skatt", "stat"]] };
"""
SPLIT = "Statens og kommunenes tjenester har hver sin liste over områder"
AI = "Det som er talt, bygger på det KI har funnet eller sortert, og er ikke validert. "


def _node(tail: str, code: str = FLATER):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(STUBS + code + "\nconst g = (k, v) => ({ k, name: k, v, n: v, p: new Map(), R: [] });\n" + tail)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _says(groups, has: int, rows: int, surface="tjenester", cat="Område", few=False):
    """The answer and the line over a figure that counts rows by a category"""
    return _node(f"""A.id = {json.dumps(surface)};
const n = {{ F: ANAF[{json.dumps(surface)}], ym: {{ how: "n", unit: "" }}, cat: {{ h: {json.dumps(cat)}, name: "Område" }}, x: "", few: {json.dumps(few)},
  G: {json.dumps(groups)}.map(([k, v]) => g(k, v)), has: Array({has}).fill({{}}), R: Array({rows}).fill({{}}), all: {rows}, sum: {has} }};
console.log(JSON.stringify([fSays(n), fSub(n)]));""")


# ---- Fault 16: the percentages are of those in the figure ----
def test_a_share_says_it_is_of_those_in_the_figure_when_some_rows_cannot_be_placed():
    """Feil: «1 081 mulige feil», bars of 987, «71 prosent av alt». Fewer than a fifth were left out, so the line named none of them."""
    says, line = _says([["Ingen endring på vei", 698], ["Endring på vei", 289]], 987, 1081, surface="feil", cat="@kommer")
    # Feil counts possible errors AI found, so the answer opens by saying so (part B, rule 4)
    assert says[0] == AI + "Størst er «Ingen endring på vei»: 698, eller 71 prosent av de 987 i figuren. Så følger «Endring på vei» med 29 prosent."
    assert line == "1081 mulige feil. 987 er med i figuren, og prosentene er av dem. 94 kan ikke plasseres."


def test_where_every_row_is_in_the_figure_the_share_is_of_all_and_nothing_more_is_said():
    says, line = _says([["Ingen endring på vei", 698], ["Endring på vei", 383]], 1081, 1081, surface="feil", cat="@kommer")
    assert says[0].startswith(AI + "Størst er «Ingen endring på vei»: 698, eller 65 prosent av alt.")
    assert line == "1081 mulige feil."


def test_where_more_than_a_fifth_are_left_out_the_line_says_so_as_before():
    _, line = _says([["A", 50], ["B", 30]], 80, 200, surface="feil", cat="@kommer")
    assert line == "200 mulige feil. Bare 80 er med i figuren. Resten vet vi ikke nok om."


# ---- Fault 15: a question about the fewest ----
def test_the_question_about_few_solutions_is_marked_and_answered_with_the_fewest():
    assert re.search(r'\["Hvilke områder har få løsninger\?", "n", "Område", \{ ask: "prob", few: 1,', FLATER)
    says, _ = _says([["Kan brukes i mange tjenester", 840], ["Skole", 60], ["Avfall", 3], ["Brann", 1], ["Gravferd", 1]], 905, 905, surface="losninger", few=True)
    assert says[0] == "Færrest har «Gravferd» med 1, og «Brann» med 1."
    assert says[1] == "2 av 5 har bare én."
    assert says[2].startswith("Størst er «Kan brukes i mange tjenester»: 840")


def test_the_fewest_come_first_so_they_are_not_folded_into_others():
    """With many groups the figure keeps the first twenty and makes the rest one bar, «Andre»; for this question the first must be the smallest."""
    tail = """const cat = { h: "Område", val: (r) => r.a }, rows = [..."aaaaabbbc"].map((a) => ({ a }));
const n = { ym: { how: "n", val: () => 1 }, cat, has: rows, few: true };
const m = { ...n, few: false };
console.log(JSON.stringify([fGroups(n).map((g) => g.k), fGroups(m).map((g) => g.k)]));"""
    assert _node(tail) == [["c", "b", "a"], ["a", "b", "c"]]
    assert "n.few = !!F.try.find(" in FLATER


# ---- Fault 14: areas from two lists ----
def test_the_answer_says_the_order_may_change_where_the_areas_come_from_two_lists():
    """Tjenester: «Helse og omsorg» (the kommuner's list) and «Helse og sykdom» (the state's) are counted apart. No source says they are one, so they are not joined."""
    says, _ = _says([["Helse og omsorg", 60], ["Helse og sykdom", 39], ["Barnehage", 17]], 116, 116)
    assert says[1].startswith(SPLIT) and "Rekkefølgen kan bli en annen" in says[1]
    says, _ = _says([["Helse og omsorg", 60], ["Barnehage", 17]], 77, 77)
    assert not any(s.startswith(SPLIT) for s in says), "only the kommuner's list: nothing to say"
    says, _ = _says([["Helse og omsorg", 60], ["Skatt", 17]], 77, 77, surface="krav", cat="@tema")
    assert says[1].startswith(SPLIT)
    says, _ = _says([["Helse og omsorg", 60], ["Skatt", 17]], 77, 77, cat="Hvem gir den")
    assert not any(s.startswith(SPLIT) for s in says), "only a figure of the areas"


# ---- Fault 13: one body in two registers ----
def test_the_forms_of_arbeids_og_velferdsetaten_stand_under_nav_and_the_column_says_why():
    """Oppgaveregisteret and Altinn's resource register both give organisation number 889640782; nothing else is joined."""
    same = re.search(r"const SAMEBODY = (\{[^}]*\})", LOSNINGER)
    assert same and json.loads(same.group(1)) == {"Arbeids- og Velferdsetaten": "Nav"}
    assert "by: SAMEBODY[f.owner] || f.owner," in LOSNINGER
    assert '{ h: "Hvem står bak", tip: NAVN,' in LOSNINGER
    navn = re.search(r'NAVN =\s*"([^"]+)"', LOSNINGER).group(1)
    assert "889640782" in navn and "Oppgaveregisteret" in navn and "Altinns ressursregister" in navn and "Enhetsregisteret" in navn
    assert navn in WORDS


def test_every_new_text_has_english():
    for text in [" av alt i figuren", " i figuren", " er med i figuren, og prosentene er av dem. ", " kan ikke plasseres", "Færrest har «", " har bare én."]:
        assert text in WORDS, text
    split = re.search(r'"(Statens og kommunenes tjenester[^"]+)"', FLATER).group(1)
    assert split in WORDS


# ---- Noted on #1561: «10 000 000» past the right edge of the Skjemaer scatter at 375 px ----
def _axis(ticks, w=None):
    """[where each number stands, the number] for an axis from 4 to 363 px, on a log scale from 1 to 10 000 000"""
    figur = (SRC / "analyse-figur.js").read_text("utf-8")
    axis = re.search(r"\n  xAxis = (\(x, y0, y1, X, w\) => \{.*?\n  \}),", figur, re.S)
    roomy = re.search(r"\n  anaRoomy = (\(T, at, X\) => \{.*?\n  \}),", figur, re.S)
    assert axis and roomy, "the x axis takes the figure's width"
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(f"""const textW = (t) => t.length * 7, axN = (t) => String(t), sv = () => null, tx = (x, y, t) => [x, t], clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const anaRoomy = {roomy.group(1)}, xAxis = {axis.group(1)};
const x = Object.assign((t) => 4 + (Math.log10(Math.max(t, 1)) / 7) * 359, {{ ticks: {json.dumps(ticks)} }});
console.log(JSON.stringify(xAxis(x, 0, 10, {{}}, {json.dumps(w)})[1]));""")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_a_number_at_either_end_of_the_x_axis_stays_inside_the_figure_and_clear_of_the_one_beside_it():
    ticks = [1, 10, 100, 1000, 10000, 100000, 10000000]
    before = _axis(ticks)
    assert before[-1][0] + len("10000000") * 7 / 2 > 375, "without the width the last runs past the edge"
    shown = _axis(ticks, 375)
    for at, label in shown:
        assert at - len(label) * 7 / 2 >= 0 and at + len(label) * 7 / 2 <= 375, (at, label)
    for (a, la), (b, lb) in zip(shown, shown[1:]):
        assert a + len(la) * 7 / 2 < b - len(lb) * 7 / 2, (la, lb)
    assert [l for _, l in shown][:4] == ["1", "10", "100", "1000"] and dict((l, a) for a, l in shown)["100"] == dict((l, a) for a, l in before)["100"]
    flater = (SRC / "analyse-flater-figur.js").read_text("utf-8")
    assert flater.count("xAxis(") == flater.count(", w),") >= 4 and "xAxis(x, 26, h - 44, X, w)," in flater
