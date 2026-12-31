"""Analyser under Kommune: which chart suits two axes, what is worked out from the numbers, and what a link and a file carry."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from ogl_publish import english
from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = {name: (SRC / name).read_text("utf-8") for name in ("analyse-regne.js", "analyse.js", "analyse-figur.js", "sporsmal.js", "tilstand.js", "pyramide.js", "olje.js", "samme-tid.js")}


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
    assert "x: S.x, fig: S.fig, xy: S.xy, hl: S.hl" in state and "anaRecall(s, k)" in state
    assert "o.s.hl = L;" in view and "o.s.th = qOf().id;" in view
    assert "share(viewNow(), anaTitle(), anaWords(), null)" in view and "share(viewNow(), anaTitle(), anaWords(), null)" in CODE["analyse.js"]


def test_the_themes_stand_on_axes_that_are_there():
    themes = CODE["sporsmal.js"].split("  kommune: [\n")[1].split("  tjenester: [\n")[0]
    assert re.findall(r'^      id: "(\w+)"', themes, re.M) == ["befolkning", "okonomi", "tjenester", "verdiskaping", "regler", "klima"]
    words = set(_js("ANAX.map((a) => a[0])"))
    known = CODE["analyse.js"] + CODE["olje.js"] + (SRC / "kart-tall.js").read_text("utf-8")
    tries = re.findall(r'^        \["[^"]+\?", "([\w-]+)", "([\w-]+)"\],', themes, re.M)
    assert len(tries) == 24
    for y, x in tries:
        for axis in {y, x} - words:
            assert axis.startswith("fig-") or f'"{axis}"' in known, axis


def test_the_part_is_called_analyser_in_both_languages():
    assert 'kommune: ["Analyser", "chart"]' in CODE["samme-tid.js"] and '["Sammenlign", "swarm"' not in CODE["olje.js"]
    assert english.read(SRC.parent)["text"]["Analyser"] == "Analyses"


def test_what_the_page_reckons_is_not_called_the_words_of_the_source():
    assert "Den stiplede linjen er vår egen utregning, ikke en prognose fra SSB." in CODE["analyse.js"]
    assert "Den er ikke en feilmargin." in CODE["analyse.js"]
    # what must be seen without unfolding anything stands in the text or by the colours
    assert "mellom de to tallene, men figuren viser ikke årsaken" in CODE["analyse.js"]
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
    for name, s in [*surfaces.items(), ("dep", ministry)]:
        y = {c[0] for c in s["y"]} | ({"n"} if s.get("count") != 0 else set())
        x = {c[0] for c in s["x"]} | {c[0] + ":" + c[1] for c in s["x"] if len(c) > 1} | {"rad"}
        assert 3 <= len(s["try"]) <= 5, name
        for question, up, along, *more in s["try"]:
            assert up in y and along in x | {c[0] for c in s["y"]}, (name, question)
            assert up != "n" or along != "rad", (name, question)
            assert (more or [{}])[0].get("by") in {None, *s["by"]}, (name, question)
        assert set(s["by"]) <= {c[0] for c in s["x"]}, name
        assert all(url.startswith("https://") for _, url in s["src"]) and s["src"], name


def test_the_report_of_a_surface_says_what_is_left_out_and_what_ai_made():
    code = FLATER["analyse-flater.js"]
    assert "er ikke med i figuren, fordi det ikke står noe om dette for dem." in code
    assert "A.mark ? el(" in code and "kib(...A.mark.slice(1))" in code
    assert "Den er ikke en feilmargin." in code
    assert '["Laget av KI", A.mark[1]' in CODE["analyse-figur.js"]


def test_a_link_to_a_surface_carries_the_axes_the_colours_and_the_chart():
    assert "fOf2() ? { y: S.y, x: S.x, by: S.by, fig: S.fig }" in CODE["tilstand.js"]
    assert 'for (const f of ["y", "x", "by"])' in FLATER["analyse-flater.js"]
