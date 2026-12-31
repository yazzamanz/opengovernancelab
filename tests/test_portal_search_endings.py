"""The word search shows other endings of a word apart, and «Finn paragrafen» finds a numbered point and never ends in nothing.

A reader who did nine tasks on the live site on 31 December 2026 searched for «høringsfrist» and did not get utredningsinstruksen
point 3-3, which says «Høringsfristen», and got no answer to «utredningsinstruksen punkt 2-1» in the field for a section. No network.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from node_script import run_node
from test_rundskriv_comments_portal import needs_node

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
FRONT, WAYS = ((SRC / name).read_text("utf-8") for name in ("front.js", "workbench_ways.js"))


def run(code: str):
    return json.loads(run_node(code, check=True, timeout=60).stdout)


@needs_node
@pytest.mark.parametrize("typed, asked", [
    ("høringsfrist", "høringsfrist*"), ("høringsfrist seks uker", "høringsfrist* seks uker"), ("plan- og bygning", "plan- og bygning*"),
    ("barneh*", "barneh*"), ("tid", "tid"), ("2025", "2025"), ("helse-og", "helse-og"),
])
def test_long_words_are_also_asked_for_by_their_beginning(typed, asked):
    line = re.search(r"^const otherEndings = .+;$", FRONT, re.M).group(0)
    assert run(f"{line} console.log(JSON.stringify(otherEndings({json.dumps(typed)})))") == asked


FINDER = WAYS[WAYS.index("const pointAsSection"):WAYS.index("// The field that finds a section by its citation")]
STUBS = """
const enc = encodeURIComponent, docName = (t, s) => s || t, el = (tag, a, ...c) => c.flat(9).join(""), link = (to, name) => "[" + name + "](" + to + ")";
const DOC = { id: "forskrift:2016-02-19-184", title: "Instruks", short_title: "Utredningsinstruksen", in_force_state: "in_force" };
const api = async (path, { q }) => { const m = /^utredningsinstruksen § (.+)$/.exec(q); return { data: { sections: [], documents: m ? [DOC] : [], numbers: m ? [m[1]] : [] } }; };
const everyRow = async () => ({ data: [{ id: "s1", number: "2" }, { id: "s2", number: "kap2-1" }] });
const lawNames = async q => ({ data: q === "utredningsinstruksen" ? [DOC] : [] });
"""


def finder(then: str):
    return run(f"{STUBS}{FINDER}(async () => {then})().then(x => console.log(JSON.stringify(x)))")


@needs_node
@pytest.mark.parametrize("typed", ["punkt 2-1", "pkt. 2-1", "pkt 2-1", "kapittel 2-1", "§ 2-1"])
def test_a_numbered_point_is_found_as_a_section(typed):
    found = finder(f"citedSections({json.dumps('utredningsinstruksen ' + typed)})")["sections"]
    assert [(s["id"], s["document_short_title"]) for s in found] == [("s2", "Utredningsinstruksen")]


@needs_node
@pytest.mark.parametrize("typed, said", [
    ("utredningsinstruksen § 9-9", "ingen paragraf med det nummeret"), ("utredningsinstruksen", "Skriv også nummeret på paragrafen"),
    ("§ 2-1", "Skriv også navnet på loven"), ("qqxx", "Skriv både navnet på loven og nummeret"),
])
def test_when_no_section_is_found_the_page_says_what_is_missing(typed, said):
    q = json.dumps(typed)
    words = " ".join(finder(f"sectionNotFound({q}, (await citedSections({q})).documents)"))
    assert said in words and "(search/section/" in words
    assert ("Åpne Utredningsinstruksen" in words) == typed.startswith("utredningsinstruksen")
