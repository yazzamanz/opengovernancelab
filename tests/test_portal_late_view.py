"""A view whose data comes late never draws over the page the reader has moved to (issue #1045).

A small build is exported and used in Chrome. A view is opened, its data is held back, the reader moves to another page, and
the data is let go. The second page must stand as it was: the address, the title, the content, the foot and the list of pages seen.
"""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_portal_layout import CHROME, Quiet
from test_publish import make_build

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
SHARE = (SRC / "share.js").read_text("utf-8")
needs_chrome = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to use the page")

NAMES = re.findall(r'^    (?:: |const go = )?name === "([\w-]+)" \?', SHARE.replace("  const go = name", "    : name"), re.M)
SECTION, LAW = "section:2001-01-01-1:paragraf-1", "law:2001-01-01-1"
# What stands after the name, where the view asks for one thing. The rest of the addresses are opened as they are.
WITH = {
    "changed-doc": [LAW], "document": [LAW], "duties-doc": [LAW], "screening-doc": ["screening/" + LAW], "section": [SECTION], "konsekvens": ["", SECTION],
    "kommune": ["", "0301"], "kommune-lokalt": ["0301"], "for": ["kommuneleder"], "lab": ["", SECTION, "felt", "scenario/x"], "search": ["section/prøving"], "service-type": ["service_type:proving"],
    "arbeidsbenk": ["0301", "skjema", "paragraf", "paragraf/" + SECTION, "stortinget", "naering", "bedrift", "innbygger", "innbygger/service_type:proving", "motet", "jurist", "jurist/" + LAW, "departement"],
    "service-types": ["", "stat"], "simnorge": ["", "gulvet", "ressurser"], "eu-act": ["32016R0679"], "farekart": ["", "0301"], "folkevalgt": ["", "0301"],
}
ADDRESSES = [name + ("/" + rest if rest else "") for name in NAMES for rest in WITH.get(name, [""])]
OF_THE_ISSUE = ("kommune/0301", "section/" + SECTION, "arbeidsbenk/paragraf", "lab/" + SECTION, "duties")


@pytest.fixture(scope="module")
def used(tmp_path_factory) -> dict:
    tmp = tmp_path_factory.mktemp("late")
    export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", ROOT / "site" / "portal")
    page = (ROOT / "tests" / "portal_late_view_run.html").read_text("utf-8").replace("/*addresses*/[]", json.dumps(ADDRESSES))
    (tmp / "dist" / "run.html").write_text(page, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def part(name: str) -> dict:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / name}",
                               "--virtual-time-budget=200000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html?part={name}"], capture_output=True, text=True, timeout=180)
        found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
        assert found, done.stderr[-2000:]
        out = json.loads(html.unescape(found.group(1)))
        assert "error" not in out, out["error"]
        return out

    try:
        with ThreadPoolExecutor(3) as pool:
            fetched, late, unguarded = pool.map(part, ("fetched", "late", "unguarded"))
    finally:
        server.shutdown()
        server.server_close()
    return {"fetched": fetched["fetched"], "form": fetched["form"], "late": late["late"], "unguarded": unguarded["unguarded"]}


@needs_chrome
@pytest.mark.parametrize("first", ["section/" + SECTION, "horinger"])
def test_a_fetch_that_comes_late_leaves_the_page_the_reader_moved_to(used, first):
    seen = used["fetched"][first]
    assert seen["held"] and seen["waited"] == "Henter …"   # the first view was truly on its way
    assert seen["before"]["hash"] == "#tilgjengelighet" and "Tilgjengelighetserklæring" in seen["before"]["heading"]
    assert seen["after"] == seen["before"]


@needs_chrome
def test_no_address_of_the_page_draws_after_the_reader_has_left_it(used):
    assert len(NAMES) > 50 and set(used["late"]) == set(ADDRESSES)
    assert {first: seen for first, seen in used["late"].items() if seen["drawn"] or seen["moved"]} == {}


@needs_chrome
def test_without_the_guard_the_same_run_sees_the_late_views(used):
    """The run above finds the fault when it is there: with the guard turned off, the views of the issue draw over the page."""
    drew = {first for first, seen in used["unguarded"].items() if seen["drawn"] and seen["moved"]}
    assert set(OF_THE_ISSUE) <= drew, sorted(set(OF_THE_ISSUE) - drew)


@needs_chrome
def test_a_view_on_its_way_still_comes_above_the_form_and_leaves_the_keyboard_there(used):
    form = used["form"]
    assert form["hash"] == "#feedback" and form["heading"] and form["heading"] != "Tilgjengelighetserklæring"
    assert form["focus"] == ["feedback-message", "feedback-message"]
