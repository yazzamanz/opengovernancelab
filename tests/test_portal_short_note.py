"""The note a reader copies: short first, with the figures, the marks and the source, and the whole page as a second choice
(issue #463). A small build is exported and the two buttons are pressed in Chrome. No network.
"""

from __future__ import annotations

import functools
import html
import json
import re
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_kommune import needs_chrome
from test_portal_layout import CHROME, Quiet
from test_publish import make_build

ROOT = Path(__file__).resolve().parents[1]
PAGES = {"care": "service-area-kommune/service_area:proving/0301", "kommune": "kommune/0301", "area": "service-area/service_area:proving",
         "section": "section/section:2001-01-01-1:paragraf-1", "lab": "lab/section:2001-01-01-1:paragraf-1", "type": "service-type/service_type:proving",
         "duties": "duties-doc/law:2001-01-01-1", "forms": "forms", "changes": "changes"}


@pytest.fixture(scope="module")
def notes(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("notes")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_short_note_run.html", tmp / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html#{quote(json.dumps(PAGES))}"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


@needs_chrome
@pytest.mark.parametrize("page", PAGES)
def test_the_short_note_is_short_and_carries_its_heading_and_source(notes, page):
    short = notes[page]["short"]
    assert len(short) <= 1500 and short.startswith("# ")
    assert "Lovgraf Norge, et privat initiativ: http" in short and "ikke en juridisk vurdering" in short
    assert "Les dette først" not in short and "Kjenner du fagfeltet" not in short and "undefined" not in short


@needs_chrome
@pytest.mark.parametrize("page", ["care", "kommune", "type", "duties"])
def test_a_page_marked_as_a_draft_gives_a_note_with_the_marks_once_under_the_heading(notes, page):
    lines = [line for line in notes[page]["short"].split("\n") if line]
    assert lines[1].startswith("[Første utkast]") and not lines[2].startswith("[Første utkast]")


@needs_chrome
def test_the_care_note_begins_with_the_figures_and_keeps_what_they_do_not_say(notes):
    short = notes["care"]["short"]
    first = next(line for line in short.split("\n") if line.startswith("- "))
    assert re.search(r"\d+ i 20\d\d", first) and "SSBs hovedalternativ" in first
    assert "netto" in short and "[utregning, ikke budsjettprognose]" in short
    assert "Tallene sier ikke hva loven krever." in short and "innsparing" not in short


@needs_chrome
def test_a_chart_goes_into_the_whole_note_with_its_values(notes):
    whole = notes["care"]["all"]
    charts = [line for line in whole.split("\n") if line.endswith("nasjonal vekst i parentes.")]
    assert charts and all(re.search(r"20\d\d: \d", line) for line in charts)
    assert "Linjen er SSBs hovedalternativ" not in whole and charts[0] in notes["care"]["allHtml"].replace("\xa0", " ").replace("&nbsp;", " ")


@needs_chrome
def test_a_table_keeps_its_column_names_and_a_cut_is_told(notes):
    assert "Tjenesteområde | Netto | Andel av netto driftsutgifter" in notes["kommune"]["short"]
    assert "<th>Netto</th>" in notes["kommune"]["shortHtml"].replace(' xmlns="http://www.w3.org/1999/xhtml"', "")
    assert "Skjema | Etat" in notes["forms"]["all"]   # the heads that sort are buttons, and still names
    for page in PAGES:
        if "til. Resten" in notes[page]["short"]:
            assert re.search(r"Og \d+ rad(er)? til\. Resten står på siden\.", notes[page]["short"])


@needs_chrome
def test_the_whole_page_is_still_there_as_the_second_choice(notes):
    assert all(len(notes[page]["all"]) > len(notes[page]["short"]) for page in PAGES)
    assert "Om dataene:" in notes["care"]["all"] and "data-short" not in notes["care"]["allHtml"]
