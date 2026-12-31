"""The portal's layout on a phone and on office screens, measured in a browser (issue #281).

A small build is exported and opened in Chrome without a window. ``tests/portal_layout.html`` loads each view in frames of
320, 375, 1440, 1920 and 2560 px and writes what it measured.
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


def test_no_picture_has_words_too_small_to_read_on_a_phone(measured):
    """A picture shrank to the phone's width and its words with it, to 5 px (issue #398). A chart of a projection is another
    kind of drawing and is not held here: its words are 10.8 px at 375 px, and larger words run into each other."""
    pictures = [row for view in VIEWS for row in measured[view, 375]["drawings"] if row["kind"] == "graph"]
    assert pictures, "no picture was measured"
    assert [round(row["smallest"], 1) for row in pictures if row["shown"] and row["smallest"] < 12] == []


def test_a_picture_is_drawn_only_where_its_words_can_be_read(measured):
    widths = measured["pictures", 0]["widths"]
    assert {width: row["shown"] for width, row in widths.items()} == {"320": False, "375": False, "906": False, "907": True, "1440": True}
    assert widths["907"]["smallest"] >= 12
    assert round(widths["1440"]["smallest"], 1) == 16.2, "the picture on an office screen is not as it was"   # 1070 px wide, as before


def test_a_page_without_its_picture_keeps_its_lists_and_says_nothing_of_a_picture(measured):
    """The lists hold what the picture shows. Words that only explain the picture go with it, so nothing points at what is not there."""
    phone, office = measured[SECTION, 375], measured[SECTION, 1440]
    graphs = lambda row: [d["shown"] for d in row["drawings"] if d["kind"] == "graph"]
    assert (graphs(phone), phone["pointing"]) == ([False], 0)
    assert (graphs(office), office["pointing"]) == ([True], 1)
    assert phone["lists"] == office["lists"] > 0


def test_the_longest_tag_of_a_section_page_breaks_and_does_not_widen_a_phone(tmp_path):
    """"Type: …, styrer: …" was one unbroken tag, so a section page was up to 107 px wider than a phone (issue #792).

    The build of the other tests has no duty with a type, so the tags stand here as `dutyItem` nests them, with the portal's own words and style."""
    source = ROOT / "site" / "portal" / "src"
    lists = (source / "lists.js").read_text("utf-8")
    words = {name: re.findall(r'\w+: "([^"]*)"', re.search(rf"^const {name} = (\{{.*?\}});", lists, re.M).group(1)) for name in ("DUTY_KINDS", "CHAIN_LEVELS")}
    longest = f"Type: {max(words['DUTY_KINDS'], key=len)}, styrer: {max(words['CHAIN_LEVELS'], key=len)}"
    page = (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>{(source / "styles.css").read_text("utf-8")}</style>'
            f'<main class="wrap"><ul class="list"><li><ul><li class="soft">«Kommunen skal.»<div><span class="tag" id="long">{longest}</span></div>'
            f'<div><span class="tag" id="short">Type: ikke plassert</span></div></li></ul></li></ul></main>')
    (tmp_path / "tags.html").write_text(
        f"""<!doctype html><meta charset="utf-8"><pre id="measured"></pre><script>(async () => {{ const rows = [];
        for (const width of [320, 375]) {{ const f = document.createElement("iframe"); f.style.width = width + "px";
          await new Promise(done => {{ f.onload = done; f.srcdoc = {json.dumps(page).replace("</", "<" + chr(92) + "/")}; document.body.append(f); }});
          const d = f.contentDocument, height = id => d.getElementById(id).offsetHeight;
          rows.push({{ width, sideways: d.documentElement.scrollWidth - d.documentElement.clientWidth, long: height("long"), short: height("short") }}); }}
        document.getElementById("measured").textContent = JSON.stringify(rows); }})();</script>""", "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", f"--user-data-dir={tmp_path / 'profile'}", "--virtual-time-budget=10000",
                           "--dump-dom", (tmp_path / "tags.html").as_uri()], capture_output=True, text=True, timeout=60)
    found = re.search(r'<pre id="measured">(\[.*?\])</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    rows = json.loads(html.unescape(found.group(1)))
    assert [row["sideways"] for row in rows] == [0, 0], rows
    assert all(row["long"] > row["short"] for row in rows), rows   # the long one is on two lines, the short one on one
