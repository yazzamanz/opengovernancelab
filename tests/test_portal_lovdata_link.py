"""The way out to the source (issue #405, persona task P-1): a section's page and a document's page link to the
document at Lovdata by the ELI Lovdata itself gives it, and a section's page links to the section where the data holds an
address for it (issue #411). No address is made up on the page, and the page never fetches one."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
EXPLORER = (SRC / "explorer.js").read_text("utf-8")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")


def test_a_law_and_a_regulation_get_a_link_that_says_it_leads_to_the_whole_document():
    law = render("atLovdata", {"kind": "law", "eli": "https://lovdata.no/eli/lov/2001/01/01/1"})
    assert find(law, "a")[0]["attrs"] == {"href": "https://lovdata.no/eli/lov/2001/01/01/1", "target": "_blank", "rel": "noopener"}
    assert text(law) == "Les hele loven hos Lovdata (lovdata.no). Lovteksten og paragrafene her er lest fra Lovdatas åpne datasett."
    assert text(render("atLovdata", {"kind": "forskrift", "eli": "https://lovdata.no/eli/forskrift/2002/02/02/2"})).startswith("Les hele forskriften hos Lovdata")


@pytest.mark.parametrize("eli", [None, "", "javascript:alert(1)", "https://example.org/eli/lov/2001/01/01/1", "http://lovdata.no/eli/lov/2001/01/01/1",
                                 "https://lovdata.no/eli/lov/2001/01/01/1?x=<script>", "https://lovdata.no.example.org/eli/lov/2001/01/01/1", "/eli/lov/2001/01/01/1"])
def test_only_lovdatas_own_address_becomes_a_link(eli):
    """A document without the ELI, or with anything else in the field, gets no link: nothing is guessed."""
    # the harness prints a node, so "nothing" is given a node of its own to print
    assert render('(d => atLovdata(d) || document.createElement("nothing"))', {"kind": "law", "eli": eli})["tag"] == "nothing"


def test_the_section_page_and_the_document_page_both_show_it_and_no_address_is_built_for_a_section():
    section = EXPLORER[EXPLORER.index("async function section(id)"):EXPLORER.index("async function documentView(")]
    document = EXPLORER[EXPLORER.index("async function documentView("):]
    assert "atLovdata(d, s)," in section and "atLovdata(d)," in document
    assert "https://lovdata.no/" not in EXPLORER, "an address at Lovdata is written out; only the data's own ELI is used"
    for part in SRC.glob("*.js"):
        assert 'fetch("https://lovdata.no' not in part.read_text("utf-8") and "fetch(d.eli" not in part.read_text("utf-8"), part.name


DOC = {"kind": "law", "eli": "https://lovdata.no/eli/lov/2001/01/01/1"}
BOTH = '((d, s) => atLovdata(d, s) || document.createElement("nothing"))'


def test_a_section_with_an_address_in_the_data_links_to_the_section_and_to_the_whole_law():
    line = render("atLovdata", {"__args": [DOC, {"lovdata_url": "https://lovdata.no/lov/2001-01-01-1/§6b", "lovdata_url_built_by": "connector"}]})
    assert [(a["attrs"]["href"], text(a)) for a in find(line, "a")] == [("https://lovdata.no/lov/2001-01-01-1/§6b", "Les paragrafen hos Lovdata"),
                                                                         ("https://lovdata.no/eli/lov/2001/01/01/1", "Les hele loven hos Lovdata")]
    assert "Adressen til paragrafen er satt sammen av prosjektet etter Lovdatas mønster." in text(line), "an address the connector built is said to be built"


@pytest.mark.parametrize("address", ["https://lovdata.no/lov/2001-01-01-1/a5", "https://lovdata.no/forskrift/2002-02-02-2/gdpr/a9", "https://lovdata.no/lov/1814-05-17/§1",
                                     "https://lovdata.no/lov/2001-01-01-1/§3–5", "https://lovdata.no/lov/2001-01-01-1/kapæøå"])
def test_the_place_in_a_sections_address_need_not_be_a_section_sign(address):
    line = render("atLovdata", {"__args": [DOC, {"lovdata_url": address}]})
    assert find(line, "a")[0]["attrs"]["href"] == address


@pytest.mark.parametrize("address", [None, "", "javascript:alert(1)", "http://lovdata.no/lov/2001-01-01-1/§1", "https://example.org/lov/2001-01-01-1/§1", "https://lovdata.no.example.org/lov/2001-01-01-1/§1",
                                     "https://lovdata.no/lov/2001-01-01-1/§1?x=1", "https://lovdata.no/lov/2001-01-01-1/§1#a", 'https://lovdata.no/lov/2001-01-01-1/"><script>', "https://lovdata.no/lov/2001-01-01-1/a b",
                                     "https://lovdata.no/annet/2001-01-01-1/§1", "https://lovdata.no/lov/§1", 5])
def test_a_section_without_an_address_or_with_anything_else_in_the_field_keeps_only_the_whole_law(address):
    line = render("atLovdata", {"__args": [DOC, {"lovdata_url": address}]})
    assert [text(a) for a in find(line, "a")] == ["Les hele loven hos Lovdata"] and "satt sammen" not in text(line)


def test_neither_address_gives_no_line():
    assert render(BOTH, {"__args": [{"kind": "law", "eli": None}, {"lovdata_url": None}]})["tag"] == "nothing"


def test_a_section_the_marks_of_an_eu_act_are_taken_out_of_says_so_and_another_does_not():
    """Issue #502: the operator's decision asks for this line under the text, with a link to the section."""
    either = '((d, s) => marksTakenOut(d, s) || document.createElement("nothing"))'
    section = {"text": "Ord.", "lovdata_url": "https://lovdata.no/lov/2001-01-01-1/a5", "eu_markers_removed": True}
    line = render(either, {"__args": [DOC, section]})
    assert text(line).startswith("Teksten er satt sammen av flere EØS-rettsakter. Merkene for hvilken rettsakt som endret teksten, er tatt bort her.")
    assert [(a["attrs"]["href"], text(a)) for a in find(line, "a")] == [("https://lovdata.no/lov/2001-01-01-1/a5", "Se paragrafen hos Lovdata")]
    assert [text(a) for a in find(render(either, {"__args": [DOC, {"eu_markers_removed": True}]}), "a")] == ["Se hele loven hos Lovdata"]
    assert render(either, {"__args": [DOC, {**section, "eu_markers_removed": False}]})["tag"] == "nothing"
    for part in ("explorer.js", "lab.js", "services.js"):
        assert "sectionText(" in (SRC / part).read_text("utf-8"), part


def test_a_section_with_nothing_but_a_mark_is_not_said_to_lack_text_we_should_have():
    """forskrift 2005-11-30-1347 artikkel 1 is "► M7 M7 ◄" in the pack: no words are missing here (QA on #540)."""
    both = '((d, s) => { const box = document.createElement("div"); box.append(...sectionText(d, s, "Ingen tekst i datagrunnlaget.").filter(Boolean)); return box; })'
    address = {"lovdata_url": "https://lovdata.no/lov/2001-01-01-1/a5"}
    only_a_mark = render(both, {"__args": [DOC, {**address, "text": None, "eu_markers_removed": True, "only_eu_markers": True}]})
    assert text(only_a_mark) == ("Denne paragrafen har ingen ord i Lovdatas datasett, bare merket for en EØS-rettsakt som har endret den. Merket er tatt bort her. Se paragrafen hos Lovdata")
    assert text(render(both, {"__args": [DOC, {**address, "text": None, "eu_markers_removed": False}]})) == "Ingen tekst i datagrunnlaget."
    # "►M1 Vedlegg VII (opphevet) ◄M1" with nothing under it: the mark was in the heading, and that is what the page says
    title_only = text(render(both, {"__args": [DOC, {**address, "text": None, "eu_markers_removed": True, "only_eu_markers": False}]}))
    assert title_only == "Ingen tekst i datagrunnlaget.Overskriften hadde et merke for en EØS-rettsakt. Merket er tatt bort her. Se overskriften hos Lovdata"
    assert text(render(both, {"__args": [DOC, {**address, "text": "Ord.", "eu_markers_removed": True}]})).startswith("Ord.Teksten er satt sammen av flere")


def test_a_text_to_be_followed_only_from_a_later_date_has_a_hint_beside_the_mark():
    """forskrift 2015-07-03-870 artikkel 10: its own list says that MX is an act to be followed from 1 January 2028 (issues #502 and #544)."""
    note = '(s => { const said = laterTextNote(s), box = document.createElement(said ? "div" : "nothing"); if (said) box.append(...said.filter(Boolean)); return box; })'
    said = "►MX og ►MZ viser tekst fra en EØS-rettsakt som kan gjelde først fra en senere dato. Listen over rettsakter i forskriften viser hvilken rettsakt det er."
    for words in ("1. ► MX Næringsmidler kan omsettes ◄ MX", "►MZ | E 407 | 300 | ◄MZ"):
        assert text(render(note, {"__args": [{"text": words}]})) == said
    for words in ("Kjøretøy i klasse M1", "►EØS Norge ◄EØS", None):
        assert render(note, {"__args": [{"text": words}]})["tag"] == "nothing"
    assert "laterTextNote(t)" in EXPLORER


def test_the_note_names_the_act_and_the_date_the_list_gives_and_links_to_the_list():
    """The words of the lists in forskrift 2011-06-06-668: one gives a date for MX, another gives none (issue #544)."""
    note = '(s => { const said = laterTextNote(s), box = document.createElement(said ? "div" : "nothing"); if (said) box.append(...said.filter(Boolean)); return box; })'
    dated = {"mark": "MX", "act": "Forordning (EU) 2025/666", "followed_from": "2027-04-27", "list_id": "outside_text:forskrift:2011-06-06-668:kapittel-2-kapittel-1"}
    row = {"id": "x", "text": "►MX NB: For E 466 ◄MX\n►MZ | E 407 | ◄MZ"}
    shown = render(note, {"__args": [{**row, "later_acts": [dated, {**dated, "mark": "MZ", "act": "Forordning (EU) 2026/196", "followed_from": None}]}]})
    assert [text(p) for p in find(shown, "p")] == [
        "►MX viser tekst fra forordning (EU) 2025/666. Den skal følges i EØS fra 27.4.2027, etter listen over rettsakter i forskriften. Se listen",
        "►MZ viser tekst fra forordning (EU) 2026/196. Listen over rettsakter i forskriften sier ikke fra hvilken dato den skal følges i EØS. Se listen"]
    assert find(shown, "a")[0]["attrs"]["href"] == "#section/outside_text%3Aforskrift%3A2011-06-06-668%3Akapittel-2-kapittel-1"
    half = [text(p) for p in find(render(note, {"__args": [{**row, "later_acts": [dated]}]}), "p")]   # MZ is not in the list: the general words
    assert len(half) == 2 and half[1].startswith("►MX og ►MZ viser tekst fra en EØS-rettsakt som kan gjelde først fra en senere dato.")
    # On the list itself the note is left out, since the list says the same (issue #628): a mark the list explains gives no words at all.
    listed = {"id": dated["list_id"], "text": "►MX Forordning (EU) 2025/666 (skal gjelde / må følges i EØS fra 27. april 2027)", "later_acts": [dated]}
    assert find(render(note, {"__args": [listed]}), "p") == []
    assert [text(p)[:20] for p in find(render(note, {"__args": [{**listed, "text": listed["text"] + "\n►MZ Ukjent"}]}), "p")] == ["►MX og ►MZ viser tek"]   # a mark it does not explain: the general words
