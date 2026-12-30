"""The tab "Det som kommer" of a law or regulation names the adopted rule that by its own text repeals it (issue #1303). The rows are the real ones of
særavgiftsloven of 1933, forvaltningsloven of 1967 and fagskoletilsynsforskriften in the export of 30 December 2026."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
CODE = (SRC / "vindu-innhold.js").read_text("utf-8")
EXCISE = {"id": "law:2026-06-19-41", "in_force_decree": {"date": "2027-01-01", "in_part": False, "state": "ahead"}, "in_force_next": "2027-01-01",
          "short_title": "Særavgiftsloven", "title": "Lov om særavgifter (særavgiftsloven)"}
ADMINISTRATION = {"id": "law:2025-06-20-81", "in_force_next": None, "short_title": "Forvaltningsloven",
                  "title": "Lov om saksbehandlingen i offentlig forvaltning (forvaltningsloven)"}
COLLEGE = {"id": "forskrift:2026-10-26-2162", "in_force_next": "2027-01-01", "short_title": None, "title": "Forskrift om høyere yrkesfaglig utdanning (fagskoleforskriften)"}
EMPTY = "Vi har ikke funnet vedtatte endringer som ennå ikke gjelder."


def _node(code: str) -> Any:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(code)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _says(row: dict[str, Any], today: str = "2026-12-30") -> Any:
    words = CODE[CODE.index("const successor =") : CODE.index("/* Each kind gives:")]
    return _node(f'const num = (s) => Date.parse(s) / 864e5, TODAY = num("{today}"), dn = (s) => s;\n{words}console.log(JSON.stringify(successor({json.dumps(row)})))')


def test_the_new_law_is_named_with_the_day_it_begins():
    assert _says(EXCISE) == {"key": "l2026-06-19-41", "name": "Særavgiftsloven", "head": "En ny lov opphever denne", "own": "Det står i teksten til den nye loven.",
                             "when": "Den begynner å gjelde 2027-01-01.", "ahead": True, "fact": "Særavgiftsloven av 2026, som begynner å gjelde 2027-01-01"}
    college = _says(COLLEGE)
    assert (college["key"], college["name"], college["head"]) == ("f2026-10-26-2162", COLLEGE["title"], "En ny forskrift opphever denne")


def test_a_law_without_a_day_says_that_none_is_set():
    said = _says(ADMINISTRATION)
    assert said["when"] == "Dagen den begynner å gjelde, er ikke fastsatt." and said["ahead"] is True


def test_a_decree_gives_the_day_where_the_header_has_none_and_says_whether_it_is_the_whole():
    decree = {"date": "2027-07-01", "in_part": True, "state": "ahead"}
    assert _says({**ADMINISTRATION, "in_force_decree": decree})["when"] == "Deler av den begynner å gjelde 2027-07-01, etter en egen forskrift."
    assert _says({**ADMINISTRATION, "in_force_decree": {**decree, "in_part": False}})["when"] == "Hele eller deler av den begynner å gjelde 2027-07-01, etter en egen forskrift."


def test_from_the_day_itself_the_new_law_is_not_spoken_of_as_coming():
    said = _says(EXCISE, today="2027-01-01")
    assert said["when"] == "Den begynte å gjelde 2027-01-01." and said["ahead"] is False


def test_a_decree_that_has_set_it_in_force_is_told_of_as_past_and_as_the_decrees_word():
    decree = {"date": "2026-07-01", "in_part": True, "state": "set"}
    said = _says({**ADMINISTRATION, "in_force_decree": decree})
    assert said["when"] == "Deler av den begynte å gjelde 2026-07-01, etter en egen forskrift." and said["ahead"] is False
    assert _says({**ADMINISTRATION, "in_force_decree": {**decree, "in_part": False}})["when"] == "Hele eller deler av den begynte å gjelde 2026-07-01, etter en egen forskrift."


def test_the_facts_say_what_repeals_it_and_only_the_day_the_new_rule_itself_has():
    assert _says(ADMINISTRATION)["fact"] == "Forvaltningsloven av 2025, dagen er ikke fastsatt"
    assert _says(COLLEGE)["fact"] == COLLEGE["title"] + " av 2026, som begynner å gjelde 2027-01-01"
    assert _says(EXCISE, today="2027-01-01")["fact"] == "Særavgiftsloven av 2026, som begynte å gjelde 2027-01-01"
    part = {**ADMINISTRATION, "in_force_decree": {"date": "2027-07-01", "in_part": True, "state": "ahead"}}
    assert _says(part)["fact"] == "Forvaltningsloven av 2025"
    assert '...by.map((b) => ["Oppheves av", b.fact]),' in CODE


def _tab(rp: list[dict[str, Any]], coming: list[Any], same: list[Any] | None = None) -> Any:
    """The tab as the window builds it, with elements as plain text."""
    start = CODE.index('          "kommer",\n')
    tab = CODE[CODE.rindex("[", 0, start) : CODE.index('          "henger",\n')]
    tab = tab[: tab.rindex("[")].rstrip().rstrip(",")
    made = CODE[CODE.index("    const by = (L.rp") : CODE.index("    const first = L.o[")]
    words = CODE[CODE.index("const successor =") : CODE.index("/* Each kind gives:")]
    return _node(
        'const num = (s) => Date.parse(s) / 864e5, TODAY = num("2026-12-30"), dn = (s) => s, say = String, isLaw = true, i = 0, langOf = () => null;\n'
        "const el = (tag, at, ...kids) => kids.flat(9).filter((x) => x != null).join(' ');\n"
        f"const nextLaw = () => {json.dumps(same)}, docOf = (k) => (k === 'l2026-06-19-41' ? 7 : undefined), docRow = (j) => j, rowLink = (j) => 'link to ' + j;\n"
        f"const L = {json.dumps({'rp': rp or None, 'k': coming, 'st': 'in_force'})}, com = L.k;\n{words}{made}"
        f"const t = {tab};\nconsole.log(JSON.stringify([t[2], t[3].flat(9).filter(Boolean).join(' | ')]));")


def test_the_tab_names_the_successor_counts_it_and_does_not_say_that_nothing_comes():
    count, words = _tab([EXCISE], [])
    assert count == 1 and EMPTY not in words
    assert "En ny lov opphever denne link to 7" in words and "Den begynner å gjelde 2027-01-01." in words and "Til da gjelder loven du ser på nå." in words


def test_a_successor_with_the_same_name_is_told_of_once():
    count, words = _tab([EXCISE], [], same=[7, 4748])
    assert count == 1 and "samme navn" not in words
    assert _tab([], [], same=[7, 4748])[0] == 1


def test_a_successor_the_page_has_no_row_for_is_still_named_and_other_changes_stay():
    count, words = _tab([ADMINISTRATION], ["§ 3 endres"])
    assert count == 2 and words.index("Forvaltningsloven") < words.index("§ 3 endres")


def test_nothing_coming_is_said_only_where_nothing_is():
    assert _tab([], []) == [0, EMPTY]
