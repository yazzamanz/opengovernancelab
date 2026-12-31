"""Analyser under Kommune: which chart suits two axes, what is worked out from the numbers, and what a link and a file carry."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from ogl_ontology.groups.topics import load_figures
from ogl_publish import english
from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = {name: (SRC / name).read_text("utf-8") for name in ("analyse-regne.js", "analyse.js", "analyse-figur.js", "analyse-variabler.js", "analyse-flater.js", "analyse-kommune.js", "sporsmal.js", "tilstand.js", "pyramide.js", "olje.js", "samme-tid.js")}


def _js(expression: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node("const clamp = (v, a, b) => Math.min(b, Math.max(a, v));\n" + CODE["analyse-regne.js"] + f"\nconsole.log(JSON.stringify({expression}));")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.parametrize("axes, best", [
    ('{x: "tall", years: 5, n: 357}', "punkt"),
    ('{x: "tid", years: 5, n: 357}', "linje"),
    ('{x: "fylke", years: 5, n: 357}', "stolper"),
    ('{x: "str", years: 1, n: 357, date: true}', "prikker"),   # a year has no length to draw as a bar
    ('{x: "rad", years: 5, n: 357}', "fordeling"),
    ('{x: "rad", years: 5, n: 12}', "rang"),
    ('{x: "rad", years: 1, n: 226, unsure: true}', "rang"),   # the span of the source is drawn at the end of each bar
    ('{x: "tid", years: 25, n: 357, mix: true}', "areal"),
    ('{x: "rad", years: 1, n: 357, mix: true, money: true}', "kake"),
    ('{x: "fylke", years: 1, n: 357, mix: true}', "stabel"),
    ('{x: "sted", years: 1, n: 357}', "kart"),
])
def test_the_axes_choose_the_chart(axes, best):
    assert _js(f"figsFor({axes})[0]") == best


def test_the_steps_from_the_average_need_a_kommune_and_money():
    assert "trapp" in _js('figsFor({x: "rad", mix: true, money: true, one: true, years: 1, n: 357})')
    assert "trapp" not in _js('figsFor({x: "rad", mix: true, money: true, years: 1, n: 357})')


def test_every_chart_that_can_be_chosen_is_named_and_drawn():
    can = set(_js('["tall","tid","fylke","str","rad"].flatMap((x) => [0, 1].flatMap((mix) => [0, 1].flatMap((date) => [1, 5].flatMap((years) => figsFor({x, mix, date, years, n: 357, money: 1, one: 1})))))'))
    assert can <= set(_js("Object.keys(ANAFIG)"))
    assert all(re.search(rf"^  {name}\(n", CODE["analyse-figur.js"], re.M) for name in can)


def test_the_line_ahead_widens_and_needs_four_years():
    assert _js("ahead5([[2021, 1], [2022, 2], [2023, 3]])") == []
    exact = _js("ahead5([[2021, 1], [2022, 2], [2023, 3], [2024, 4]])")
    assert [round(p["v"], 6) for p in exact] == [5, 6, 7, 8, 9] and all(abs(p["hi"] - p["lo"]) < 1e-6 for p in exact)
    noisy = _js("ahead5([[1, 10], [2, 12], [3, 9], [4, 13], [5, 11]])")
    widths = [p["hi"] - p["lo"] for p in noisy]
    assert widths == sorted(widths) and widths[0] > 0
    # by hand: slope 0.3, the residuals' standard deviation 1.7416, t for 80 % and 3 degrees of freedom 1.638
    assert noisy[0]["v"] == pytest.approx(11.9) and widths[0] / 2 == pytest.approx(1.638 * 1.7416 * (1 + 1 / 5 + 9 / 10) ** 0.5, rel=1e-3)
    assert min(p["lo"] for p in _js("ahead5([[1, 3], [2, 2], [3, 1], [4, 0]], 5, 0)")) == 0, "a share does not go under nought"


def test_the_span_ahead_is_eight_of_ten_also_over_more_years_than_the_table_has():
    # Student's t for 80 and 95 per cent, from a printed table; the page has the first ten and works out the rest, within 1.5 per cent
    for n, t80, t95 in ((12, 1.372, 2.228), (13, 1.363, 2.201), (15, 1.350, 2.160), (32, 1.310, 2.042)):
        xs = range(2001, 2001 + n)
        points = [[x, 10 + 0.5 * (x - 2001) + (1.5 if x % 3 == 0 else -0.5)] for x in xs]
        mx, my = sum(xs) / n, sum(y for _, y in points) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        b = sum((x - mx) * (y - my) for x, y in points) / sxx
        sd = (sum((y - my - b * (x - mx)) ** 2 for x, y in points) / (n - 2)) ** 0.5
        x = xs[-1] + 5
        far = (x - mx) ** 2 / sxx
        last = _js(f"ahead5({points})")[-1]
        assert last["x"] == x and abs(last["v"] - (my + b * (x - mx))) < 1e-6
        assert abs((last["hi"] - last["lo"]) / 2 / (sd * (1 + 1 / n + far) ** 0.5) / t80 - 1) < 0.015, n
        line = _js(f"lineFit({points}).line({x})")
        assert abs(line / (sd * (1 / n + far) ** 0.5) / t95 - 1) < 0.015, n



def test_the_connection_is_counted_by_order_and_ties_share_a_place():
    assert _js("rankCorr([[1, 1], [2, 4], [3, 9], [4, 1000]])") == pytest.approx(1)
    assert _js("rankCorr([[1, 9], [2, 5], [3, 1]])") == pytest.approx(-1)
    assert _js("rankCorr([[1, 1], [1, 2], [2, 3], [3, 4]])") == pytest.approx(0.9487, abs=1e-3)
    assert _js("rankCorr([[1, 1], [2, 1], [3, 1]])") is None


def test_the_middle_and_the_middle_half():
    mid = _js("midOf([4, 1, null, 3, 2, 5])")
    assert (mid["n"], mid["q1"], mid["q2"], mid["q3"]) == (5, 2, 3, 4)
    assert sum(b["n"] for b in _js("binsOf([0, 1, 2, 2, 9.5, 10], 5)")) == 6


def test_the_span_of_the_source_is_read_from_its_own_words_and_a_near_year_is_found():
    assert _js('[spanOf("mellom −10 og 30 cm"), spanOf("ukjent"), nearY(["2021", "2025"], "2050"), nearY(["2021", "2025"], "2021")]') == [[-10, 30], None, "2025", "2021"]


def test_the_file_opens_in_a_norwegian_excel_and_holds_no_formula():
    text = _js('csvOf([["Navn", "Tall"], ["Ås; \\"by\\"", 1234.5], ["=SUM(A1)", -2], [null, null]])')
    assert text == '\ufeffNavn;Tall\r\n"Ås; ""by""";1234,5\r\n\'=SUM(A1);-2\r\n;'


def test_a_link_carries_the_axes_the_chart_the_year_and_who_stands_out():
    state, view = CODE["tilstand.js"], CODE["pyramide.js"]
    assert "x: S.x, by: S.by, fig: S.fig, xy: S.xy, hl: S.hl" in state and "anaRecall(s, k)" in state
    assert "o.s.hl = L;" in view and "o.s.th = qOf().id;" in view
    assert "share(viewNow(), anaTitle(), anaWords(), null)" in view and "share(viewNow(), anaTitle(), anaWords(), null)" in CODE["analyse.js"]


def test_the_themes_stand_on_axes_that_are_there():
    themes = CODE["sporsmal.js"].split("  kommune: [\n")[1].split("  tjenester: [\n")[0]
    assert re.findall(r'^      id: "(\w+)"', themes, re.M) == ["befolkning", "okonomi", "tjenester", "verdiskaping", "regler", "klima"]
    words = set(_js("ANAX.map((a) => a[0])"))
    known = CODE["analyse.js"] + CODE["analyse-kommune.js"] + CODE["olje.js"] + (SRC / "kart-tall.js").read_text("utf-8")
    figures = {"fig-" + f.id for f in load_figures()} | {"fig-gebyr"}
    made = {"siden-" + i for i in re.findall(r'"([\w-]+)"', re.search(r"KSINCE = \[(.*?)\]", known)[1])}
    tries = re.findall(r'^        \["[^"]+\?", "([\w-]+)", "([\w-]+)", \{ (.+) \}\],', themes, re.M)
    assert len(tries) == 48 == themes.count("ask: ")
    for y, x, more in tries:
        by = re.search(r'by: "#?([\w-]+)"', more)
        assert set(re.findall(r"(\w+): (?=[\"1])", more)) <= {"ask", "by", "c", "t", "xt", "next"}, more
        for axis in {y, x, *([by[1]] if by else [])} - words:
            assert axis in figures | made or not axis.startswith(("fig-", "siden-")) and f'"{axis}"' in known, axis


def test_every_theme_of_kommune_asks_about_now_ahead_problems_and_what_to_take_first():
    themes = CODE["sporsmal.js"].split("  kommune: [\n")[1].split("  tjenester: [\n")[0]
    for theme in themes.split("      tries: [\n")[1:]:
        assert set(re.findall(r'ask: "(\w+)"', theme)) == {"na", "fram", "prob", "valg"}


def _kommune(expression: str):
    """Forty kommuner with a figure each way, the first the largest."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node("""
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), nf = (v, d = 0) => v.toFixed(d), add = (L) => L.reduce((a, b) => a + b, 0), asShown = (t) => t, ROBEKIS = "", rbOn = () => "", rbFrom = () => "", ANA = {};
const Y5 = ["2021", "2025"], R = Array.from({ length: 40 }, (_, i) => ({ code: String(1100 + i), name: "K" + i, people: 90000 - i * 1000, level: "k" }));
const m = { a: {}, b: {}, "fig-sykehjem": {}, people: {} }, age = {};
R.forEach((r, i) => { m.a[r.code] = { 2021: i, 2025: i + 2 }; m.b[r.code] = { 2025: i }; m["fig-sykehjem"][r.code] = { 2025: 10 }; m.people[r.code] = { 2040: i - 20 }; age["k" + r.code] = { 2026: [200, 600, 150, 50], 2040: [150, 540, 200, 100] }; });
const DATA = { kom: { rows: R.map((r) => [r.code]), m, age } }, KS = { meas: [{ id: "innb", years: ["2026", "2040"], src: ["SSB", "u"] }, { id: "fig-sykehjem", name: "80+ på institusjon", years: ["2025"], src: ["SSB", "v"] }, { id: "free_reserve", name: "Sparepenger", years: Y5, unit: "%", dec: 1, src: ["SSB", "w"] }] };
m.free_reserve = m.a;
const measOf = (id) => KS.meas.find((x) => x.id === id), shortN = (x) => x.short || x.name, lower1 = (s) => s.toLowerCase(), aval = (r, x, y) => m[x.id]?.[r.code]?.[y] ?? null, qOf = () => ({}), projected = () => false, listW = (L) => L.join(" og ");
""" + CODE["analyse-regne.js"] + CODE["analyse-kommune.js"] + f"\nconsole.log(JSON.stringify({expression}));")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_more_places_for_the_old_are_the_share_of_today_times_how_many_more_there_are():
    # 10 per cent of 50 more, for each thousand of the 1 000 who live there today
    assert _kommune('(kMeas(), [m.plass["1100"]["2040"], m.d80["1100"]["2040"], m.d18["1100"]["2040"], m.dwork["1100"]["2040"], m.plass["1100"]["2026"]])') == [5, 100, -25, -10, 0]


def test_places_and_help_at_home_are_said_to_be_our_own_sum_and_no_projection():
    code = CODE["analyse-kommune.js"]
    start = code.index('["plass", "fig-sykehjem"')
    said = re.search(r'note: "([^\n]*?), src:', code[start:]).group(1)
    assert said.startswith("Regnet ut av siden: ") and "Det er ikke en prognose." in said


def test_the_change_since_the_first_year_is_the_last_minus_the_first():
    assert _kommune('(kMeas(), kYears(), [m["siden-free_reserve"]["1105"], measOf("siden-free_reserve").unit, measOf("siden-free_reserve").name])') == [{"2025": 2}, "prosentpoeng", "Endring i sparepenger fra 2021 til 2025"]


def test_the_kommuner_are_divided_by_where_their_number_of_people_is_going():
    assert _kommune('[0, 18, 22, 23].map((i) => KDIV.vekst.val(R[i]))') == ["Blir færre", "Omtrent som nå", "Omtrent som nå", "Blir flere"]
    parts = _kommune("KPART.flatMap((p) => p[1])")
    assert len(parts) == len(set(parts)) == 15, "each county is in one part of the country"


def test_the_corner_of_a_question_counts_those_that_have_both():
    code = 'kTries = () => [["?", "a", "b", { c: "ll" }]], kIs = () => true;'
    source = re.sub(r"  kTries = [^\n]+\n  kIs = [^\n]+\n", "  " + code + "\n", CODE["analyse-kommune.js"])
    assert code in source
    was, CODE["analyse-kommune.js"] = CODE["analyse-kommune.js"], source
    try:
        n = '{ x: "tall", fig: "punkt", X: { id: "b", name: "B" }, Y: { id: "a", name: "A" }, own: R[2] }'
        got = _kommune(f"((c) => [c.R.length, c.t])((globalThis.pairs = () => R.map((r, i) => [i, i, r]), kCorner({n})))")
    finally:
        CODE["analyse-kommune.js"] = was
    assert got[0] == 10
    assert got[1] == "10 kommuner er både i den fjerdedelen med lavest tall for b og i den fjerdedelen med lavest tall for a. De tre største av dem er K0 og K1 og K2. K2 er en av dem."


def test_the_part_is_called_analyser_in_both_languages():
    assert 'kommune: ["Analyser", "chart"]' in CODE["samme-tid.js"] and '["Sammenlign", "swarm"' not in CODE["olje.js"]
    assert english.read(SRC.parent)["text"]["Analyser"] == "Analyses"


def test_what_the_page_reckons_is_not_called_the_words_of_the_source():
    assert "Den stiplede linjen er vår egen utregning, ikke en prognose fra SSB." in CODE["analyse.js"]
    assert "Den er ikke en feilmargin." in CODE["analyse.js"]
    # what must be seen without unfolding anything stands in the text or by the colours
    assert "mellom de to tallene, men figuren viser ikke årsaken" in CODE["analyse.js"]
    assert "mellom de to tallene, men figuren viser ikke årsaken" in CODE["analyse-flater.js"]
    assert "Vår framskriving: åtte av ti utfall ventes i feltet" in CODE["analyse-figur.js"]
    assert '" ", el("span", { class: "soft" }, "Regnet ut av siden.")' in CODE["analyse.js"]


def test_the_figure_has_the_room_and_one_button_holds_all_that_can_be_taken_along():
    draw = CODE["analyse.js"].split("function anaDraw()", 1)[1].split("function anaTake()", 1)[0]
    assert "anaTake()," in draw and 'class: "btn"' not in draw, "no button of its own beside the one"
    take = CODE["analyse.js"].split("function anaTake()", 1)[1].split("function anaWordsIn", 1)[0]
    assert all(w in take for w in ("share(viewNow()", "anaCsv", "anaPic", "print()"))
    assert "I små kommuner kan" not in CODE["analyse.js"], "the owner took this warning out on 31 December 2026"


# ---- The other work surfaces: laws, changes, forms, demands and the rest ----
FLATER = {name: (SRC / name).read_text("utf-8") for name in ("analyse-flater.js", "analyse-flater-figur.js")}


@pytest.mark.parametrize("axes, best", [
    ('{x: "cat", how: "n", g: 3, n: 700}', "kakef"),              # few parts of a whole
    ('{x: "cat", how: "n", g: 19, n: 6000}', "stolpef"),
    ('{x: "cat", how: "n", g: 3, n: 700, by: true}', "stolpef"),
    ('{x: "cat", how: "med", g: 7, n: 40}', "prikkf"),            # the middle one hides how far apart they are, so each is shown
    ('{x: "tid", how: "n", g: 10, n: 7000, by: true}', "soyler"),
    ('{x: "tid", how: "med", g: 10, n: 7000}', "linjef"),
    ('{x: "tall", how: "sum", g: 0, n: 16}', "punktf"),
    ('{x: "rad", how: "sum", g: 0, n: 16}', "rangf"),
])
def test_the_axes_of_a_surface_choose_the_chart(axes, best):
    assert _js(f"fFigs({axes})[0]") == best


def test_numbers_below_zero_or_a_middle_value_are_never_parts_of_a_whole():
    for q in ('{x: "cat", how: "sum", g: 3, n: 9, neg: true}', '{x: "cat", how: "med", g: 3, n: 9}', '{x: "cat", how: "sum", g: 3, n: 9, neg: true, by: true}'):
        assert not {"kakef", "delt", "rute"} & set(_js(f"fFigs({q})"))


def test_every_chart_of_a_surface_is_named_and_drawn():
    can = set(_js('["cat","tid","maned","tall","rad"].flatMap((x) => ["n","sum","med"].flatMap((how) => [false, true].flatMap((by) => [1, 4, 6, 20].flatMap((g) => fFigs({x, how, by, g, n: 50})))))'))
    assert can == set(_js("Object.keys(ANAFFIG)"))
    assert all(re.search(rf"^  {name}(\(n|:)", FLATER["analyse-flater-figur.js"], re.M) for name in can)


def test_a_scale_by_tens_is_only_for_numbers_that_need_it():
    assert _js("steep([1, 2, 3, 4, 5, 6, 7, 8, 9])") is False
    assert _js("steep([1, 2, 3, 4, 5, 6, 7, 8, 9000])") is True
    assert _js("steep([-1, 2, 3, 4, 5, 6, 7, 8, 9000])") is False


def test_each_analysis_to_begin_with_uses_axes_its_surface_has():
    """A question whose axis is not among the choices would show another analysis than the one it asks for."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = FLATER["analyse-flater.js"].split("  ANAMON = [")[0].rstrip().rstrip(",") + ";"
    done = run_node("const Y10 = 0, TODAY = 0;\n" + code + "\nconsole.log(JSON.stringify([ANAF, ANAFDEP]));")
    assert done.returncode == 0, done.stderr
    surfaces, ministry = json.loads(done.stdout)
    assert {"lover", "lovendringer", "tjenester", "skjemaer", "krav", "departement"} <= surfaces.keys()
    known = set()
    for name, s in [*surfaces.items(), ("dep", ministry)]:
        y = {c[0] for c in s["y"]} | ({"n"} if s.get("count") != 0 else set())
        x = {c[0] for c in s["x"]} | {c[0] + ":" + c[1] for c in s["x"] if len(c) > 1} | {"rad"}
        x |= {f"#{c[0]}" for c in s["y"]}  # a number gives the colours in levels
        known |= {c[0] for c in [*s["y"], *s["x"]] if c[0].startswith("@")}
        assert 3 <= len(s["try"]) <= 12, name
        assert len({t[3]["ask"] for t in s["try"]}) >= 3, (name, "more than one thing to wonder about")
        for question, up, along, *more in s["try"]:
            assert up in y and along in x | {c[0] for c in s["y"]}, (name, question)
            assert up != "n" or along != "rad", (name, question)
            by = more[0].get("by")
            assert by in {None, *s["by"]} or by in x and by[0] == "#", (name, question)
            assert more[0].get("sz") in {None, *(c[0] for c in s["y"])}, (name, question)
            assert more[0]["ask"] in {"na", "fram", "prob", "valg"} and more[0]["next"].endswith("?"), (name, question)
            assert not more[0].get("look") or by, (name, question)
        assert set(s["by"]) <= {c[0] for c in s["x"]}, name
        assert all(url.startswith("https://") for _, url in s["src"]) and s["src"], name
    assert known == set(re.findall(r'^    "(@\w+)": \{', CODE["analyse-variabler.js"], re.M)), "each one worked out from several sources is used, and there"


def test_the_report_of_a_surface_says_what_is_left_out_and_what_ai_made():
    code = FLATER["analyse-flater.js"]
    assert "er ikke med i figuren, fordi det ikke står noe om dette for dem." in code
    assert "A.mark ? el(" in code and "kib(...A.mark.slice(1))" in code
    assert "Den er ikke en feilmargin." in code
    assert '["Laget av KI", A.mark[1]' in CODE["analyse-figur.js"]


def test_a_link_to_a_surface_carries_the_axes_the_colours_and_the_chart():
    assert "fOf2() ? { y: S.y, x: S.x, by: S.by, sz: S.sz, fig: S.fig }" in CODE["tilstand.js"]
    assert 'for (const f of ["y", "x", "by", "sz"])' in FLATER["analyse-flater.js"]


def test_hours_on_forenkle_are_named_by_the_form():
    """Two forms can stand under one rule. Named by the rule, the same name stood twice in the ranking (QA on PR 1496)."""
    assert '/^Skjemaet «(.+)» tar /' in CODE["analyse-flater.js"]
    made = (SRC.parents[2] / "core/publish/ogl_publish/simplification.py").read_text("utf-8")
    assert "Skjemaet «{" in made and "» tar {" in made  # the words the page takes the name from


def test_one_year_ahead_does_not_open_as_one_column():
    """Lovendringer opens on what is ahead. Live on 31 December that was one column for 2027 with 100 per cent of all."""
    assert re.search(r'one = x0\?\.as === "year" && new Set\(vis\.map\(x0\.val\)', CODE["analyse-flater.js"])
    assert "S.x : one ? one.id :" in CODE["analyse-flater.js"]


def test_analyser_is_a_tab_at_left():
    """The owner did not find it beside the pictures at right, and asked for it in the row of tabs, as on Kommune (31 December)."""
    page, tabs = (SRC / "page.html").read_text("utf-8"), (SRC / "flere-valg.js").read_text("utf-8")
    assert 'id="anab"' not in page and "anab" not in (SRC / "tidslinje.js").read_text("utf-8")
    assert tabs.index('["Analyser", "chart"]') < tabs.index('["Forbedre", "up"]')
    assert 'tab = AN.length > 0 && !L.includes("kommune")' in tabs, "Kommune has it among its surfaces, and gets no second one"


def test_the_row_under_the_tab_holds_the_surfaces_that_have_an_analysis():
    code = CODE["analyse-flater.js"]
    code = code[code.index("const anaIn = ") : code.index("/* To the analysis of a surface")]
    done = run_node("""
const NAV = [["Lovverk", ["lover", "forenkling", "forbedring", "feil", "prototyper", "lovlab"]], ["Kommune", ["krav", "kommune"]], ["Borgerreisen", ["borgerreisen"]], ["SIM Norge", ["simnorge"]]];
const ANAF = { lover: 1, forenkling: 1, feil: 1, forbedring: 1, krav: 1, borgerreisen: 1 }, IMPS = ["forbedring", "feil", "prototyper", "lovlab"], hasJourney = () => true, partOf = (x) => x;
let A = { id: "lover" };
""" + code + """
const at = (nav, id) => ((A = { id }), anaIn(nav));
console.log(JSON.stringify([at("Lovverk", "lover"), at("Lovverk", "lovlab"), at("Lovverk", "forbedring"), at("Kommune", "krav"), at("Borgerreisen", "borgerreisen"), at("SIM Norge", "simnorge")]));""")
    assert done.returncode == 0, done.stderr[-500:]
    assert json.loads(done.stdout) == [["lover", "forenkling", "feil"], ["lover", "forenkling", "feil"], ["lover", "forenkling", "feil", "forbedring"], ["kommune", "krav"], ["borgerreisen"], []]


def test_what_is_pressed_in_the_table_is_shown_in_every_figure():
    """The owner on 31 December: a press on a row in the table shall make its mark in the figure stand out."""
    detail = CODE["pyramide.js"][CODE["pyramide.js"].index("function detail() {") :][:300]
    assert "requestAnimationFrame(anaDraw)" in detail, "the figure was drawn anew only when the selection of rows changed"
    figs = FLATER["analyse-flater-figur.js"]
    parts = re.split(r"^  (\w+)\(n[^)]*\) \{$", figs[figs.index("const FDRAW = {") :], flags=re.M)
    drawn = dict(zip(parts[1::2], parts[2::2]))
    assert set(drawn) == {"stolpef", "soyler", "linjef", "kakef", "rute", "prikkf", "punktf", "rangf", "spredt"}
    assert not [k for k, code in drawn.items() if not re.search(r"n\.pick|fPale\(n|fOn\(n", code)]
    assert "own = pick || home" in CODE["analyse.js"], "on Kommune the pressed one is the one the figure and the words are about"
    assert "kFirst(figsFor({ ...q, one: !!home }), !!pb)[0]" in CODE["analyse.js"], "and a press does not give another figure"


def test_the_pressed_row_marks_its_group_and_its_part():
    figs = FLATER["analyse-flater-figur.js"]
    code = figs[figs.index("  fOn = (n, g2)") : figs.index("  fOpen = (r)")].rstrip().rstrip(",")
    done = run_node("""
const asShown = (x) => x;
const """ + code + """;
const a = { t: "Lov" }, b = { t: "Sjelden" }, g1 = { R: [a] }, g2 = { R: [b] }, by = { val: (r) => r.t }, hue = { col: new Map([["Lov", "law"], ["Forskrift", "reg"]]) };
console.log(JSON.stringify([fPale({ pick: null }, g1), fPale({ pick: a }, g1), fPale({ pick: a }, g2), fPale({ pick: a, by, hue }, g1, "Lov"), fPale({ pick: a, by, hue }, g1, "Forskrift"), fPale({ pick: b, by, hue }, g2, "Andre")]));""")
    assert done.returncode == 0, done.stderr[-500:]
    assert json.loads(done.stdout) == ["", " pk", " pale", " pk", " pale", " pk"]


def _vars(expression: str):
    """The variables worked out from several sources, with a small law graph: rule 0 is an act, rule 1 a regulation."""
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node("""
const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), nf = (v, d = 0) => v.toFixed(d), noV = (v) => v == null || v === "";
const num = (s) => Math.round(Date.parse(s) / 864e5), TODAY = num("2026-12-31"), fv = (v) => String(v), colH = (h) => A.cols.find((c) => c.h === h);
const DATA = { docs: [["Loven", 0, 0, null, "law:1997-02-28-19"], ["Forskriften", 1, 0, null, "regulation:2021-01-01-1"]] };
const ORG = { an: ["Eldre", "Familier"], eu: { 0: 7 } }, KOM = { duty: { 0: 30 } }, who = () => ({ a: new Set([0, 1]), f: new Set() });
const law = [{ i: 0, hits: [TODAY - 9000, TODAY - 40, TODAY + 60], changed: TODAY - 40, size: 12 }, { i: 1, hits: [], changed: null, size: 0 }];
const U = [{ id: "lover", rows: law, cols: [{ h: "Venter", v: (r) => 0 }] }, { id: "feil", rows: [{ doc: { i: 0 } }, { doc: { i: 0 } }, { doc: { i: 1 } }] }], surf = (id) => U.find((u) => u.id === id);
let A = { ...U[0] };
""" + CODE["analyse-regne.js"] + CODE["analyse-variabler.js"] + f"\nconsole.log(JSON.stringify({expression}));")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_what_is_worked_out_from_several_sources():
    of = 'law.map((r) => ["@eu", "@alder", "@laget", "@bygger", "@plikt", "@kommer", "@feil", "@ti"].map((h) => varH(h).v(r)))'
    assert _vars(of) == [
        ["5–19 EU-regler", "Siste år", "1980–1999", "10–49", "20 eller flere", "Innen et halvt år", 2, 1],
        ["Viser ikke til EU-regler", "Ingen endring i dataene", "2020 eller senere", "Ingenting", "Ingen funnet", "Ingen endring på vei", 1, 0],
    ]
    assert _vars('varH("@hvem").v(law[0])') == ["Eldre", "Familier"], "a rule can be for several groups"


def test_every_measure_of_what_ai_or_a_program_found_is_marked_as_that():
    """AGENTS.md, rule 4. The list is written out, so that a mark taken off is seen; a new measure of the same finds is caught by what it reads and says."""
    marked = {"@plikt", "@feil", "@enkel", "@rydd", "@perplikt", "@feilper", "@depenkel"}
    assert set(_vars("Object.keys(FV).filter((h) => FV[h].ki)")) == marked
    reads = r"/\.duty|\.err\b|\.easy|faults|plikt|\"(feil|forenkling)\"/i.test(String(FV[h].v)) || /\bKI\b|Ikke validert/.test(FV[h].tip || '')"
    assert set(_vars(f"Object.keys(FV).filter((h) => {reads})")) == marked


def test_a_figure_with_one_of_them_says_so_whichever_part_it_is():
    marks = _vars("""((plain) => Object.keys(FV).filter((h) => FV[h].ki).flatMap((h) => [0, 1, 2, 3, 4].map((at) => fAi(Object.assign([plain, null, plain, null, null], { [at]: varH(h) })))))(varH("@alder"))""")
    assert len(marks) == 35 and all(marks)
    assert _vars('[fAi([varH("@alder"), null, varH("@eu")]), fAi([{ h: "Mulige plikter for kommuner" }])]') == [False, True]
    code = FLATER["analyse-flater.js"]
    assert '!A.mark && fAi([n.ym, n.xm, n.cat, fHueW(n), n.sz]) ? el("p", { class: "soft" }, "Et program og KI har funnet pliktene, feilene og forenklingene. Ikke validert.")' in code
    axes = code[code.index("function fAxes("):code.index("/* The colours of the parts.")]
    assert axes.count("ki: c.ki") == 3, "the y-axis, the x-axis and a number as colour all carry the mark on"


def test_no_axis_is_named_by_a_question_or_by_what_it_does():
    """The name is put into the title of the figure, «Antall mulige feil etter ...»."""
    code = FLATER["analyse-flater.js"]
    named = re.findall(r'\["[^"]+", "[^"]*", "([^"]+)"[\],]', code)
    assert len(named) > 30 and not [name for name in named + _vars("Object.values(FV).map((d) => d.name)") if re.search(r"\?$|^(Har|Henter|Endres|Er) ", name)]


def test_the_notice_is_counted_only_where_both_days_are_known():
    row = "{ act: 'law:2026-06-19-48', changed: num('2026-07-01') }"
    assert _vars(f'[FV["@varseld"].v({row}), FV["@varsel"].v({row}), FV["@varseld"].v({{ ...{row}, byAdoption: true }}), FV["@varseld"].v({{ changed: 3 }}), FV["@varsel"].v({{ ...{row}, changed: 0 }})]') == [12, "1–14 dager før", None, None, "Samme dag eller etterpå"]


def test_a_number_as_colour_has_as_many_in_each_level_and_none_is_its_own():
    even = _vars("((l) => [l.L.length, [1, 2, 3, 4, 5, 6, 7, 8, 9].map((v) => l.L.indexOf(l.of(v)))])(fLevels({ val: (r) => r, unit: '' }, [1, 2, 3, 4, 5, 6, 7, 8, 9]))")
    assert even[0] == 3 and [even[1].count(i) for i in range(3)] == [3, 3, 3]
    zero = _vars("((l) => [l.L[0], l.of(0), l.of(null), l.L.length])(fLevels({ val: (r) => r, unit: '' }, [0, 0, 0, 1, 2, 3, 4]))")
    assert zero == ["0", "0", None, 3]


def test_the_dots_have_a_shape_for_each_colour():
    assert _vars('new Set(FSHAPE.map((k) => shapeD(k, 7, 7, 5).replace(/[\\d.\\s-]/g, ""))).size') == 4


def test_groups_that_overlap_are_never_a_whole():
    code = FLATER["analyse-flater.js"]
    assert "neg: !!cat?.many ||" in code, "no cake and no equal bars of groups a row can be in twice"
    assert "En rad kan stå i flere grupper, så gruppene kan til sammen bli mer enn alt." in code


MENU = (SRC / "analyse-velg.js").read_text("utf-8")


def test_the_menu_of_pictures_never_leaves_analyser():
    """The owner on 31 December: a choice in «Visualisering» in Analyser threw the reader over to another tab."""
    line = (SRC / "tidslinje.js").read_text("utf-8")
    assert 'if (anaMenuOn()) $("vp").dataset.k = "";' in line, "in Analyser the menu of the surface's own pictures is not put up"
    assert 'if (e.newState === "open" && anaMenuOn()) anaMenu();' in MENU
    menu = MENU[MENU.index("function anaMenu() {") :]
    assert "S.view" not in menu, "a figure is chosen by the axes and S.fig, not by another picture"
    assert '...(n.fl ? [] : viewParts((v) => v[1] !== "ana")),' in menu, "only Kommune, which has them under the same tab, offers the pictures of the surface"
    assert 'viewParts((v) => !(v[1] === "ana" && anaIn(navN()).length))' in line, "and from outside, the tab leads to Analyser"


def test_every_figure_in_the_menu_has_its_own_name_and_thumbnail():
    names = set(_js("[...Object.keys(ANAFFIG), ...Object.keys(ANAFIG)]"))
    thumbs = set(re.findall(r"(\w+): \"", re.search(r"ANATHF = \{(.*?)\}", MENU)[1])) | set(re.findall(r"(\w+): \"", re.search(r"ANATH = \{(.*?)\}", CODE["analyse.js"])[1]))
    assert names <= thumbs


def test_the_menu_finds_axes_for_the_other_figures_and_puts_all_back():
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = MENU[MENU.index("function fOthers(n) {") : MENU.index("/* The same on Kommune")]
    done = run_node(CODE["analyse-regne.js"] + """
const YL = [{ id: "n", how: "n" }, { id: "Timer", how: "sum" }, { id: "Tid", how: "med" }], XL = [{ id: "Eier", h: "Eier" }, { id: "Form", h: "Form" }], F = { by: ["Form"], try: [["", "Timer", "rad"]] };
const S = { y: "Timer", x: "rad", by: "", sz: "Tid", fig: "spredt" }, fTitle = (m) => m.t;
function fNow() {
  const ym = YL.find((c) => c.id === S.y), cat = XL.find((c) => c.id === S.x), xm = YL.find((c) => c.id === S.x && c !== ym && c.how !== "n" && ym.how !== "n"), by = cat && ym.how !== "med" && XL.find((c) => c.id === S.by && c !== cat);
  return (fNow.n = { ym, xm, cat, by, YL, XL, F, has: [1, 2, 3], G: cat ? [1, 2, 3] : null, t: [S.y, S.x, S.by].join(), figs: fFigs({ x: cat ? "cat" : xm ? "tall" : "rad", how: ym.how, by: !!by, g: 3, n: 50 }) });
}
""" + code + """
const n = fNow(), O = fOthers(n);
const right = O.every((o) => { Object.assign(S, o.go); return fNow().figs.includes(o.k); });
Object.assign(S, { y: "Timer", x: "rad", by: "", sz: "Tid" }); fOthers(n);
console.log(JSON.stringify([O.map((o) => o.k).sort(), right, S, fNow.n === n || fNow.n.t]));""")
    assert done.returncode == 0, done.stderr[-500:]
    figs, right, kept, _ = json.loads(done.stdout)
    assert figs == sorted(["stolpef", "delt", "rute", "kakef", "prikkf", "punktf"]), "no year here, so neither columns nor a line"
    assert kept.pop("sz") == "Tid"
    assert right and kept == {"y": "Timer", "x": "rad", "by": "", "fig": "spredt"}


def test_a_row_is_marked_also_after_a_figure_is_chosen_in_the_menu():
    """The menu emptied ANA.key after the figure was drawn, and then a press on another row left the first one marked."""
    assert "if (isAna() && ANA.key) requestAnimationFrame(anaDraw);" in CODE["pyramide.js"]
    menu = MENU[MENU.index("function anaMenu() {") :]
    for at in re.finditer(r'ANA\.key = "";', menu):
        assert re.match(r"\s*(mark\(\);|rail\(\);\s*apply\(\);)", menu[at.end() :]), "the key is emptied only just before the figure is drawn"
