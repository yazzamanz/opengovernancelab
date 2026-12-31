"""The owner on 29 December 2026: every surface lands on the picture that serves what it is for, and the table under it shows the same."""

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


def _landing(surface: str) -> str:
    """The first question of a surface, which is the one it opens with."""
    code = _file("sporsmal.js")
    start = re.search(rf"^  {surface}: \[$", code, re.M).end()
    return code[start: code.index("\n    },", start)]


def test_one_who_comes_from_another_surface_gets_the_picture_of_this_one():
    code = _file("tilstand.js")
    opened = code[code.index("function open(id, clean)"): code.index("function rail()")]
    assert "lands = !clean && open.seen && open.at !== A.id && !putView.hold && !open.keep;" in opened, "a saved or shared view, and a reload, keep what was there"
    assert "let k = clean || lands ? null : was;" in opened
    narrowed = code[code.index("function narrow("): code.index("function sorted()")]
    assert re.search(r"^  wake\(\);", narrowed, re.M), "else the journey stays on top of the next surface"


def test_the_first_column_the_table_is_sorted_by_is_what_the_picture_shows():
    shown = {"kommune": ("Analyse", "80+ i 2026"), "tjenester": ("Tusen mennesker", "Regler"), "lover": ("Rommene", "Står under"), "lovendringer": ("Departement", "Dag"), "skjemaer": ("Tid", "Timer i året"),
             "departement": ("Penger", "Budsjett {Y}")}
    for surface, (view, sort) in shown.items():
        first = _landing(surface)
        assert f'view: "{view}"' in first and f'sort: "{sort}"' in first, surface
        assert "cols: [" not in first or f'"{sort}"' in first[first.index("cols: ["):], f"{surface}: the column it is sorted by is shown"
    assert "sel && sel.q ? sel : vis[0]," in _file("flere-valg.js"), "Lovlab opens the rule that stands first in the table"


def test_the_heading_over_the_people_has_its_width_when_the_page_opens_there():
    """Services open on "Tusen mennesker", before the picture has a size: a width reckoned from the picture was nought then, and the heading a narrow column."""
    code = _file("tidslinje.js")
    assert '"max(160px, 100% - "' in code and "W - $(\"views\")" not in code


def test_every_row_in_lovlab_with_what_ai_thinks_says_that_nobody_has_checked_it():
    assert """cut(r.eff, 120) + (/KI mener/.test(r.eff) ? " Ikke validert." : "")""" in _file("strommer.js")


def test_one_scale_of_text_sizes_in_the_style_and_in_what_is_drawn():
    """The owner on 29 December 2026: the sizes do not match between the table, the side panels and the work surface. Six sizes, whole pixels, and the few that stand in a scaled picture."""
    root = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
    odd: dict[str, set[str]] = {}
    for sheet in root.glob("stil-*.css"):
        for selector, rule in re.findall(r"([^{}]*)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", sheet.read_text("utf-8"), flags=re.S)):
            for size in re.findall(r"font-size: ([^;]+);", rule):
                if not re.match(r"var\(--t[1-6]\)|inherit|0\b|1em", size):
                    odd.setdefault(size, set()).add(re.sub(r"\s+", " ", selector).strip())
    assert odd == {"9px": {"#rlv button::after"}, "9.5px": {".kbr text"}, "11.5px": {".lnb text"}, "46px": {".ppi.ok"}}
    drawn = {size for part in root.glob("*.js") for size in re.findall(r"[ \"](\d+(?:\.\d+)?)px system-ui", part.read_text("utf-8"))}
    assert drawn <= {"11", "12", "13", "14", "16"}, drawn
    # No letters under 12 px, and no half sizes (issue #1289): the 11 is the sign of an airport, which is a drawing. A size may be chosen by the width of the window, so both are read.
    small: set[str] = set()
    for part in root.glob("*.js"):
        code = part.read_text("utf-8")
        if re.search(r'"11px system-ui', code):
            assert part.name == "kart.js" and code.count('"11px system-ui') == 1 and 'fillText("✈"' in code
        sizes = re.findall(r"\bz: ([\w ?:.>]+)", code) + re.findall(r"font = ([^;\n]*?)px (?:system-ui|Inter)", code)
        small |= {f"{part.name}: {s}" for s in sizes for n in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", re.sub(r"[<>] \d+|[4-7][05]0 ", "", s)) if n != "0" and (float(n) < 12 or "." in n)}
    assert small == {'kart.js: "11'}, small
    letters = (root / "folk.js").read_text("utf-8")
    assert "y = Math.round(y * DPR) / DPR;" in letters[letters.index("const write = "): letters.index("g.fillText(t, x, y);")], "a line of letters stands on a whole point of the screen"


def test_a_drawing_has_the_points_the_screen_has():
    root = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
    code = {name: (root / name).read_text("utf-8") for name in ("pyramide.js", "folk.js", "om.js")}
    assert 'box: "device-pixel-content-box"' in code["om.js"] and "[pic.width, pic.height] = dots(pic);" in code["pyramide.js"]
    assert "g.drawImage(c, i / DPR, j / DPR, c.width / DPR, c.height / DPR);" in code["folk.js"], "a sign stands on whole points, or the browser smooths it"


def test_the_groups_can_be_drawn_before_anything_in_them_has_changed():
    """The first group has the number 0, and was taken for a row (issue #1295): the picture stopped at the start of the period, and the groups after it were not drawn."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = _file("flere-valg.js")
    done = run_node("""
const drawn = new Set(), g = new Proxy({}, { get: (t, k) => k in t ? t[k] : k === "fillText" ? (w) => drawn.add(w) : k === "createLinearGradient" ? () => ({ addColorStop() {} }) : k === "measureText" ? () => ({ width: 9 }) : () => {}, set: (t, k, v) => ((t[k] = v), true) });
const A = { id: "tvillingen", kinds: [["Lov", "law"], ["Forskrift", "reg"]] }, S = { t: 1, from: 1, to: 9 }, C = { law: "rgb(1, 2, 3)", reg: "rgb(1, 2, 3)" }, W = 900, H = 500, sel = null, hot = null;
const vis = [0, 0, 1].map((kind, i) => ({ id: "r" + i, kind, hits: [5], size: 1, name: "n" })), nf = String, bY = (w) => w, el = () => ({}), $ = () => ({ replaceChildren() {} }), rgba = () => "", moneyOnly = () => false,
  lit = (r) => r.hits.some((h) => h <= S.t), squares = (L) => L.map((o, i) => ({ o, x: i * 300, y: 64, w: 300, h: 300 })), toward = (k, v) => v, write = (w) => drawn.add(w), growth = () => 0, clamp = (v) => v, lines2 = (w) => [w];
let tiles = [], labels = [], hitsX = [];
""" + code[code.index("const cutTo = "): code.index("\n}\n") + 3] + """
drawTree();
console.log(JSON.stringify([...drawn]));""")
    assert done.returncode == 0, done.stderr[-700:]
    assert {"Lov", "Forskrift"} <= set(json.loads(done.stdout))


def test_the_changed_part_of_a_tile_is_told_by_a_line_and_words_and_not_by_being_light_or_dark():
    """Issue #1318: in the light theme the changed part is the darker one, and the text said the light one, so the picture told the opposite."""
    code = _file("flere-valg.js")
    drawn = code[code.index("function drawTree()"): code.index("function drawLines()")]
    said = re.findall(r'"(Flaten er[^"]*)"', drawn)
    assert len(said) >= 4 and not [x for x in said if re.search(r"\b(lyse?|mørke?)\b", x)] and "Flaten er antall. Delen under streken er endret så langt i perioden. Trykk for å gå inn." in said
    assert "A.notime || A.yearly\n          ? \"Flaten er antall. Trykk" in drawn, "no line is spoken of where none is drawn"
    if not shutil.which("node"):
        pytest.skip("no node")
    part = code[code.index("const changedPart = "): code.index("function drawTree()")]
    done = run_node(f"const nf = String; {part} console.log(JSON.stringify([changedPart(Array(241), Array(369)), changedPart([], Array(4))]));", timeout=30)
    assert done.returncode == 0, done.stderr[-500:]
    (some, none) = json.loads(done.stdout)
    assert some == {"s": 241 / 369, "sw": "241 endret"} and none == {"s": 0, "sw": ""}
    assert drawn.index("const edge = (from) => {") < drawn.index("edge(x + 2);\n      continue;") < drawn.index("edge(at < yy + 5") < drawn.index("g.fillText(b.o.sw, "), "also a tile too small for words has its line"


def test_the_front_page_keeps_its_picture_after_a_reload_and_a_new_visit_starts_with_the_first_one():
    """Issue #1295: the comment said that a reload keeps the picture, and Tvillingen went back to the pyramid."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = _file("tilstand.js")
    same = code[code.index("const sameVisit = "): code.index("function open(id, clean)")]
    choose = code[code.index("  let k = clean || lands ? null : was;"): code.index("  open.seen = 1;", code.index("  let k = clean"))]
    done = run_node("""let type, performance = { getEntriesByType: () => (type ? [{ type }] : []) };
""" + same + """
const at = (id, how, seen, lands) => { type = how; const A = { id }, clean = false, was = { view: "Flater", q: "barn", cols: ["Navn"], loop: true }, open = { seen };
""" + choose + """
  return [k.view ?? null, k.q ?? null, k.cols ?? null]; };
console.log(JSON.stringify([at("tvillingen", "reload"), at("tvillingen", "back_forward"), at("tvillingen", "navigate"), at("tvillingen", ""), at("tvillingen", "reload", 1, 1), at("lover", "navigate")]));""", timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    kept, first = ["Flater", "barn", ["Navn"]], [None, None, ["Navn"]]
    assert json.loads(done.stdout) == [kept, kept, first, first, [None, None, None], kept], "one who comes from another surface lands on the first picture too, and the other surfaces keep theirs"
