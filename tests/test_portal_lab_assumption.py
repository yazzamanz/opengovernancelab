"""Lovlab's calculator starts empty and keeps the reader's choice in the address (issue #460).

It opened with -5 %, a cut nobody had chosen, and the choice was gone after a reload. A small build is exported and used in
Chrome (``portal_lab_run.html``). No network."""

from __future__ import annotations

import functools
import html
import json
import os
import re
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_layout import CHROME, Quiet
from test_publish import make_build

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("lab")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    areas = json.loads((tmp / "dist" / "data" / "service_areas.json").read_text("utf-8"))["areas"]
    section = next(s["section_id"] for a in areas if a["cost_lines"] for s in a["sections"])
    page = (ROOT / "tests" / "portal_lab_run.html").read_text("utf-8").replace("#LAB", "#lab/" + section.replace(":", "%3A"))
    (tmp / "dist" / "run.html").write_text(page, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(html.unescape(found.group(1)))
    assert "error" not in out, out["error"]
    return out


def test_no_number_is_filled_in_for_the_reader(used):
    fresh = used["fresh"]
    assert fresh["percent"] == "" and fresh["results"] == [] and fresh["says"].startswith("Skriv en prosent") and fresh["hash"].count("/") == 1


def test_the_choice_stands_in_the_address_and_a_link_shows_the_same_figures(used):
    chosen, again = used["chosen"], used["again"]
    assert len(chosen["results"]) == 2 and "2,5 %" in chosen["results"][0] and "/2.5/" in chosen["hash"] and chosen["hash"].endswith("/" + chosen["kommune"])
    assert again == chosen


def test_an_emptied_or_wild_number_gives_no_result(used):
    assert used["emptied"]["results"] == [] and "2.5" not in used["emptied"]["hash"]
    assert used["wild"]["results"] == [] and "mellom −100 og 100" in used["wild"]["says"]


def test_an_unknown_line_in_the_address_is_told_and_gives_no_figures_for_another_line(used):
    odd = used["oddLine"]
    assert "Vi fant ikke linjen i regnskapet som står i lenken (x)." in odd["says"] and odd["results"] == [] and "/x/4/" in odd["hash"]
    assert len(used["lineChosen"]["results"]) == 2 and "/x/" not in used["lineChosen"]["hash"]


def test_an_unknown_kommune_in_the_address_is_told_and_gives_no_figures_for_the_country(used):
    odd = used["oddKommune"]
    assert "Vi fant ikke kommunen i lenken (9999)." in odd["says"] and odd["results"] == [] and odd["hash"].endswith("/4/9999")
    assert len(used["countryChosen"]["results"]) == 1 and "9999" not in used["countryChosen"]["hash"]


def test_a_percent_that_cannot_be_read_is_told(used):
    assert "Vi kunne ikke lese prosenten i lenken (abc)." in used["oddPercent"]["says"] and used["oddPercent"]["results"] == []
    assert used["percentWritten"]["results"] and used["percentWritten"]["hash"].endswith("/3")


def test_an_address_typed_with_plain_colons_keeps_the_choice(used):
    assert used["plainAddress"]["hash"].endswith("/3")


def test_a_kommune_chosen_before_the_percent_is_kept(used):
    assert "/-/" in used["noPercent"]["hash"] and used["noPercentAgain"] == used["noPercent"] and used["noPercent"]["results"] == []
