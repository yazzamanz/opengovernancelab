"""Analyser on /tvilling/: titles and answers say only what the data shows, and a count that rests on AI says so in the sentence that makes the claim (issue #1556, part B: faults 4 to 12).

The page's own analyse-flater.js runs in node, with the few helpers it takes from other files stubbed."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FLATER, VARS = ((SRC / n).read_text("utf-8") for n in ("analyse-flater.js", "analyse-variabler.js"))
WORDS = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
STUBS = """const Y10 = 0, TODAY = 0, FNOCH = "Ingen endring i dataene", nf = (v) => String(Math.round(v)), add = (L) => L.reduce((a, b) => a + (+b || 0), 0), asShown = (x) => x,
  say = (x) => x, iso = (x) => x, lower1 = (s) => s[0].toLowerCase() + s.slice(1), listW = (L) => L.join(" og "), midOf = (V) => ({ q2: V[0] });
let A = { id: "feil", rows: [], kinds: [] }, S = { kinds: new Set() }, sel = null, DATA = { services: [] };
"""
AI = "Det som er talt, bygger på det KI har funnet eller sortert, og er ikke validert. "


def _says(surface: str, question: str | None, *, y=None, y_ki=False, cat="Departement", by=None, by_ki=False, cat_ki=False, rows=None, groups=(("A", 6), ("B", 4)), look=None):
    """The answer to a figure that counts rows by a category, as the page words it. With a question, the figure is the one the question asks for."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    rows = rows or [{"kind": 0}] * sum(v for _, v in groups)
    tail = f"""A.id = {json.dumps(surface)};
const F = ANAF[{json.dumps(surface)}], t = F.try.find((t) => t[0] === {json.dumps(question)}) || null;
const by = {json.dumps(by)} && {{ h: {json.dumps(by)}, name: {json.dumps(by)}, ki: {json.dumps(by_ki)}, val: (r) => r.b }};
const G = {json.dumps(list(groups))}.map(([k, v], i) => ({{ k, name: k, v, n: v, R: [], p: new Map([[{json.dumps(look)}, v - i]]) }}));
const n = {{ F, t, ym: {{ h: {json.dumps(y)}, ki: {json.dumps(y_ki)}, how: "n", unit: "", val: () => 1 }}, cat: {{ h: {json.dumps(cat)}, name: {json.dumps(cat)}, ki: {json.dumps(cat_ki)} }}, x: "", by, look: {json.dumps(look)},
  hue: {{ L: [], col: new Map() }}, G, has: {json.dumps(rows)}, R: {json.dumps(rows)}, all: {len(rows)}, sum: {len(rows)} }};
console.log(JSON.stringify(fSays(n)));"""
    done = run_node(STUBS + FLATER + "\n" + tail)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


# ---- Faults 5 to 11: the titles say what is measured ----
@pytest.mark.parametrize("old, new", [
    ("Hvilke regler er lengst siden noen så på?", "Hvilke regler ble sist endret for lengst siden?"),
    ("Hvilke skjemaer er det lenge siden noen så på?", "Hvilke skjemaer ble godkjent for lenge siden?"),
    ("Hvor er det uklart hvem man klager til?", "Hvor har vi ikke funnet hvem man klager til?"),
    ("Hvem henter ikke det staten vet fra før?", "Hvor sier registeret ikke noe om gjenbruk?"),
    ("Hvilke mulige feil kan ramme mest?", "Hvilke mulige feil står i regler som mye bygger på?"),
    ("Hva er klart til å rettes?", "Hvilke har et forslag til ny tekst fra KI?"),
    ("Hva gjør de med færrest feil annerledes?", "Er reglene i alle felt lest like grundig?"),
])
def test_a_title_says_what_is_measured_and_has_english(old, new):
    assert old not in FLATER and new in FLATER and new in WORDS


def test_the_words_of_a_part_say_what_the_source_gives():
    """Fault 7: «Ikke funnet» is not found in the rules behind the service. Fault 8: «Ingen oppgitt» is that the register says nothing."""
    assert '"Vet ikke" ? "Ikke funnet i reglene bak tjenesten" : "Funnet"' in VARS and 'look: "Ikke funnet i reglene bak tjenesten",' in FLATER
    assert '(+r.re ? "Ja" : "Ikke oppgitt i registeret")' in VARS and 'look: "Ikke oppgitt i registeret",' in FLATER
    assert '["Har ny tekst", "", "Forslag til ny tekst fra KI"]' in FLATER


# ---- Fault 4: Lovendringer ----
def test_the_answer_on_changes_by_year_says_what_keeps_the_early_years_low():
    says = _says("lovendringer", "Endres reglene oftere enn før?", y="n", cat="Dag")
    assert says[1].startswith("Årene kan ikke sammenlignes: av en forskrift kjenner vi bare den siste endringen, og endringer i regler som er opphevet siden, er ikke med.")
    assert "figuren viser ikke om reglene endres oftere enn før" in says[1]
    # the other questions on the surface do not get it
    assert not any(s.startswith("Årene kan ikke") for s in _says("lovendringer", "Hvem endrer mest?", y="n"))


# ---- Faults 5, 6, 8, 9 and 10: what is counted, and what it does not show ----
def test_the_rules_with_no_change_in_the_data_are_said_to_be_left_out():
    rows = [{"b": "Mer enn 10 år siden"}] * 7 + [{"b": "Ingen endring i dataene"}] * 3
    says = _says("lover", "Hvilke regler ble sist endret for lengst siden?", y="n", by="@alder", rows=rows, groups=(("A", 7),), look="Mer enn 10 år siden")
    assert says[1] == "3 regler har ingen endring i dataene, så vi vet ikke når de sist ble endret. De er ikke talt med her, men noen av dem kan ha stått urørt enda lenger."
    says = _says("lover", "Hvilke regler ble sist endret for lengst siden?", y="n", by="@alder", rows=rows[:7], groups=(("A", 7),), look="Mer enn 10 år siden")
    assert not any("ingen endring i dataene" in s for s in says), "with none, nothing is said"


@pytest.mark.parametrize("surface, question, y, by, words", [
    ("skjemaer", "Hvilke skjemaer ble godkjent for lenge siden?", "n", "@godkjent", "Den sier ikke om noen har sett på skjemaet siden."),
    ("skjemaer", "Hvor sier registeret ikke noe om gjenbruk?", "Timer i året", "@gjenbruk", "Det betyr ikke at etaten ikke gjør det."),
    ("tjenester", "Hvor har vi ikke funnet hvem man klager til?", "n", "@klage", "er det ikke sagt at det er uklart for den som klager."),
    ("feil", "Hvilke har et forslag til ny tekst fra KI?", "n", "Har ny tekst", "Teksten er KIs forslag. Ingen har sjekket at den er riktig."),
])
def test_the_answer_says_what_the_count_does_not_show(surface, question, y, by, words):
    says = _says(surface, question, y=y, by=by, look="x")
    assert words in says[1], says


def test_the_errors_ranked_by_what_builds_on_their_law_say_it_ranks_the_rules():
    """Fault 9: four sections of folketrygdloven share 196. The ranked figure has its own sentence."""
    t = re.search(r'\["Hvilke mulige feil står i regler som mye bygger på\?", "Bygger på regelen", "rad", \{(.*?)\}\]', FLATER, re.S)
    assert t and "ikke på paragrafen" in t.group(1) and "ikke hvilken feil som betyr mest" in t.group(1)
    assert '["Bygger på regelen", "med", "Hvor mye som bygger på loven eller forskriften feilen står i"]' in FLATER
    assert 'n.t = F.try.find((t) => t[1] === y.id && t[2] === xid && (t[3].by || "") === (hue?.id || ""))' in FLATER, "a ranked figure colours by pb, and is still the question's"


# ---- Fault 12 and rule 4: the sentence that makes a claim from AI's reading says so ----
def test_the_first_named_by_an_ai_reading_is_named_with_the_reading():
    """Krav: «Arbeids- og velferdsdirektoratet 429 av 647» stood bare, with the mark only under the figure."""
    rows = [{"kind": 1, "b": "Rundskrivet går lenger enn loven"}] * 10
    says = _says("krav", "Går rundskrivene lenger enn loven?", y="n", cat="Hvem ber om det", by="Hvor fast er kravet?", by_ki=True, rows=rows,
                 groups=(("Arbeids- og velferdsdirektoratet", 6), ("Helsedirektoratet", 4)), look="Rundskrivet går lenger enn loven")
    assert says[0].startswith("Etter KIs lesning, som ikke er validert, er Arbeids- og velferdsdirektoratet øverst for «Rundskrivet går lenger enn loven»: ")
    plain = _says("krav", None, y="n", cat="Hvem ber om det", by="Gjelder fra", rows=[{"kind": 4, "b": "x"}] * 10, groups=(("A", 6), ("B", 4)), look="x")
    assert plain[0].startswith("Øverst for «x» er A: "), "a part from a register, of rows from it, is said as before"


@pytest.mark.parametrize("surface, kw, ai", [
    ("feil", {}, True),  # every row is a possible error AI found
    ("forenkling", {}, True),
    ("krav", {"rows": [{"kind": 1}] * 10}, True),  # AI wrote the demands
    ("krav", {"rows": [{"kind": 4}] * 10}, False),  # the reports are the register's
    ("administrasjon", {"cat": "Gruppe"}, True),  # AI sorted the occupations into groups
    ("administrasjon", {"cat": "@sektor"}, False),
    ("tjenester", {"cat": "Hvem gir den"}, False),
    ("departement", {"cat": "Departement", "y": "@feilper", "y_ki": True}, True),  # possible errors per rule, as FV marks it
])
def test_a_count_that_rests_on_ai_says_so_in_its_first_sentence(surface, kw, ai):
    says = _says(surface, None, **{"y": "n", **kw})
    assert says[0].startswith(AI) == ai, says[0]


def test_a_colour_ai_has_read_says_so_in_the_legend():
    assert 'c.name + (fKi(n, [c]) ? " (KIs lesning, ikke validert)" : "") + ":"' in FLATER
    assert " (KIs lesning, ikke validert)" in WORDS and AI in WORDS


def test_kommunes_figures_share_the_legend_and_have_no_surface():
    """QA on #1570: on Kommune, n.F is undefined, and fKi threw «Cannot read properties of undefined (reading 'kiCols')» from the legend."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(STUBS + FLATER + """
const n = { fl: 0, has: [{}], R: [{}] };
console.log(JSON.stringify([fKi(n, [{ h: "Innbyggere" }]), fKi(n, [{ h: "Innbyggere" }], true), fKi(n, [{ h: "x", ki: 1 }]), fKi(n, [null])]));""")
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [False, False, True, False]
    assert "n.F?.kiCols?.includes(c.h)" in FLATER and "!!n.F?.kiRows" in FLATER
