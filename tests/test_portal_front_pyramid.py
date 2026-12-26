"""The small pyramid on the front page (the owner, 26 December 2026): what it shows is counted from the data, and it never stands in a reader's way."""

import json
import re
import subprocess
from pathlib import Path

import pytest

from test_accessibility_check import NODE

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
JS, FRONT, PYRAMID, CSS = ((SRC / name).read_text("utf-8") for name in ("front_pyramid.js", "front.js", "pyramid.js", "styles.css"))
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")


def _graph() -> dict:
    """Four laws and what rests on them: one with regulations from three ministries, one with many from one, one that guidance and a service name, one that forms name, and one with a single regulation."""
    nodes, links = [], []

    def add(kind: str, name: str, ministries: list[int], on: tuple[int, ...] = (), **more) -> int:
        nodes.append({"i": len(nodes), "t": kind, "name": name, "m": ministries, **more})
        links.extend((len(nodes) - 1, j) for j in on)
        return len(nodes) - 1

    wide, many, single, guided = add("law", "Vid lov (bokmål)", [0]), add("law", "Stor lov", [1]), add("law", "Liten lov", [1]), add("law", "Lov med veiledning", [2])
    for m in range(3):
        add("forskrift", f"Forskrift {m}", [m], (wide,))
    for k in range(5):
        add("forskrift", f"Stor forskrift {k}", [1], (many,))
    add("forskrift", "Eneste forskrift", [1], (single,))
    for k in range(9):
        add("guidance", f"Veileder {k}", [2], (guided,), unreviewed=True, **({"tied_by_ai": True, "generated_by": {"model": "Modell", "version": "1"}, "read_on": "2026-12-23"} if k < 2 else {}))
    add("service", "Tjeneste", [2], (guided,), unreviewed=True, generated_by={"model": "Modell", "version": "2"}, drafted="2026-12-19")
    formed = add("law", "Lov med skjemaer", [2])
    for k in range(4):
        add("form", f"Skjema {k}", [2], (formed,))
    others = [add("law", f"Lov {k}", [0]) for k in range(6)]
    add("forskrift", "Samlende forskrift", [0], tuple(others))
    up, down = [[] for _ in nodes], [[] for _ in nodes]
    for a, b in links:
        up[a].append(b)
        down[b].append(a)
    return {"nodes": nodes, "up": up, "down": down}


def _run(code: str):
    return json.loads(subprocess.run([NODE, "-e", JS + code], capture_output=True, text=True, check=True).stdout)


@needs_node
def test_what_lights_up_is_counted_in_every_layer_and_said_in_words():
    helpers = "const count = String, day = d => d;"
    found = {h["name"]: h for h in _run(f"{helpers} console.log(JSON.stringify(frontPyramid.highlights({json.dumps(_graph())})))")}
    assert {name: [p["words"] for p in h["parts"]] for name, h in found.items()} == {
        "Vid lov": ["3 forskrifter fra 3 departementer"], "Stor lov": ["5 forskrifter"], "Lov med veiledning": ["9 veiledninger", "1 tjeneste"], "Lov med skjemaer": ["4 skjemaer"], "Samlende forskrift": []}
    assert all(len(h["to"]) == sum(p["n"] for p in h["parts"]) for h in found.values() if h["parts"])   # as many lines as the words say
    # a regulation that rests on many laws is told apart from a law with much under it, and its lines run down to it (the owner, 26 December 2026)
    assert found["Samlende forskrift"]["says"] == "Her er det omvendt: 6 lover møtes i én forskrift." and len(found["Samlende forskrift"]["to"]) == 6
    assert "h.meets ? [other, own] : [own, other]" in JS


@needs_node
def test_a_tie_nobody_has_checked_says_so_with_the_model_and_the_day():
    found = {h["name"]: h["unread"] for h in _run(f"const count = String, day = d => d; console.log(JSON.stringify(frontPyramid.highlights({json.dumps(_graph())})))")}
    assert found.pop("Lov med veiledning") == "Ikke validert: veiledninger koblet av et program og KI (Modell 1, 2026-12-23), tjenester skrevet av KI (Modell 2, 2026-12-19)."
    assert not any(found.values())


@needs_node
def test_the_next_one_turns_towards_the_reader_and_none_is_left_out():
    seen = _run("""const list = [0, 1, 2, 3].map(k => ({ k, last: -1 })), out = []; for (let round = 0; round < 12; round++) { const k = frontPyramid.next(list, h => Math.cos(h.k * 1.5 - round * 0.4)); list[k].last = round; out.push(k); } console.log(JSON.stringify(out));""")
    assert seen[0] == 0 and set(seen) == {0, 1, 2, 3} and all(a != b for a, b in zip(seen, seen[1:]))


def test_the_words_come_first_and_the_data_after():
    assert "requestIdleCallback(fetch_" in JS and "IntersectionObserver" in JS and "fetch(" not in JS and not re.search(r"https?://", JS)
    assert PYRAMID.count('api("/pyramid")') == 1 and "pyramidView.load()" in JS   # read once for both pictures
    assert ".catch(() => box.remove())" in JS
    assert re.search(r"\.fpyr canvas \{[^}]*height: \d+px", CSS) and re.search(r"\.fpyr \.more \{ min-height: 44px", CSS)   # the place is kept, so nothing below it moves


def test_it_stands_still_when_asked_out_of_sight_and_while_someone_is_on_it():
    assert "prefers-reduced-motion: reduce" in JS and "moving = !still()" in JS and "bevegelsen" not in JS and all(f'"{on}"' in JS for on in ("pointerenter", "pointerleave", "focusin", "focusout"))
    assert "moving && seen && !document.hidden && !canvas.closest(\"[inert]\")" in JS and "if (!canvas.isConnected) { left(); return; }" in JS


def test_pressing_it_opens_the_pyramid_and_a_phone_still_begins_with_the_role():
    assert JS.count('href: "#utforsk"') == 2 and '"aria-hidden": "true"' in JS
    assert FRONT.index("small && small.beside") < FRONT.index("own ? null : roleChoice(role)") < FRONT.index("small && !small.beside")
    assert "openableSources(" in JS
