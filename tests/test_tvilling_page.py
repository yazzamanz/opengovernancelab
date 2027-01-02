"""The page of the new surfaces (issue #1153) is joined from readable parts, asks no other service, and says so when its data does not come."""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.portal import served

from node_script import run_node
from test_portal_layout import Quiet

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"
PAGE, LATER = served(SITE)
PARTS = {p.name: p.read_text("utf-8") for p in (SITE / "src").iterdir()}


def test_the_page_is_whole_and_asks_for_no_script_or_style():
    """Every part is included once (``served`` fails otherwise), and nothing is left for the browser to fetch but data."""
    assert "<!-- include" not in PAGE and {re.sub(r"-[0-9a-f]{10}", "", name) for name in LATER} == {"parts/page.css", "parts/reise.css", "parts/reise.js", "parts/forbedre.css", "parts/forbedre.js"}
    assert not re.search(r"<script[^>]*\bsrc=", PAGE)
    assert re.findall(r'<link[^>]*\brel="stylesheet"[^>]*href="([^"]+)"', PAGE) == [name for name in LATER if name.startswith("parts/page-")]   # its own style (issue #1330)


def test_the_model_is_the_portals_own_file():
    model = (SITE.parent / "portal" / "src" / "sim_model.js").read_text("utf-8")
    assert "<!-- include: portal/sim_model.js -->" in PARTS["page.html"] and PAGE.count(model) == 1 and "sim_model.js" not in PARTS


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


def test_the_logo_leads_to_the_code_and_the_name_to_the_twin():
    """The owner, 29 Dec 2026. The drawing is hidden from screen readers, so the link has a name of its own, which says that a new window opens."""
    brand = PAGE[PAGE.index('<div class="brand">'):PAGE.index("</nav>", PAGE.index('<div class="brand">'))]
    code, name = re.findall(r"<a\s[^>]*>", brand)
    for words in ('href="https://github.com/yazzamanz/opengovernancelab"', 'target="_blank"', 'rel="noopener"', 'aria-label="Åpen kildekode: se koden på GitHub (åpnes i nytt vindu)"'):
        assert words in code, words
    assert name == '<a class="name" href="#tvillingen">'


def test_a_small_flag_beside_the_logo_says_beta():
    """The owner, 1 Jan 2027. It stands outside the name, which a phone hides."""
    brand = PAGE[PAGE.index('<div class="brand">'):PAGE.index("</nav>", PAGE.index('<div class="brand">'))]
    assert re.search(r'Forvaltningstvilling</a>\s*<span class="flag">Beta</span>\s*</div>', brand)
    css = "".join(text for name, text in PARTS.items() if name.endswith(".css"))
    assert not re.search(r"\.flag[^{}]*\{[^}]*display:\s*none", css)


def test_the_page_is_a_page_of_the_portal_and_not_the_draft():
    assert '<html lang="nb">' in PAGE and "Forvaltningstvilling Norge</title>" in PAGE
    assert "claude.ai" not in PAGE


LOOK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), said = {};
  for (const width of [375, 1920]) {
    const page = await browser.newPage({ viewport: { width, height: 800 } }), errors = [], hosts = new Set();
    page.on("pageerror", e => errors.push(e.message));
    page.on("request", r => { if (/^https?:/.test(r.url())) hosts.add(new URL(r.url()).host); });
    await page.goto(process.argv[2] + "#lover");
    await page.waitForTimeout(1500);
    let reached = 0;
    for (let i = 0; i < 5; i++) { await page.keyboard.press("Tab"); reached += await page.evaluate(() => document.activeElement !== document.body); }
    said[width] = { errors, hosts: [...hosts], reached, words: (await page.evaluate(() => document.body.innerText)).trim(), wide: await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), headings: await page.locator("h1:visible").count() };
  }
  console.log(JSON.stringify(said));
  await browser.close();
})();
"""


def test_without_its_data_the_page_says_so_and_nothing_else(tmp_path: Path):
    """What a reader meets when the files do not come: one sentence. No error in the code, no control that does nothing, and no request to anyone else."""
    node = shutil.which("node")
    if not node or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    (tmp_path / "index.html").write_text(PAGE, "utf-8")
    for name, text in LATER.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, "utf-8")
    (tmp_path / "look.js").write_text(LOOK, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([node, str(tmp_path / "look.js"), f"http://127.0.0.1:{server.server_port}/"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 0, done.stderr[-800:]
    for width, said in json.loads(done.stdout).items():
        assert said["errors"] == [] and said["hosts"] == [f"127.0.0.1:{server.server_port}"] and said["wide"] <= 0 and said["reached"] == 0 and said["headings"] == 1, (width, said)
        assert re.sub(r"\s+", " ", said["words"]) == "Forvaltningstvilling Norge Dataene kom ikke fram. Last siden på nytt.", (width, said)
