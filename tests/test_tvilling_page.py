"""The new surfaces (issue #1153) load nothing from another service, and is joined from readable parts."""

from __future__ import annotations

import re
from pathlib import Path

from ogl_publish.portal import served

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
PAGE, LATER = served(SITE)
PARTS = {p.name: p.read_text("utf-8") for p in (SITE / "src").iterdir()}


def test_the_page_is_whole_and_asks_for_no_script_or_style():
    """Every part is included once (``served`` fails otherwise), and nothing is left for the browser to fetch but data."""
    assert "<!-- include" not in PAGE and LATER == {}
    assert not re.search(r'<script[^>]*\bsrc=|<link[^>]*\brel="stylesheet"', PAGE)


def test_the_page_loads_nothing_from_another_service():
    style = PARTS["stil-ramme.css"] + PARTS["stil-flater.css"]
    assert not re.search(r"@import|url\(\s*[\"']?(?:https?:)?//", style)
    for name, text in PARTS.items():
        for call in ("fetch", "import", "Worker", "EventSource", "WebSocket", "sendBeacon", "importScripts"):
            assert not re.search(rf"\b{call}\(\s*[\"'`](?:\w+:)?//", text), f"{call} to another service in {name}"
        assert not re.search(r"\.src\s*=\s*[\"'`](?:https?:)?//", text), name


def test_a_part_can_be_read_in_one_sitting():
    """No part is minified or a bundle: the lines are short and the parts are few thousand lines at most."""
    for name, text in PARTS.items():
        lines = text.splitlines()
        if name.endswith(".js"):
            assert len(lines) < 2500, name
            assert sum(map(len, lines)) / len(lines) < 80, name


def test_the_page_is_a_page_of_the_portal_and_not_the_draft():
    assert '<html lang="nb">' in PAGE and "Forvaltningstvilling Norge</title>" in PAGE
    assert "claude.ai" not in PAGE
