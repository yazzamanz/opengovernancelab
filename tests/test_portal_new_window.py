"""Every link out of the portal opens in a window of its own, and says so (the owner's order, 25 and 26 Dec 2026, issue #710).

``el()`` in core.js makes the portal's links, so it is run with node. The rest is read as text: that no part makes a link past
``el()``, and that the demos, which have pages and scripts of their own, do the same. The battery ``scripts/source_links.mjs`` looks at
the drawn pages, and test_plain_pages.py at every ordinary page of an export.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from ogl_publish.plainpages import STYLE, outward
from test_accessibility_check import NODE
from test_rundskriv_comments_portal import render

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
DEMOS = sorted((ROOT / "site" / "portal" / "demo").glob("*/*.html")) + sorted((ROOT / "site" / "portal" / "demo").glob("*/*.js"))
MARK = re.compile(r'a\[target="_blank"\]::after\s*\{\s*content:\s*"\\00a0↗";\s*content:\s*"\\00a0↗" / " \(åpnes i nytt vindu\)"\s*\}')
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own code")
LINK = '(a => { location.host = "portalen.test"; return el("a", a, "ord"); })'


@needs_node
@pytest.mark.parametrize("href", ["https://kudos.dfo.no/dokument/1", "http://example.org", "HTTPS://example.org/a", "https://portalen.test.example.org/", "https://example.org/?til=portalen.test"])
def test_a_link_to_another_site_opens_in_its_own_window(href):
    assert render(LINK, {"href": href})["attrs"] == {"href": href, "target": "_blank", "rel": "noopener"}


@needs_node
@pytest.mark.parametrize("href", ["#document/law:1", "les/index.html", "/demo/skjenkebevilling/", "https://portalen.test/#lover", "mailto:?subject=x", "blob:https://portalen.test/1", "llms.txt"])
def test_a_link_within_the_portal_stays_in_the_window(href):
    assert render(LINK, {"href": href})["attrs"] == {"href": href}


@needs_node
def test_a_link_with_a_name_of_its_own_says_it_in_the_name():
    assert render(LINK, {"href": "https://example.org/", "aria-label": "Kilde 1: SSB"})["attrs"]["aria-label"] == "Kilde 1: SSB (åpnes i nytt vindu)"
    assert render(LINK, {"href": "#lover", "aria-label": "Lover"})["attrs"]["aria-label"] == "Lover"


def test_no_part_of_the_portal_makes_a_link_past_el():
    for path in (*SRC.glob("*.js"), SRC / "page.html", SRC.parent / "reader.js"):
        code = path.read_text("utf-8")
        assert not re.search(r"""createElement\(["']a["']\)|<a [^>]*href=\\?["'](https?:|\$\{)""", code), path.name


def test_the_demos_open_other_sites_in_their_own_window():
    seen = 0
    for path in DEMOS:
        for link in re.findall(r"""<a [^>]*href=\\?["'](?:https?:|\$\{)[^>]*>""", path.read_text("utf-8")):
            assert "_blank" in link and "noopener" in link, f"{path.parent.name}/{path.name}: {link}"
            seen += 1
    assert seen > 100


def test_the_reader_is_told_on_the_link_everywhere():
    for path in (SRC / "styles.css", *(p for p in DEMOS if p.suffix == ".html")):
        assert MARK.search(path.read_text("utf-8")), path
    assert MARK.search(STYLE) and "åpnes i nytt vindu" in (SRC / "page.html").read_text("utf-8")


def test_an_ordinary_page_leaves_links_within_the_folder_alone():
    page = '<a href="../index.html">inn</a> <a href="https://www.ssb.no/">ut</a>'
    assert outward(page) == '<a href="../index.html">inn</a> <a href="https://www.ssb.no/" target="_blank" rel="noopener">ut</a>' == outward(outward(page))
