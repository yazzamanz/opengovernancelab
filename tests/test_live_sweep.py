"""The smaller findings of the live sweep of 27 December 2026 (issue #1046). No network."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ogl_publish import plainpages
from ogl_publish.steps import labcases
from ogl_publish.steps.forms import plain_address
from test_rundskriv_comments_portal import needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
ALTINN = "https://www.altinn.no/skjemaoversikt/finanstilsynet/behandling-av-klientmidler/"
WRAPPED = "https://eur02.safelinks.protection.outlook.com/?url=https%3A%2F%2Fwww.altinn.no%2Fskjemaoversikt%2Ffinanstilsynet%2Fbehandling-av-klientmidler%2F"


def test_a_safe_links_address_is_shown_as_the_address_it_wraps():
    assert plain_address(WRAPPED) == ALTINN
    assert plain_address(WRAPPED + "&data=05%7C02%7Cnoen%40example.org&reserved=0") == ALTINN   # who the e-mail was for is not carried on
    for kept in (ALTINN, "Altinn.no", None, "https://example.org/?url=https%3A%2F%2Fwww.altinn.no%2F", "https://x.safelinks.protection.outlook.com/?url=javascript%3Aalert(1)"):
        assert plain_address(kept) == kept


def test_the_pages_do_not_say_datagrunnlaget_about_what_they_hold():
    for path in sorted(SRC.glob("*.js")):
        assert not re.search(r"(i|fra|utenfor|men) datagrunnlaget", path.read_text("utf-8")), path.name


def test_a_plain_pages_headings_wrap_and_an_empty_corner_is_no_heading():
    assert "h1,h2,h3{overflow-wrap:anywhere}" in plainpages.STYLE   # a long word in a heading widened the page at 375 px
    said = plainpages.table("Vedlikehold", ["", "2025"], [["Areal", "1"]])
    assert '<thead><tr><td></td><th scope="col">2025</th></tr></thead>' in said


@needs_node
def test_regions_with_one_name_are_numbered_and_stay_so_when_the_view_changes():
    code = """(() => { const made = name => { const a = { 'aria-label': name }; return { dataset: {}, getAttribute: k => a[k], setAttribute: (k, v) => { a[k] = v; } }; };
      const all = [made('Forslag fra KI'), made('Annet'), made('Forslag fra KI')]; view.querySelectorAll = () => all;
      numberRegions(); numberRegions(); return el('p', {}, JSON.stringify(all.map(r => r.getAttribute('aria-label')))); })"""
    assert json.loads(text(render(code, {"__args": []}))) == ["Forslag fra KI", "Annet", "Forslag fra KI, nr. 2"]


def test_a_chip_in_lovlab_is_named_by_the_words_on_it():
    view = (SRC / "lab_view.js").read_text("utf-8")
    assert 'class: "lab-name" }, l.label)' in view and '"aria-label": l.label' not in view


def test_a_lab_cases_ai_mark_writes_the_day_as_the_portal_does():
    said = labcases.mark({"generated_by": {"model": "testmodell", "version": "1"}, "written_on": "2026-12-07"})
    assert said == "Skrevet av KI (testmodell 1, 7.12.2026). Ikke validert."   # issue #1081
