"""The new surfaces (issue #1153) load nothing from another service, and every part the page names is there."""

from __future__ import annotations

import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
HTML = (PAGE / "index.html").read_text("utf-8")
STYLE = (PAGE / "tvilling.css").read_text("utf-8")
SCRIPTS = {p.name: p.read_text("utf-8") for p in PAGE.glob("*.js")}


def test_every_part_the_page_names_is_there():
    named = re.findall(r'<script[^>]*\bsrc="([^"]+)"', HTML) + re.findall(r'<link[^>]*\bhref="([^"]+)"', HTML)
    assert {"tvilling.js", "sim.js", "tvilling.css"} <= set(named)
    assert [n for n in named if not (PAGE / n).is_file()] == []


def test_the_page_loads_nothing_from_another_service():
    assert not re.search(r"@import|url\(\s*[\"']?(?:https?:)?//", STYLE)
    for name, text in SCRIPTS.items():
        for call in ("fetch", "import", "Worker", "EventSource", "WebSocket", "sendBeacon", "importScripts"):
            assert not re.search(rf"\b{call}\(\s*[\"'`](?:\w+:)?//", text), f"{call} to another service in {name}"
        assert not re.search(r"\.src\s*=\s*[\"'`](?:https?:)?//", text), name


def test_the_page_is_a_page_of_the_portal_and_not_the_draft():
    assert '<html lang="nb">' in HTML and "Forvaltningstvilling Norge</title>" in HTML
    assert "claude.ai" not in HTML + "".join(SCRIPTS.values())
