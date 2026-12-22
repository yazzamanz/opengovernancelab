"""Day and night on the portal (issue #316): one set of colour tokens, a toggle in the header, and enough contrast in both.

The tokens are read from ``site/portal/src/styles.css`` as text; the toggle is run in Chrome on the joined page.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CSS = (SRC / "styles.css").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)

TOKEN = re.compile(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\b")
DAY = re.search(r"\n  :root \{(.*?)\n  \}", CSS, re.S).group(1)
NIGHT_SYSTEM = re.search(r':root:not\(\[data-theme="light"\]\) \{(.*?)\n  \} \}', CSS, re.S).group(1)
NIGHT_CHOSEN = re.search(r':root\[data-theme="dark"\] \{(.*?)\n  \}', CSS, re.S).group(1)

# Text on its ground needs 4.5:1 (WCAG 1.4.3). A focus ring and a line in a diagram that carries meaning need 3:1 (1.4.11).
TEXT = [("--ink", "--bg"), ("--ink", "--panel"), ("--ink", "--tint"), ("--ink", "--mark"), ("--soft", "--bg"), ("--soft", "--panel"),
        ("--link", "--bg"), ("--link", "--panel"), ("--accent", "--bg"), ("--on-accent", "--accent"), ("--on-accent", "--accent-strong"),
        ("--ok", "--okbg"), ("--info", "--infobg"), ("--wait", "--waitbg"), ("--warn", "--warnbg"), ("--error", "--bg")]
MARKS = [("--focus", "--bg"), ("--focus", "--panel"), ("--accent", "--panel"), ("--g-henviser", "--bg"), ("--g-endrer", "--bg"),
         ("--g-ut", "--bg"), ("--g-eu", "--bg"), ("--g-skjema", "--bg")]


def _luminance(colour: str) -> float:
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(one: str, other: str) -> float:
    high, low = sorted((_luminance(one), _luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_the_contrast_formula_gives_the_known_ends():
    assert round(contrast("#000000", "#ffffff"), 1) == 21.0 and contrast("#777777", "#777777") == 1.0


def test_night_is_given_twice_with_the_same_values_and_names_every_colour_day_names():
    day, system, chosen = (dict(TOKEN.findall(block)) for block in (DAY, NIGHT_SYSTEM, NIGHT_CHOSEN))
    assert system == chosen and set(day) == set(system) and len(day) > 20
    assert "color-scheme: light" in DAY and "color-scheme: dark" in NIGHT_SYSTEM and "color-scheme: dark" in NIGHT_CHOSEN


@pytest.mark.parametrize("block", [DAY, NIGHT_CHOSEN], ids=["day", "night"])
def test_text_and_marks_have_enough_contrast_in_both_themes(block: str):
    colours = dict(TOKEN.findall(block))
    low = [(a, b, round(contrast(colours[a], colours[b]), 2)) for a, b in TEXT if contrast(colours[a], colours[b]) < 4.5]
    low += [(a, b, round(contrast(colours[a], colours[b]), 2)) for a, b in MARKS if contrast(colours[a], colours[b]) < 3]
    assert not low


def test_no_rule_outside_the_token_blocks_names_a_colour_of_its_own():
    rules = CSS[CSS.index("* { box-sizing"):]
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b(?!\))", re.sub(r"/\*.*?\*/", "", rules, flags=re.S))
    assert "prefers-color-scheme" not in rules


def test_utforsk_follows_the_page_and_does_not_set_a_scheme_of_its_own():
    explore = (SRC / "explore.css").read_text("utf-8")
    assert "color-scheme" not in re.sub(r"/\*.*?\*/", "", explore, flags=re.S) and "light-dark(" in explore
    for shared in ("--ink:", "--soft:", "--accent:", "--focus:", "--warn:", "--tint:"):
        assert shared not in explore


def test_utforsk_has_a_button_of_its_own_that_presses_the_headers():
    script = (SRC / "explore.js").read_text("utf-8")
    assert 'button("tema", "", "hear")' in script and "theme.choose(main); say();" in script


def test_the_header_has_the_button_with_a_place_for_its_sign_and_word():
    page = (SRC / "page.html").read_text("utf-8")
    assert '<button type="button" id="tema" aria-pressed="false"><span aria-hidden="true"></span><span></span></button>' in page
    assert page.index('id="search"') < page.index('id="vis-som"') < page.index('id="tema"') < page.index('<main id="view"')   # in the header, after the search (issue #298)


RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const out = [];
const frame = document.createElement("iframe"); frame.style.cssText = "width:1200px;height:600px"; frame.src = "index.html"; document.body.append(frame);
const read = () => { const d = frame.contentDocument, b = d.getElementById("tema"); return { theme: d.documentElement.dataset.theme || "", pressed: b.getAttribute("aria-pressed"),
  label: b.getAttribute("aria-label"), word: b.textContent, bg: frame.contentWindow.getComputedStyle(d.body).backgroundColor, kept: localStorage.getItem("lovgraf.tema") }; };
let round = 0;
frame.addEventListener("load", () => { setTimeout(() => {
  if (round === 0) { out.push(read()); frame.contentDocument.getElementById("tema").click(); out.push(read()); round = 1; frame.contentWindow.location.reload(); }
  else if (round === 1) { out.push(read()); frame.contentDocument.getElementById("tema").click(); out.push(read()); round = 2; document.getElementById("out").textContent = JSON.stringify(out); }
}, 300); });
</script>
"""


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to press the button")
def test_the_button_switches_keeps_the_choice_over_a_reload_and_switches_back(tmp_path: Path):
    (tmp_path / "index.html").write_text(join(SRC).replace('<script src="reader.js"></script>', ""), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", f"--user-data-dir={tmp_path / 'profile'}",
                           "--virtual-time-budget=20000", "--dump-dom", (tmp_path / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    first, pressed, reloaded, back = json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))
    # A browser without a window says the system is light: the page starts by day, with the button offering night.
    assert first == {"theme": "", "pressed": "false", "label": "Natt: bytt til nattvisning", "word": "☾Natt", "bg": "rgb(255, 255, 255)", "kept": None}
    assert pressed == {"theme": "dark", "pressed": "true", "label": "Dag: bytt til dagvisning", "word": "☀Dag", "bg": "rgb(10, 21, 38)", "kept": "dark"}
    assert reloaded == pressed
    assert back == {**first, "theme": "light", "kept": "light"}
