"""A section the data ties to no service area says so on its page (issue #405, persona task P-4), so that the missing
users and cost are not read as "none". The page says what the data holds, and makes no legal reading of the section."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

EXPLORER = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "explorer.js").read_text("utf-8")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
NOTE = '(a => noServiceArea(a) || document.createElement("nothing"))'   # the harness prints a node, so "nothing" gets one


def test_a_section_tied_to_no_service_area_says_so_and_leads_to_the_areas_that_have_figures():
    note = render(NOTE, {"data": []})
    said = text(note)
    assert said.startswith("Paragrafen er ikke koblet til noe tjenesteområde i dataene, så det står ingen brukere og ingen kostnadstall her.")
    assert "koblingene er et utkast" in said
    assert [(a["attrs"]["href"], text(a)) for a in find(note, "a")] == [("#service-areas", "Se tjenesteområdene som har tall")]


def test_the_words_make_no_legal_reading_and_no_claim_about_cost():
    said = text(render(NOTE, {"data": []}))
    for claim in ("generell", "gjelder for alle", "koster ikke", "ingen kostnad ", "0 kr", "saksbehandlingsregel"):
        assert claim not in said, claim


def test_a_section_with_a_service_area_and_a_build_without_service_areas_get_no_such_words():
    assert render(NOTE, {"data": [{"id": "service_area:proving"}]})["tag"] == "nothing"
    assert render(NOTE, None)["tag"] == "nothing"


def test_the_section_page_uses_it_where_the_service_area_would_stand():
    section = EXPLORER[EXPLORER.index("async function section(id)"):EXPLORER.index("async function documentView(")]
    assert "areas.data.map(serviceAreaBlock), caveats(areas)) : noServiceArea(areas)," in section
