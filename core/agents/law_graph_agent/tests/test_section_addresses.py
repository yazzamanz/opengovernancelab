"""A section's address at Lovdata, built only from what the pack file states (issue #411). No request goes to lovdata.no."""

import os
import re
import tarfile
from html import unescape
from pathlib import Path

import pytest

from law_graph_agent.parser import parse_law_html

BASE = '<base href="https://lovdata.no/" />'


def document(dokid: str, *articles: str, base: str = BASE, refid: str | None = None) -> str:
    refid = dokid.partition("/")[2] if refid is None else refid
    legacy = ("LOV-" if "/lov/" in dokid else "FOR-") + dokid.rsplit("/", 1)[1]
    return (f'<html lang="nb"><head><title>Prøving</title>{base}</head><body><header><dl class="data-document-key-info">'
            f'<dt class="legacyID">Datokode</dt><dd class="legacyID">{legacy}</dd><dt class="dokid">DokumentID</dt><dd class="dokid">{dokid}</dd><dt class="title">Tittel</dt><dd class="title">Prøving</dd>'
            f'<dt class="refid">RefID</dt><dd class="refid">{refid}</dd></dl></header><main class="documentBody">{"".join(articles)}</main></body></html>')


def article(path: str | None, name: str, anchor: str) -> str:
    own = f' data-lovdata-URL="{path}"' if path else ""
    return (f'<article class="legalArticle"{own} data-name="{name}" id="{anchor}"><h3 class="legalArticleHeader">'
            f'<span class="legalArticleValue">{name}</span></h3><article class="legalP" id="{anchor}-ledd-1">Tekst.</article></article>')


def addresses(html: str) -> list[str | None]:
    sections = [n for n in parse_law_html(html, source="x.xml", validate=True)["nodes"] if n["type"] == "section"]
    assert all(n.get("lovdata_url_built_by") == ("connector" if "lovdata_url" in n else None) for n in sections)
    return [n.get("lovdata_url") for n in sections]


def test_a_law_a_regulation_and_a_section_with_a_letter():
    law = "NL/lov/2001-01-01-1"
    assert addresses(document(law, article(f"{law}/§6", "§6", "paragraf-6"), article(f"{law}/§6b", "§6b", "paragraf-7"))) == [
        "https://lovdata.no/lov/2001-01-01-1/§6", "https://lovdata.no/lov/2001-01-01-1/§6b"]
    for folder in ("SF", "DEL"):  # the folder is in the DokumentID, not in the address the packs link by
        regulation = f"{folder}/forskrift/2002-02-02-2"
        assert addresses(document(regulation, article(f"{regulation}/§1-2", "§1-2", "p-1"))) == ["https://lovdata.no/forskrift/2002-02-02-2/§1-2"]


def test_the_place_is_lovdatas_own_and_not_made_from_the_number():
    law = "NL/lov/1814-05-17"
    assert addresses(document(law, article(f"{law}/gdpr/a9", "a9", "p-1"))) == ["https://lovdata.no/lov/1814-05-17/gdpr/a9"]


def test_an_address_two_sections_share_is_given_to_neither():
    law = "NL/lov/2001-01-01-1"
    assert addresses(document(law, article(f"{law}/a1", "a1", "del-1-a-1"), article(f"{law}/a1", "a1", "del-2-a-1"), article(f"{law}/§2", "§2", "p-2"))) == [
        None, None, "https://lovdata.no/lov/2001-01-01-1/§2"]


@pytest.mark.parametrize(("path", "more"), [
    (None, {}), ("NL/lov/2001-01-01-1/", {}), ("NL/lov/1999-01-01-1/§1", {}),
    ("NL/lov/2001-01-01-1/§1", {"base": ""}), ("NL/lov/2001-01-01-1/§1", {"base": '<base href="https://example.org/" />'}),
    ("NL/lov/2001-01-01-1/§1", {"refid": ""}), ("NL/lov/2001-01-01-1/§1", {"refid": "lov/1999-01-01-1"}),
])
def test_no_address_when_the_file_does_not_state_every_part_or_they_disagree(path, more):
    assert addresses(document("NL/lov/2001-01-01-1", article(path, "§1", "paragraf-1"), **more)) == [None]


def part(path: str | None, anchor: str, heading: str, inside: str = "") -> str:
    """A chapter or a part of an act without section markup: its words stand in ledd right under its heading."""
    own = f' data-lovdata-URL="{path}"' if path else ""
    return f'<section class="section"{own} id="{anchor}"><h2>{heading}</h2><article class="legalP" id="{anchor}-ledd-1">Tekst.</article>{inside}</section>'


def test_a_section_made_from_a_chapter_or_a_part_has_the_address_the_file_states_for_it():
    """Issue #580. A chapter inside a chapter has its own, and one the file gives no path has none."""
    act = "SF/forskrift/2002-02-02-2"
    inner = part(f"{act}/KAPITTEL_1-3", "kapittel-1-kapittel-3", "Kapittel 3. Kart")
    assert addresses(document(act, part(f"{act}/KAPITTEL_1", "kapittel-1", "Kapittel 1. Mål", inner), part(None, "kapittel-2", "Kapittel 2. Rest"))) == [
        "https://lovdata.no/forskrift/2002-02-02-2/KAPITTEL_1", "https://lovdata.no/forskrift/2002-02-02-2/KAPITTEL_1-3", None]


def test_an_address_two_parts_share_is_given_to_neither_also_when_one_of_them_becomes_no_section():
    act = "SF/forskrift/2002-02-02-2"
    two = part(f"{act}/KAPITTEL_1", "del-1-kapittel-1", "Kapittel 1. Mål") + part(f"{act}/KAPITTEL_1", "del-2-kapittel-1", "Kapittel 1. Kart")
    assert addresses(document(act, two, part(f"{act}/KAPITTEL_2", "kapittel-2", "Kapittel 2. Rest"))) == [None, None, "https://lovdata.no/forskrift/2002-02-02-2/KAPITTEL_2"]
    empty = f'<section class="section" data-lovdata-URL="{act}/KAPITTEL_1" id="tom"><h2>Kapittel 1. (Opphevet)</h2></section>'  # no words: no section is made of it
    assert addresses(document(act, part(f"{act}/KAPITTEL_1", "kapittel-1", "Kapittel 1. Mål"), empty)) == [None]


def test_a_section_with_its_own_markup_has_the_same_address_with_a_chapter_around_it():
    """The chapter's address is not given to the section in it, and the section keeps its own."""
    law = "NL/lov/2001-01-01-1"
    around = f'<section class="section" data-lovdata-URL="{law}/KAPITTEL_1" id="kapittel-1"><h2>Kapittel 1. Mål</h2>{article(f"{law}/§6", "§6", "paragraf-6")}</section>'
    assert addresses(document(law, around)) == addresses(document(law, article(f"{law}/§6", "§6", "paragraf-6"))) == ["https://lovdata.no/lov/2001-01-01-1/§6"]


def test_the_form_is_the_one_the_laws_pack_links_to_its_own_sections_by():
    """RefID and the article's place, put together, are the packs' own links to sections: thousands of them, letters too."""
    pack = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    if not pack.is_file():
        pytest.skip("NLOD pack not available")
    own, links = set(), set()
    with tarfile.open(pack) as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            text = archive.extractfile(member).read().decode("utf-8")
            assert BASE in text, member.name
            dokid, refid = (re.search(rf'<dd class="{name}">([^<]+)</dd>', text).group(1) for name in ("dokid", "refid"))
            assert dokid.partition("/")[2] == refid, member.name
            own |= {f"{refid}/{unescape(p)}" for p in re.findall(rf'data-lovdata-URL="{re.escape(dokid)}/([^"]+)"', text)}
            links |= {unescape(h) for h in re.findall(r'href="(lov/[^"/]+/§[^"/]+)"', text)}
    found = links & own
    assert len(found) > 5000 and len(found) > 0.9 * len(links), f"{len(found)} of {len(links)}"
    assert any(re.search(r"\d[a-z]$", link) for link in found)
