"""The pyramid in Utforsk (issue #497): what the page part must keep to.

The data is tested with the API and the reader (test_publish.py, test_portal_reader.py). These tests read the part itself.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from ogl_publish import pyramid
from ogl_publish.portal import page

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
JS = (SRC / "pyramid.js").read_text("utf-8")
EXPLORE = (SRC / "explore.js").read_text("utf-8")


def test_utforsk_has_a_way_from_the_graph_to_the_pyramid_and_back_at_addresses_of_their_own():
    joined = page(ROOT / "site" / "portal")
    assert joined.index("const exploreView") < joined.index("const pyramidView") < joined.index("function route()")
    assert 'const PICTURES = [["utforsk", "Graf"], ["utforsk/pyramide", "Pyramide"]];' in EXPLORE
    assert 'pictures("utforsk")' in EXPLORE and 'pictures("utforsk/pyramide")' in EXPLORE and 'picture === "pyramide"' in EXPLORE


def test_the_pyramid_reads_only_the_builds_own_answer_when_it_is_opened_and_calls_no_other_site():
    assert 'api("/pyramid")' in JS and 'api("/pyramid")' not in EXPLORE   # the graph does not fetch it
    assert "fetch(" not in JS and not re.search(r"https?://", JS)
    assert "innerHTML" not in JS and "insertAdjacentHTML" not in JS and "outerHTML" not in JS


def test_what_ai_wrote_and_what_the_project_worked_out_say_so_where_they_stand():
    assert '"Ikke validert"' in JS and "ikke validert" in JS and "skrevet av KI (" in JS and "aiWrote([n])" in JS
    assert "koblet av KI" in JS and "Det har vi regnet ut." in JS and "Regnet ut av oss:" in JS and "Fakta:" in JS
    assert 'n.tied_by_ai ? el("p"' in JS and "readByModels([n])" in JS   # guidance tied by AI names both models
    assert "koblet av et program" in JS and "Et program har funnet henvisningene" in JS and "· skrevet av KI" in JS   # a program is not called AI, and a service says so in the lists too
    assert "Det betyr ikke at den ikke finnes." in JS   # an empty layer is a gap in what is read, not in the law
    assert "inForceWords(" in JS and "atLovdata(" in JS and "outside(n.url" in JS   # not in force, and the way to the source


def test_the_lists_are_the_way_in_without_a_mouse_and_motion_stops_when_asked():
    assert 'tabindex: "0", role: "application"' in JS and all(f"{key}:" in JS for key in ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Escape"))
    assert '"data-pn": j' in JS and '"data-ps": s.i' in JS and "prefers-reduced-motion: reduce" in JS
    assert 'el("th", {}' not in JS   # every header cell has scope
    assert all(key == "i" or key.startswith("xp-") for key in re.findall(r'\bid: "([^"]+)"', JS))


def test_one_tie_found_by_a_program_marks_the_whole_document_and_is_not_called_ai():
    """The unread tie may be to any of the laws a document names, not only the first; one tied by its publisher alone has no mark."""
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE rundskriv_comment (issuer, rundskriv, document_id, rundskriv_title, document_url, page_url, document_kind, link_basis, review_status)")
    link, found = ("publisher_link", None), ("cited_in_text", "unreviewed")
    for name, document, (basis, status) in (("mixed", "law:1", link), ("mixed", "law:2", found), ("mixed", "law:3", link), ("linked", "law:1", link)):
        db.execute("INSERT INTO rundskriv_comment VALUES ('Etat', ?, ?, ?, 'https://etat.example/', NULL, 'veileder', ?, ?)", (name, document, name, basis, status))
    nodes = {g["node"]["name"]: (g["node"], dict(g["names"])) for g in pyramid._guidance(db).values()}
    mixed, names = nodes["mixed"]
    assert mixed["tied_by_program"] is True and mixed["unreviewed"] is True and "tied_by_ai" not in mixed and names == {"law:1": 1, "law:2": 1, "law:3": 1}
    assert not nodes["linked"][0]["tied_by_program"] and not nodes["linked"][0]["unreviewed"]
