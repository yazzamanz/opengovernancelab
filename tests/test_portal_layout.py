"""The portal's layout on a phone and on office screens, measured in a browser (issue #281).

A small build is exported and opened in Chrome without a window. ``tests/portal_layout.html`` loads each view in frames of
375, 1440, 1920 and 2560 px and writes what it measured.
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
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_care_projection import built  # noqa: F401  (a build with a planning group, whose note is the longest line outside a list)
from test_publish import S1

ROOT = Path(__file__).resolve().parents[1]
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
# Where no browser is found on a person's machine the tests are skipped. In CI they must run: a missing browser there fails.
pytestmark = pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to measure the page")

FRONT, TYPE, SECTION, AREA, KOMMUNE, SEARCH, CONTRIBUTE = VIEWS = [
    "", "service-type/service_type:proving", f"section/{S1}", "service-area/service_area:proving", "service-area-kommune/service_area:proving/0301",
    "search/section/barnehage*", "bidra"]
OFFICE = (1440, 1920, 2560)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="module")
def measured(tmp_path_factory, built) -> dict[tuple[str, int], dict]:  # noqa: F811
    tmp = tmp_path_factory.mktemp("layout")
    database = load(built[0].write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    shutil.copy(ROOT / "tests" / "portal_layout.html", tmp / "dist" / "layout.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp / 'profile'}",
                               "--virtual-time-budget=120000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/layout.html#{quote(json.dumps(VIEWS))}"],
                              capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    found = re.search(r'<pre id="measured">(.*?)</pre>', done.stdout, re.S)
    assert found and found.group(1), done.stderr[-2000:]
    rows = json.loads(html.unescape(found.group(1)))
    assert isinstance(rows, list), rows
    return {(row["hash"], row["width"]): row for row in rows}


def test_no_view_scrolls_sideways_at_any_width(measured):
    assert {key: row["sideways"] for key, row in measured.items() if row.get("sideways", 0) > 0} == {}   # the row of pictures has no page to scroll


@pytest.mark.parametrize("width", OFFICE)
def test_the_page_uses_an_office_screen(measured, width):
    for view in VIEWS:
        assert measured[view, width]["view"] >= 0.9 * width, view


@pytest.mark.parametrize("view", [TYPE, SEARCH])
def test_a_list_stands_in_columns_on_an_office_screen_and_in_one_on_a_phone(measured, view):
    assert [measured[view, width]["columns"] for width in (375, *OFFICE)] == [1, 2, 3, 4]


@pytest.mark.parametrize("width", OFFICE)
def test_a_line_of_running_text_stays_about_a_hundred_characters(measured, width):
    longest = {view: measured[view, width]["longest"] for view in VIEWS}
    assert longest[CONTRIBUTE] > 60, "nothing was measured"
    assert max(longest.values()) <= 105, longest


def test_focus_on_the_content_is_a_line_and_focus_on_a_control_is_a_clear_ring(measured):
    for width in (375, 1920):
        row = measured[TYPE, width]
        assert row["focus"], "the content has no focus after a change of view"
        assert row["focus"]["outline"] == "rgba(0, 0, 0, 0)", "a frame is drawn around the whole content"
        assert "inset" in row["focus"]["shadow"] and "3px" in row["focus"]["shadow"], "nothing shows where the focus is"
        assert row["control"]["style"] == "solid" and row["control"]["width"] == "3px" and row["control"]["colour"] != "rgba(0, 0, 0, 0)"


def test_a_mark_never_stands_flush_against_the_link_before_it(measured):
    """"Ikke validert" stood with no gap after the service's name on the page of a service area."""
    for view in (AREA, KOMMUNE, TYPE):
        gaps = measured[view, 1920]["gaps"]
        assert gaps and set(gaps) == {"8px"}, view


def test_no_two_boxes_in_a_picture_lie_on_top_of_each_other(measured):
    """A document's page put the boxes on one ring however many there were, so they covered each other (issue #309)."""
    pictures = measured["pictures", 0]
    placed = lambda picture: {key: picture[key] for key in ("boxes", "overlaps", "outside")}
    # the most a view can ask for, the centre included: a section's page and a document's page
    assert placed(pictures["section"]) == {"boxes": 30, "overlaps": 0, "outside": 0}
    assert placed(pictures["document"]) == {"boxes": 27, "overlaps": 0, "outside": 0}
    assert [placed(p) for p in pictures["counts"]] == [{"boxes": n + 1, "overlaps": 0, "outside": 0} for n in range(1, 41)]


def test_no_line_in_a_picture_runs_behind_another_box(measured):
    """A line to an outer box ran behind an inner one, so the outer box seemed to hang off it (issue #335)."""
    pictures = measured["pictures", 0]
    assert {n + 1: p["behind"] for n, p in enumerate(pictures["counts"]) if p["behind"]} == {}
    assert (pictures["section"]["behind"], pictures["document"]["behind"]) == (0, 0)


def test_one_kind_of_link_stands_together_on_one_side_of_a_full_picture(measured):
    pictures = measured["pictures", 0]
    assert (pictures["section"]["split"], pictures["document"]["split"]) == (0, 0)


def test_a_long_label_stays_inside_its_box(measured):
    """A label was cut by number of characters, so a bold one of wide letters reached past its box (issue #333)."""
    labels = measured["pictures", 0]["labels"]
    assert labels["texts"] == 8 and labels["past"] == []
    assert labels["whole"] == ["i" * 30, "kort"], "a label that fits its box is not cut"
