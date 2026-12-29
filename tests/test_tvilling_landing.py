"""The owner on 29 December 2026: every surface lands on the picture that serves what it is for, and the table under it shows the same."""

from __future__ import annotations

import re
from pathlib import Path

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
    shown = {"kommune": ("Kart", "80+ i 2026"), "tjenester": ("Tusen mennesker", "Regler"), "lover": ("Rommene", "Står under"), "lovendringer": ("Departement", "Dag"), "skjemaer": ("Tid", "Timer i året"),
             "departement": ("Penger", "Budsjett {Y}")}
    for surface, (view, sort) in shown.items():
        first = _landing(surface)
        assert f'view: "{view}"' in first and f'sort: "{sort}"' in first, surface
        assert "cols: [" not in first or f'"{sort}"' in first[first.index("cols: ["):], f"{surface}: the column it is sorted by is shown"
    assert "sel && sel.q ? sel : vis[0]," in _file("flere-valg.js"), "Lovlab opens the rule that stands first in the table"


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


def test_a_drawing_has_the_points_the_screen_has():
    root = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
    code = {name: (root / name).read_text("utf-8") for name in ("pyramide.js", "folk.js", "om.js")}
    assert 'box: "device-pixel-content-box"' in code["om.js"] and "[pic.width, pic.height] = dots(pic);" in code["pyramide.js"]
    assert "g.drawImage(c, i / DPR, j / DPR, c.width / DPR, c.height / DPR);" in code["folk.js"], "a sign stands on whole points, or the browser smooths it"
