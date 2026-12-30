"""Each kind of coming change has its own words on /tvilling/ (issue #1384). The kinds are those of "Coming changes" in the contract."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish.steps.comingchanges import CHANGES

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _comes(rows: list[list[str]], parts: list[list[list[str | None]]] | None = None) -> list[str]:
    """The page's own words for rows with these kinds, run in Node."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = (SRC / "flater.js").read_text("utf-8")
    words = code[code.index("const COMES = {") : code.index("function surfaces()")]
    given = json.dumps([[kinds, (parts or [None] * len(rows))[i]] for i, kinds in enumerate(rows)])
    done = run_node(f"{words}console.log(JSON.stringify({given}.map(([kinds, parts]) => comes(kinds, parts))))")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_each_kind_alone_has_its_own_word():
    said = dict(zip(CHANGES, _comes([[kind] for kind in CHANGES])))
    assert said == {
        "change": "Vedtatt endring",
        "add": "Nytt legges til",
        "repeal": "Noe oppheves",
        "heading": "Ny overskrift",
        "starts": "Begynner å gjelde",
        "starts_in_part": "Flere deler begynner å gjelde",
        "ends": "Slutter å gjelde",
        "amending_act": "Endrer andre lover eller forskrifter",
    }


def test_a_row_with_several_kinds_is_not_told_as_one_of_them_and_a_repeal_is_still_said():
    assert _comes([["change", "repeal"], ["add", "change", "heading", "repeal"], ["add", "change"], ["change", "heading"]]) == [
        "Vedtatt endring, noe oppheves",
        "Vedtatt endring, noe oppheves",
        "Vedtatt endring",
        "Vedtatt endring",
    ]


def test_a_repeal_of_one_section_names_it():
    """The real row of kraftledningsregisterloven (law:1927-07-01-1), repealed in part by law:2026-06-19-41. «Oppheves» alone would read as the whole law."""
    assert _comes([["repeal"]], [[["§ 14", None]]]) == ["§ 14 oppheves"]


def test_a_repeal_of_more_or_of_another_part_never_says_that_the_whole_act_goes():
    """The real export has no row for a whole act, and the page's row does not tell it, so no words say it."""
    parts = [[["§ 3-1 a", None], ["§ 6-5", None]], [["III", None]], [["Del B", None], ["§ 1", None]], []]
    said = _comes([["repeal"]] * len(parts), parts)
    assert said == ["Paragrafer oppheves", "En del oppheves", "Deler oppheves", "Noe oppheves"]
    assert not [word for word in said if "Loven" in word or word == "Oppheves"]


def test_an_end_of_sections_names_what_ends_and_only_a_headers_end_is_bare():
    """Real rows: § 1 of forskrift:2026-07-09-1544 and §§ 3 and 4 of forskrift:2006-07-06-883 end. A header that gives a last day names no part."""
    assert _comes([["ends"]] * 3, [[["§ 1", None]], [["§ 3", None], ["§ 4", None]], []]) == [
        "§ 1 slutter å gjelde",
        "Paragrafer slutter å gjelde",
        "Slutter å gjelde",
    ]


def test_the_list_and_the_window_of_a_law_use_these_words():
    assert "comes(c[3], c[6])," in (SRC / "flater.js").read_text("utf-8")
    window = (SRC / "vindu-innhold.js").read_text("utf-8")
    assert '(COMES[c[1]] || "Endres")' in window and "repealed:" not in window
