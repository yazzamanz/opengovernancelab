"""The two ways to give AI capacity on the page "Bidra" (issue #1531): shown together or not at all, and the task names the wish."""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import READER

ROOT = Path(__file__).resolve().parents[1]
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
WISH = {"issue": 7, "title": "Kart <b>", "text": "Finn kommunen i et kart."}
OPEN = {"read_on": "2026-12-31", "cards": [], "giving": {"sponsors": "https://github.com/sponsors/x", "wishes": [WISH]}}
STUB = """<script>const api = async () => { throw new Error("no build here"); };
const stubbed = window.fetch; window.fetch = (at, ...more) => String(at).endsWith("on_the_way.json") ? Promise.resolve(new Response(JSON.stringify(%s), { headers: { "content-type": "application/json" } })) : stubbed(at, ...more);</script>"""
RUN = """<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const frame = document.createElement("iframe"); frame.style.cssText = "width:375px;height:800px"; frame.src = "index.html#bidra"; document.body.append(frame);
const wait = ms => new Promise(r => setTimeout(r, ms));
frame.addEventListener("load", async () => {
  await wait(500);
  const d = frame.contentDocument, card = d.querySelector("#gi-ki-kraft .card"), out = { said: d.getElementById("view").textContent, wide: d.documentElement.scrollWidth, links: [...d.querySelectorAll("#view a")].map(a => a.href) };
  if (card) { out.before = card.querySelector("textarea").offsetHeight; card.querySelector("button").click(); await wait(200); const t = card.querySelector("textarea"); out.task = t.value; out.seen = t.offsetHeight > 0; out.title = card.querySelector("h4").textContent; }
  frame.contentWindow.location.hash = "personvern"; await wait(500);
  out.privacy = [...d.querySelectorAll("#view section")].filter(s => !s.hidden).map(s => s.querySelector("h2").textContent);
  document.getElementById("out").textContent = JSON.stringify(out);
});</script>"""


def _seen(tmp_path: Path, file: object) -> dict:
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed")
    (tmp_path / "index.html").write_text(join(ROOT / "site" / "portal" / "src").replace(READER, STUB % json.dumps(file)), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(html.unescape(found.group(1)))


def test_the_task_names_the_wish_and_no_login_is_asked_for(tmp_path: Path):
    seen = _seen(tmp_path, OPEN)
    assert seen["title"] == "Kart <b>" and seen["before"] == 0 and seen["seen"]   # the words stand as text and are never markup
    assert "Ta sak #7 («Kart <b>»): https://github.com/yazzamanz/opengovernancelab/issues/7." in seen["task"] and "Velg én åpen sak" not in seen["task"] and "AGENTS.md" in seen["task"]
    assert "Ikke del innlogging eller API-nøkkel med oss eller andre." in seen["said"] and "Den endrer aldri fakta, funn eller konklusjoner" in seen["said"]
    assert "https://github.com/sponsors/x" in seen["links"] and "Hvis du gir penger" in seen["privacy"]
    assert seen["wide"] <= 375


@pytest.mark.parametrize("file", [{"read_on": "2026-12-31", "cards": []}, "not the file"])
def test_neither_way_to_give_is_shown_before_it_is_opened(tmp_path: Path, file: object):
    seen = _seen(tmp_path, file)
    assert "Lever en oppgave med kodeagenten din" in seen["said"] and "Velg én åpen sak" not in seen.get("task", "")
    assert not re.search("sponsor|Gi penger|Gi KI-kraft", seen["said"] + " ".join(seen["links"]), re.I) and "Hvis du gir penger" not in seen["privacy"]


def test_the_window_at_tvilling_shows_them_by_the_same_switch():
    window = (ROOT / "site" / "tvilling" / "src" / "om.js").read_text("utf-8")
    part = window[window.index('if (t === "bidra") {'):window.index('h("Meld fra")')]
    assert 'el("div", { hidden: "" })' in part and "if (!f.giving) return;" in part and part.index("if (!f.giving) return;") < part.index("Gi KI-kraft") and "f.giving.sponsors" in part
