"""Issue #1317: the map's sentence counts only the hazards that are on, as the dots are, and a phone keeps every line of the legend."""

from __future__ import annotations

import json
import re
import shutil

import pytest

from node_script import run_node
from test_tvilling_columns import SRC, _code


def _part(name: str, start: str, end: str) -> str:
    text = (SRC / name).read_text("utf-8")
    return text[text.index(start): text.index(end, text.index(start))]


def test_the_sentence_counts_the_buildings_of_the_hazards_that_are_on():
    if not shutil.which("node"):
        pytest.skip("no node")
    # rows in the shape of map.json's "in": x, y, kind, kommune, the hazards whose zone it lies in
    rows = [[0, 0, "Skole", "3205", ["flood"]]] * 5 + [[0, 0, "Skole", "3205", ["clay"]]] * 4 + [[0, 0, "Skole", "0301", ["surge", "slide"]]]
    program = (
        _part("kart-lag.js", "const LAYERS = [", "];") + "];\n"
        + _part("kart.js", "const inChosen =", "/* The few buildings") + "\n"
        + "const MAP = {in: " + json.dumps(rows) + "}, S = {layers: new Set()};\n"
        + "const out = [];\n"
        + 'for (const on of [["flood"], ["clay"], ["slide"], ["surge"], ["flood", "slide", "clay", "surge"]]) { S.layers = new Set(on); out.push([inChosen("3205"), chosenHaz()]); }\n'
        + "console.log(JSON.stringify(out));"
    )
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    assert json.loads(done.stdout) == [[5, "flom"], [4, "kvikkleire"], [0, "skred"], [0, "stormflo"], [9, "flom, skred, kvikkleire eller stormflo"]]


def test_the_sentence_names_the_hazards_it_counts_also_when_there_are_none():
    page = _code("kart.js")
    assert "inZ = code && hz ? inChosen(code) : 0;" in page
    assert '" i en sone for " + chosenHaz() + "."' in page
    assert '"Ingen av byggene vi kjenner i kommunen, ligger i en kartlagt sone for " + chosenHaz() + "."' in page
    assert "MAP.in.filter((p) => p[3] === code).length" not in page


def test_a_phone_keeps_every_class_of_the_legend():
    page = _code("kart.js")
    legend = page[page.index("const m = GEO().measure(), b = m.breaks, items = [];"): page.index("= legendAt(items.length")]
    assert not re.search(r"items\.splice\(1,", legend), "no class of the figure is dropped on a narrow screen"
    assert "items.length = 0" in legend   # only the hazards' own view, the zones and the cables clear the figure's lines, as before


def test_the_heading_over_the_map_names_what_gives_the_colours():
    """A neighbourhood layer names itself and SSB's table 04362, the hazards alone name the hazards, and then the figure's shades are not in the legend."""
    say = _code("folk.js")
    say = say[say.index("function mapSay()"): say.index("let stackRows")]
    assert say.index("kr ?") < say.index("hazOnly() ?") < say.index("x.name")
    assert '(kr === "kpop" ? "" : "Andel som er ") + krName(kr)' in say and '"Tall fra " + SSBG[0] + "."' in say
    assert 'SSBG = ["SSB, tabell 04362.' in _code("kart-filter.js")
    page = _code("kart.js")
    assert 'if (S.over.has("zone") || hazOnly()) items.length = 0;' in page and "if (kr) items.unshift([null, krName(kr)]);" in page   # on a phone, where the heading is hidden, the legend names the layer


def test_a_long_legend_lies_beside_norway_and_the_zoom_buttons_on_a_phone():
    """Left over from issue #1317: with two or more layers on, the legend lay over southern Norway. Norway ends at 165 px from the left at the opening zoom on a screen of 390, and the zoom buttons begin 52 px from the right."""
    if not shutil.which("node"):
        pytest.skip("no node")
    program = "const W = 390, H = 460;\n" + _part("kart.js", "const legendAt = ", "/* The few buildings") + "console.log(JSON.stringify([6, 8, 10, 13].map((n) => legendAt(n, true, true)).concat([legendAt(10, false, true), legendAt(10, true, false)])));"
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    short, *long, wide, several = json.loads(done.stdout)
    assert short[0] + 150 < 390 and short[1] + short[3] < 460 - 150, "over the zoom buttons"
    for left, top, line, height in long:
        assert left > 165 and left + 150 <= 390 - 52 and top > 165 and top + height <= 460 - 58 and line >= 15, "beside the buttons, under the note and over the row of forms"
    assert wide[0] == 8 and wide[2] == 18 and several[0] == 8, "elsewhere it lies as before"
