"""The full-screen Explore view on the portal (issue #185): what the page part must keep to.

The view's data is tested with the API and the reader (test_publish.py, test_portal_reader.py). These tests read the part
itself: that it is joined into the page and reached at #utforsk, that it asks nothing of another site, that its styles
cannot reach the rest of the page, and that the project's drafts are marked wherever the view shows or hands them on.
"""

from __future__ import annotations

import re
from pathlib import Path

from ogl_publish.portal import page

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
JS = (SRC / "explore.js").read_text("utf-8")
CSS = (SRC / "explore.css").read_text("utf-8")


def test_the_view_is_in_the_page_and_opens_at_its_own_address():
    joined = page(ROOT / "site" / "portal")
    assert "const exploreView" in joined and "#xp{" in joined.replace(" ", "")
    assert '<a href="#utforsk" data-menu="utforsk">Utforsk</a>' in joined
    assert 'if (name === "utforsk") { exploreView.open(args[0]); return; }' in joined and "exploreView.close();" in joined
    # the part is defined before the router that calls it runs
    assert joined.index("const exploreView") < joined.index("function route()")


def test_the_view_reads_only_the_builds_own_answer_and_calls_no_other_site():
    assert 'api("/explore")' in JS
    assert "fetch(" not in JS and "XMLHttpRequest" not in JS and "sendBeacon" not in JS
    assert not re.search(r"https?://", JS + CSS) and "@import" not in CSS


def test_the_views_styles_stay_inside_it():
    body = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    for rule in re.findall(r"([^{}]+)\{", body):
        rule = rule.strip()
        if rule.startswith("@") or re.fullmatch(r"(from|to|[\d.]+%)", rule):
            continue
        for selector in rule.split(","):
            assert selector.strip().startswith("#xp"), selector
    # its element ids are its own: none can be taken for one of the page's
    for key in re.findall(r'\bid: "([^"]+)"', JS) + re.findall(r'\$\("([^"]+)"\)', JS):
        assert key == "xp" or key.startswith(("xp-", "xpg-")) or re.fullmatch(r"[a-z]+", key), key


def test_the_view_builds_its_elements_and_never_writes_markup_from_a_string():
    assert "innerHTML" not in JS and "insertAdjacentHTML" not in JS and "outerHTML" not in JS and "DOMParser" not in JS
    assert "<h1" not in JS and 'el("h1"' in JS


def test_a_draft_service_type_is_marked_wherever_the_view_shows_it_or_hands_it_on():
    assert 'const draft = n => n.unreviewed ? [" ", el("span", { class: "badge" }, "Ikke validert")] : null;' in JS
    assert 'const note = n => n.unreviewed ? "Ikke validert: utkast laget av en AI-sesjon" : "";' in JS
    # in the details, the lists, the table, the keyboard hint, the choice of one service, and what is copied or downloaded
    assert 'n.unreviewed ? svg("tspan", { class: "draft" }, " · ikke validert") : null' in JS   # on the label in the graph too (QA on PR 195)
    # draft() stands in marks(), beside the words on a law not in force (issue #295), and marks() is what the views call
    assert "const marks = n => [draft(n)," in JS and JS.count("marks(n)") >= 4 and "draft(x.n)" in JS and '" · Ikke validert"' in JS and '" (ikke validert)"' in JS
    assert JS.count('"Merknad"') == 2 and "const remarks = n => [note(n), waits(n)]" in JS and JS.count("remarks(n)") == 2
    assert "Utkast til tjenestetype laget av en AI-sesjon. Ingen jurist har vurdert det." in JS


def test_the_view_claims_nothing_it_does_not_have():
    words = re.sub(r'"aria-live": "\w+"', "", JS).lower()  # the attribute that tells a screen reader to read a change is not a claim
    for claim in ("live", "sanntid", "synkronisert", "oppdateres løpende", "prototype"):
        assert not re.search(rf"\b{claim}\b", words), claim
    # a perspective whose data the view does not hold says so, and is not drawn as if it were there
    assert 'value: "storting", disabled: true' in JS and "Ikke med ennå" in JS
    # what the slice is, in the answer's own words, and where it is from; the dates are Lovdata's, named as such
    assert "body.caveats_nb" in JS and "body.provenance" in JS and "licence_verified" in JS
    assert '"Lovdatas filer per " + fmt(dates.laws)' in JS and "ikke fra når filene ble lest" in JS
