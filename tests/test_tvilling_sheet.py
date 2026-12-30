"""The spreadsheet holds the columns the reader sees, in their order, and every number keeps its unit (issue #1321)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from node_script import NODE, run_node
from test_tvilling_columns import _code, _columns

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = (SRC / "pyramide.js").read_text("utf-8")
needs_node = pytest.mark.skipif(NODE is None, reason="Node is not here")


def _part(start: str, end: str) -> str:
    at = CODE.index(start)
    return CODE[at:CODE.index(end, at)]


HEADS = _part("const BYAI = ", "/* The address of a row")
SHEET = _part("function sheet() {", "/* ---- The panes")

# The columns of a made-up surface: what the table shows is f, the raw value v.
COLS = """[
  { h: "Type", v: (r) => r.type },
  { h: "Kroner i 2027", n: 1, mo: 1, ki: 1, u: "mrd. kr", uw: ["Inn eller ut", (r) => r.side], v: (r) => r.kr, f: (r) => (r.kr == null ? "–" : r.kr + " mrd. " + r.side) },
  { h: "Fra 2026", n: 1, mo: 1, u: "%", v: (r) => r.up, f: (r) => (r.up == null ? "–" : r.up + " %") },
  { h: "Endring siden 2023", n: 1, u: "%", us: 100, v: (r) => (r.share == null ? -9 : r.share), f: (r) => (r.share == null ? "–" : r.share * 100 + " %") },
  { h: "Egen drift, mill. kr", n: 1, u: "mill. kr", v: (r) => r.own, f: (r) => String(r.own) },
  { h: "Kommuner som bruker den", n: 1, u: () => "av " + 357, v: (r) => r.k, f: (r) => r.k + " av 357" },
  { h: "Endring fra 2026", n: 1, u: "%", v: (r) => (r.b ? 3 : 0), f: (r) => (r.b ? "+3 %" : "Nytt") },
  { h: "Sist endret", n: 1, t: "day", v: (r) => 0, f: (r) => "1. januar 1970" },
  { h: "Forskrifter", n: 1, zero: 1, v: (r) => r.regs, f: (r) => (r.regs ? String(r.regs) : "–") },
]"""


def sheet(shown: list[int], rows: list[dict[str, Any]], money_only: bool = False) -> list[list[str]]:
    """The sheet of the made-up surface, as cells, with the columns ``shown`` chosen in that order."""
    script = f"""const iso = (t) => new Date(t * 864e5).toISOString().slice(0, 10), srcName = (u) => u, kiWords = () => "KI", WHEN = "", MIXED = "", SOURCE = {{}};
const surfN = (id) => id, HOMEURL = "https://x/", readOn = () => "", chosen = () => [], tipOf = () => null;
const checked = new Set(), rows = {json.dumps(rows)}, cols = {COLS};
const A = {{ id: "t", title: "T", src: "S", cols, rows: rows.map((r, i) => ({{ id: i, links: [], ...r }})) }}, tabRows = () => A.rows;
const shownCols = () => ({json.dumps(money_only)} ? cols.map((c, i) => i).filter((i) => cols[i].mo || i === 0) : {json.dumps(shown)});
{HEADS}
{SHEET}
console.log(JSON.stringify(sheet().replace("\\ufeff", "").split("\\r\\n").map((l) => l.split(";"))));"""
    done = run_node(script)
    assert done.returncode == 0, done.stderr[-800:]
    lines = json.loads(done.stdout)
    return lines[: lines.index([""])]   # the rows; what is said of the file stands under them after an empty line (#1322)


ROW = {"name": "Oljefondet", "type": "Penger", "kr": 569.2, "side": "inn", "up": 24.6, "share": 0.155, "own": 320, "k": 4, "b": 1}


@needs_node
def test_the_sheet_has_the_columns_that_are_shown_and_in_their_order():
    head, row, *_ = sheet([3, 1, 0], [ROW])
    assert head == ["Navn", "Endring siden 2023, %", "Kroner i 2027, mrd. kr (laget av KI, ikke validert)", "Inn eller ut (laget av KI, ikke validert)", "Type", "Lenke"]
    assert row == ["Oljefondet", "15,5", "569,2", "inn", "Penger", ""]


@needs_node
def test_the_money_is_in_the_sheet_when_only_money_is_chosen():
    head, row, *_ = sheet([], [ROW], money_only=True)
    assert head[:5] == ["Navn", "Type", "Kroner i 2027, mrd. kr (laget av KI, ikke validert)", "Inn eller ut (laget av KI, ikke validert)", "Fra 2026, %"]
    assert row[:5] == ["Oljefondet", "Penger", "569,2", "inn", "24,6"]


@needs_node
def test_a_heading_that_says_its_unit_is_not_given_it_twice_and_a_count_says_of_how_many():
    head, *_ = sheet([4, 5], [ROW])
    assert head[1:3] == ["Egen drift, mill. kr", "Kommuner som bruker den, av 357"]


@needs_node
def test_what_the_table_shows_as_missing_or_in_words_is_not_a_figure_in_the_sheet():
    _, row, *_ = sheet([3, 6, 7], [{**ROW, "share": None, "b": 0}])
    assert row[1:4] == ["", "Nytt", "1970-01-01"]   # not −900 % from the stand-in for sorting, nor a growth of 0


@needs_node
def test_a_count_of_nought_is_still_written_as_0():
    """The table shows «–» for it, but nought is a count (issue #1322)."""
    assert sheet([8], [{**ROW, "regs": 0}])[1][1] == "0" and sheet([8], [{**ROW, "regs": None}])[1][1] == ""


@needs_node
def test_a_kommune_has_its_number_as_text():
    head, row, *_ = sheet([0], [{**ROW, "name": "Oslo", "code": "0301", "level": "k"}])
    assert head[:2] == ["Navn", "Kommunenummer"] and row[:2] == ["Oslo", "0301"]
    head, *_ = sheet([0], [{**ROW, "code": "030101", "level": "b"}])
    assert head[1] == "Kommune- eller bydelsnummer"
    assert "nummer" not in ";".join(sheet([0], [ROW])[0])


def test_the_sheet_takes_the_shown_columns_and_not_all_of_them():
    assert "shownCols()" in SHEET and "A.cols.filter" not in SHEET and "!c.mo" not in SHEET


# Units the table writes beside a number, as they stand in the code of a column's f.
UNIT = re.compile(r'" ?(%|mrd\.|mill\.|kr|av )')
# Formatters that carry their unit with them, so a column made with them has it (temaer.js).
CARRY = re.compile(r", (pc|p1|mrd)[,)]")


def test_every_column_whose_table_writes_a_unit_tells_the_sheet_which():
    """A column with a number and an f that writes a unit has a u or a heading that already says it; a word column (uw) beside it is not a unit."""
    lacking = []
    for path in sorted(SRC.glob("*.js")):
        for name, said in _columns(_code(path.name)):
            own = said[:1500]
            f = re.search(r"\bf: (.*?)(?:\}, |\}\)|$)", own)
            if not re.search(r"\bn: 1\b", own) or not f or not UNIT.search(f[1]):
                continue
            if re.search(r"\bus?: ", own) or CARRY.search(own) or re.search(r"mill\. kr|milliarder|Sm³", name, re.I):
                continue
            lacking.append(f"{path.name}: {name}")
    assert not lacking, lacking


def test_the_window_says_the_sheet_is_the_columns_that_are_seen():
    said = (SRC / "nedlasting.js").read_text("utf-8")
    assert "Kolonnene du ser, i samme rekkefølge" in said and "Bare tabellen" not in said
