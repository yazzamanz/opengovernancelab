"""Each coming row on /tvilling/#lovendringer says how many sections change, are new or are repealed (issue #1304, point 4). The parts are those of
AIF-loven (law:2014-06-20-28) on 1 January 2027 in the export of 30 December 2026, by three acts."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _how_many(rows: list[list[list[object]]]) -> list[str]:
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "flater.js").read_text("utf-8")
    words = code[code.index("const COUNTED = [") : code.index("function surfaces()")]
    done = run_node(f"const nf = (n) => String(n);\n{words}console.log(JSON.stringify({json.dumps(rows)}.map(howMany)))")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_aif_loven_gives_three_rows_that_differ():
    """The testers saw «AIF-loven Vedtatt endring … 1. jan 2027» three times. Act 2026-02-06-3 changes §§ 2-7 and 5-2, act 2026-06-19-40 § 9-6 and
    act 2026-06-19-48 § 9-4: the counts and the sections' names tell the rows apart."""
    said = _how_many([[["§ 2-7", None, ["change"]], ["§ 5-2", None, ["change"]]], [["§ 9-6", None, ["change"]]], [["§ 9-4", None, ["change"]]]])
    assert said == ["2 paragrafer endres", "1 paragraf endres", "1 paragraf endres"]


def test_each_kind_is_counted_as_what_it_is():
    """A repeal is never counted as a change, and a section that is only added is new. Parts that are no section are counted apart."""
    assert _how_many([
        [["§ 14", None, ["repeal"]]],
        [["§ 3-1 a", None, ["add"]], ["§ 6-5", None, ["repeal"]], ["§ 7", None, ["add", "change"]], ["III", None, ["change"]]],
        [["§ 1", None, ["starts"]], ["§ 2", None, ["starts_in_part"]]],
        [["§ 1", None, ["ends"]]],
        [["Tittelen", None, ["heading"]], ["Del B", None, ["change"]]],
    ]) == [
        "1 paragraf oppheves",
        "3 paragrafer: 1 oppheves, 1 ny, 1 endres; 1 annen del",
        "2 paragrafer begynner å gjelde",
        "1 paragraf slutter å gjelde",
        "2 andre deler",
    ]


def test_a_row_without_parts_or_kinds_says_nothing_rather_than_a_guess():
    assert _how_many([[], [["§ 1", None]]]) == ["", ""]


def test_the_list_shows_the_count_in_a_column_and_in_the_details():
    code = (SRC / "flater.js").read_text("utf-8")
    assert '{ h: "Hvor mange", wd: 184, v: (r) => (r.secs ? howMany(r.secs) || "–" : "–") }' in code
    assert '[["Hvor mange", howMany(r.secs)]]' in code


def test_the_table_of_changes_shows_the_column_beside_the_sections():
    presets = (SRC / "kart-filter.js").read_text("utf-8")
    assert '"Paragrafer", "Hvor mange", "Departement"' in presets
    assert '"Paragrafer",\n        "Hvor mange",\n        "Endret av",' in (SRC / "sporsmal.js").read_text("utf-8"), "the question about 1 January, where the testers met it"
    assert '"Paragrafer",\n      "Hvor mange",' in (SRC / "temaer.js").read_text("utf-8"), "chosen with the laws"


def test_the_question_on_1_january_shows_whose_each_change_is_without_rolling():
    """Noted on #1453: at 1440 px the new column pushed «Endret av» and «Departement» out of sight. The room is 1422 px less the ticks, the widest name column (392) and the links at the right."""
    here = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
    surface, asked = (here / "flater.js").read_text("utf-8"), (here / "sporsmal.js").read_text("utf-8")
    first = re.findall(r'^        "(.+)",$', asked[asked.index('t: "Hva begynner å gjelde 1. januar?"'):], re.M)[:5]
    assert first == ["Hva skjer", "Paragrafer", "Hvor mange", "Endret av", "Departement"]
    cols = surface[surface.index('{ h: "Hva skjer", wd:'):]
    wide = {name: int(re.search(rf'h: "{name}"[^{{}}]*?wd: (\d+)', cols)[1]) for name in first[:4]} | {"Departement": int(re.search(r"\.\.\.depCol, \.\.\.DEPG, wd: (\d+)", cols)[1])}
    assert sum(wide.values()) <= 1422 - 46 - 392 - 92 and min(wide.values()) >= 140, wide
