"""The heading over the list of kommuner on a service area's page holds no part that is not there. The browser's own
``append`` writes a null as the word "null", and the page showed that word twice over the list."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
# The harness prints one node: the parts are put in a list, with the word the browser would write for a part that is missing.
HEAD = '((...x) => el("ul", {}, kommuneListHead(...x).map(part => el("li", {}, part === null || part === undefined ? "null" : part))))'
ONE = {"id": "line:a", "label": "Barnehage", "year": 2025, "group_id": None}
TWO = {"id": "line:b", "label": "Skolefritid", "year": 2025, "group_id": None}


@needs_node
def test_one_cost_line_gives_the_heading_and_the_words_and_nothing_else():
    parts = find(render(HEAD, {"__args": ["service_area:x", {"cost_lines": [ONE], "links": []}, ONE, 357]}), "li")
    assert [text(p) for p in parts] == ["Kommune for kommune",
                                        "Barnehage, regnskap 2025. 357 kommuner. Rekkefølgen er din egen: tabellen sorterer på det du velger, og vurderer ingenting. En strek betyr at SSB ikke oppgir tallet. Velg en kommune for å se SSBs framskriving av aldersgruppen og kostnaden regnet framover."]


@needs_node
def test_two_cost_lines_give_the_choice_between_them():
    head = render(HEAD, {"__args": ["service_area:x", {"cost_lines": [ONE, TWO], "links": []}, ONE, 12]})
    parts = [text(p) for p in find(head, "li")]
    assert "null" not in parts and len(parts) == 3
    assert parts[1] == "Linje: Barnehage · Skolefritid"
    assert [a["attrs"]["href"] for a in find(head, "a")] == ["#service-area/service_area%3Ax/line%3Ab"]


def test_the_page_puts_the_heading_in_through_the_function():
    services = (SRC / "services.js").read_text("utf-8")
    view = services[services.index("async function serviceAreaView("):services.index("// ---- one kommune:")]
    assert "table.append(...kommuneListHead(id, a, chosen, rows.length), list);" in view


def test_no_part_that_may_be_missing_is_handed_straight_to_the_browsers_own_append():
    """``el`` and ``show`` leave out a null; ``node.append`` and ``node.replaceChildren`` write it as a word."""
    own = re.compile(r"\b(?!view\b)\w+(?:\.\w+|\[\d+\])*\.(?:append|prepend|replaceChildren|after|before)\(")
    found = []
    for path in sorted(SRC.glob("*.js")):
        lines = path.read_text("utf-8").split("\n")
        for number, line in enumerate(lines, 1):
            match = own.search(line)
            if not match or line.lstrip().startswith(("for (const c", "for (const child")):
                continue
            call = line[match.end():]
            for more in lines[number:number + 6]:      # a call that runs over several lines
                if call.count("(") < call.count(")"):
                    break
                call += "\n" + more
            depth, top = 0, []
            for char in call:                          # only what stands at the top of the call, not inside el(...)
                depth += char in "([{"
                depth -= char in ")]}"
                if depth < 0:
                    break
                top.append(char if depth == 0 else " ")
            if re.search(r":\s*null\b", "".join(top)):
                found.append(f"{path.name}:{number}")
    assert found == [], found


def test_the_lab_leaves_out_the_fold_of_older_changes_when_there_are_none():
    lab = (SRC / "lab.js").read_text("utf-8")
    draw = lab[lab.index("changedBody.replaceChildren("):lab.index('windowPick.addEventListener("change"')]
    assert draw.startswith("changedBody.replaceChildren(...[") and "outside.map(changedItem))) : null].filter(part => part));" in draw
