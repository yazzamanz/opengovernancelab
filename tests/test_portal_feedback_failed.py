"""The reader's report when it cannot be sent: the page says what went wrong and keeps the reader's words. Used in a browser. No network."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
API = """<script>
async function api() { throw new Error("not there"); }
window.answer = null;   // [status, body], or null for no answer at all
const real = window.fetch;
window.fetch = async (path, ...rest) => path !== "/api/feedback" ? real(path, ...rest) : answer ? new Response(JSON.stringify(answer[1]), { status: answer[0] }) : Promise.reject(new TypeError("Failed to fetch"));
</script>"""
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
const frame = document.createElement("iframe"); frame.style.cssText = "width:1300px;height:900px"; frame.src = "index.html#feedback"; document.body.append(frame);
frame.addEventListener("load", async () => {
  await wait(300); const d = frame.contentDocument, w = frame.contentWindow, form = d.getElementById("feedback-form"), out = {};
  for (const [name, answer] of Object.entries({ refused: [502, { error: "GitHub tok ikke imot meldingen. Prøv igjen senere." }], silent: null, short: [400, { error: "Skriv litt mer om hva det gjelder." }] })) {
    w.answer = answer; form.elements.message.value = "Knappen virker ikke";
    form.dispatchEvent(new w.Event("submit", { cancelable: true })); await wait(300);
    const said = d.getElementById("feedback-result");
    out[name] = { says: said.textContent, links: said.querySelectorAll("a").length, kept: form.elements.message.value };
  }
  document.getElementById("out").textContent = JSON.stringify(out);
});
</script>
"""


@pytest.fixture(scope="module")
def sent(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to send the form")
        pytest.skip("Chrome or Chromium is needed to send the form")
    tmp = tmp_path_factory.mktemp("feedback")
    (tmp / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', API), "utf-8")
    (tmp / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=1400,1000", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=15000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, encoding="utf-8", timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


def test_the_page_says_what_the_function_said_when_github_refuses(sent):
    assert "kunne ikke sendes herfra. GitHub tok ikke imot meldingen. Prøv igjen senere. Teksten din står fortsatt i skjemaet." in sent["refused"]["says"]
    assert sent["refused"]["links"] == 1 and sent["refused"]["kept"] == "Knappen virker ikke"


def test_with_no_answer_nothing_is_made_up_about_why(sent):
    assert sent["silent"]["says"].startswith("Meldingen kunne ikke sendes herfra. Teksten din står fortsatt i skjemaet. Du kan også legge den inn selv: ")
    assert "Failed" not in sent["silent"]["says"] and sent["silent"]["links"] == 1 and sent["silent"]["kept"] == "Knappen virker ikke"


def test_a_report_the_function_cannot_take_is_answered_as_before(sent):
    assert sent["short"]["says"] == "Skriv litt mer om hva det gjelder." and sent["short"]["links"] == 0
