"""The parts of the new surfaces (issue #1153). They come in over several pull requests and are joined by the last of them;
until then nothing reads them, and nothing is published. What holds for every part is held here from the first one."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
PARTS = {p.name: p.read_text("utf-8") for p in sorted(SRC.iterdir())}
CALLS = ("fetch", "import", "Worker", "EventSource", "WebSocket", "sendBeacon", "importScripts")


def test_no_part_asks_another_service():
    for name, text in PARTS.items():
        for call in CALLS:
            assert not re.search(rf"\b{call}\(\s*[\"'`](?:\w+:)?//", text), f"{call} to another service in {name}"
        assert not re.search(r"\.src\s*=\s*[\"'`](?:https?:)?//|@import|url\(\s*[\"']?(?:https?:)?//", text), name
        assert "claude.ai" not in text and "googleapis" not in text, name


def test_a_part_can_be_read_in_one_sitting():
    """No part is minified or a bundle."""
    for name, text in PARTS.items():
        lines = text.splitlines()
        assert len(lines) < 3000 and sum(map(len, lines)) / len(lines) < 80, name


def test_what_ai_made_says_so_in_words_with_the_model_and_the_date():
    """Rule 4: ``kib`` gives the sign and the words together, and nothing else draws the sign on its own but a table row, whose words stand under the table."""
    marks = PARTS["forslag.js"]
    assert 'kiWords = (when = "28. desember 2026", model = OPUS) => "Laget av KI (" + model + ", " + when + "). Ikke validert"' in marks
    assert re.search(r"kib = \(what, when, model\) => el\(.*kiSign\(what, when, model\), el\(.*kiWords\(when, model\)", marks)
    assert {name for name, text in PARTS.items() if "kiSign(" in text or "kiSign =" in text} == {"forslag.js"}
    assert {name for name, text in PARTS.items() if "kim()" in text} == {"forslag.js", "tabell.js"}
    assert '$("kin").replaceChildren("Det som er merket ", kim(), " er laget eller koblet av KI (" + MIXED' in PARTS["tabell.js"]


def test_what_is_kept_in_the_browser_can_be_deleted_from_the_privacy_page():
    """The button there takes every name that begins with "lovgraf"."""
    for name, text in PARTS.items():
        constants = dict(re.findall(r'\b([A-Za-z_]+) ?= ?"([^"]*)"', text))
        for word, constant in re.findall(r'(?:local|session)Storage\.setItem\(\s*(?:"([^"]+)"|(\w+))', text):
            assert (word or constants[constant]).startswith("lovgraf."), name
