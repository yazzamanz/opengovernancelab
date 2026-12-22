"""Links whose words can as well mean a section of the document they stand in (issue #313). The texts are Lovdata's."""

from __future__ import annotations

import pytest

from law_graph_agent.own_numbers import names_no_other_document
from law_graph_agent.parser import parse_law_html


def document(dokid: str, legacy: str, title: str, sections: dict[str, str]) -> str:
    articles = "".join(
        f'<article class="legalArticle" data-name="§{n}" id="paragraf-{n}"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ {n}</span></h2>'
        f'<article class="legalP" id="paragraf-{n}-ledd-1">{text}</article></article>' for n, text in sections.items())
    return (f'<html lang="nb"><head><title>{title}</title></head><body><header class="documentHeader"><dl class="data-document-key-info">'
            f'<dd class="dokid">{dokid}</dd><dd class="legacyID">{legacy}</dd><dd class="title">{title}</dd></dl></header>'
            f'<main class="documentBody" id="dokument">{articles}</main></body></html>')


def links(html: str, number: str) -> dict[str, str | None]:
    """The links from one section: where each goes, and its mark."""
    graph = parse_law_html(html)
    nodes = {n["id"]: n for n in graph["nodes"]}
    source = next(n["id"] for n in graph["nodes"] if n["type"] == "section" and n["number"] == number)
    out = {}
    for edge in graph["edges"]:
        if edge["type"] == "HENVISER_TIL" and edge["from"] == source:
            target = nodes[edge["to"]]
            out[f"{target.get('target_law')} § {target.get('target_section')}"] = edge.get("own_section_number")
    return out


TAX = "1999-03-26-14"
# § 3-5 of Stortinget's tax resolution for 2018, forskrift 12 December 2017 no. 2183, as the pack has it.
TAX_RESOLUTION = document("STV/forskrift/2017-12-12-2183", "FOR-2017-12-12-2183", "Stortingsvedtak om skatt", {
    "3-1": "Trinnskatt.", "3-2": "Fellesskatt.", "3-8": "Inntektsskatt.",
    "3-5": f'Person som nevnt i <a href="lov/{TAX}/§2-3">skatteloven § 2-3</a> fjerde ledd, skal av personinntekt fastsatt etter '
           f'<a href="lov/{TAX}/kap12">skatteloven kapittel 12</a> svare skatt til staten med 15 pst. av inntekten. Dersom vedkommende gis fradrag etter '
           f'<a href="lov/{TAX}/§6-71">skatteloven § 6-71</a>, svares skatt til staten etter skattesatsene som følger av <a href="lov/{TAX}/§3-1">§ 3-1</a>, '
           f'<a href="lov/{TAX}/§3-2">§ 3-2</a> og § 3-8.</article><article class="legalP" id="ledd-2">Av inntekt etter bestemmelsene i '
           f'<a href="lov/{TAX}/§10-80">skatteloven § 10-80</a> skal skattyter svare skatt.'})


def test_the_tax_resolutions_own_sections_are_marked_and_the_link_is_not_moved():
    got = links(TAX_RESOLUTION, "3-5")
    assert {k: v for k, v in got.items() if v} == {f"{TAX} § 3-1": "3-1", f"{TAX} § 3-2": "3-2", f"{TAX} § 3-8": "3-8"}
    assert got[f"{TAX} § 2-3"] is None and got[f"{TAX} § 6-71"] is None and got[f"{TAX} § 10-80"] is None


def test_the_funds_acts_list_of_its_own_sections_is_marked():
    """Verdipapirfondloven § 11-7: the links on § 12-1 and § 12-2 go to verdipapirhandelloven."""
    funds = document("NL/lov/2011-11-25-44", "LOV-2011-11-25-44", "Lov om verdipapirfond", {
        "11-4": "x", "12-1": "x", "12-2": "x",
        "11-7": 'Med bøter eller fengsel inntil 1 år straffes den som grovt eller gjentatte ganger forsettlig eller uaktsomt overtrer '
                '<a href="lov/2011-11-25-44/§11-4">§ 11-4</a> første, annet eller fjerde ledd, <a href="lov/2007-06-29-75/§12-1">§ 12-1</a> eller '
                '<a href="lov/2007-06-29-75/§12-2">§ 12-2</a>, SFTR, jf. <a href="lov/2007-06-29-75/§17a-1">verdipapirhandelloven § 17A-1</a>, artikkel 14.'})
    assert {k: v for k, v in links(funds, "11-7").items() if v} == {"2007-06-29-75 § 12-1": "12-1", "2007-06-29-75 § 12-2": "12-2"}


def test_a_number_the_document_does_not_have_is_not_marked():
    html = TAX_RESOLUTION.replace('data-name="§3-2" id="paragraf-3-2"', 'data-name="§3-20" id="paragraf-3-20"').replace(">§ 3-2</span>", ">§ 3-20</span>")
    got = links(html, "3-5")
    assert got[f"{TAX} § 3-2"] is None and got[f"{TAX} § 3-1"] == "3-1"


def test_a_target_the_section_also_names_with_its_law_is_not_marked():
    html = TAX_RESOLUTION.replace("skal skattyter svare skatt.", f'skal skattyter svare skatt, jf. <a href="lov/{TAX}/§3-2">skatteloven § 3-2</a>.')
    got = links(html, "3-5")
    assert got[f"{TAX} § 3-2"] is None and got[f"{TAX} § 3-1"] == "3-1"


@pytest.mark.parametrize("before, after, unnamed", [
    ("etter skattesatsene som følger av § 3-1, ", " og § 3-8.\nAv inntekt etter bestemmelsene i skatteloven § 10-80", True),
    ("gjelder kun følgende bestemmelser i denne forskrift: § 2-1, ", ", § 2-4", True),
    ("Etter regnskapsloven § 3-9 gjelder denne forskriftens ", " og § 5.", True),
    ("skal pensjon etter folketrygdloven § 19-3 omregnes etter ", " tredje ledd.", True),
    # the other document is named: before the list, in the words that open it, after it, or in the sentence with no section since
    ("Reglene i sjøloven § 1 og ", " gjelder.", False),
    ("etter forvaltningsloven § 11, § 11 a om saksbehandlingstid og ", " til 13 f", True),
    ("følgende bestemmelser i aksjeloven gjelder:\n§ 3-1 om aksjekapital\n", " om innskudd", False),
    ("Foretak som er registrert etter ", " eller har tillatelse etter § 2-2 i lov om forvaltning av alternative investeringsfond", True),
    ("virksomhet som er registrert etter ", " og § 2-2 i lov om forvaltning av alternative investeringsfond", False),
    ("Bestemmelsene i åndsverkloven skal, med unntak av ", ", kapittel 2, gjelde", False),
    ("Habilitetsreglene i forvaltningslovens andre kapittel, «Om ugildhet», ", " til § 10, gjelder", False),
    ("etter lov 24. juni 2011 nr. 30 om kommunale helse- og omsorgstjenester m.m. ", " første ledd", False),
    ("godkjenning etter uhl. § 9-2 og ", ".", False),
    ("I lov om vern gjøres følgende endringer:\n§ 8-4 blir nytt syvende ledd.\n", " oppheves.", False),
])
def test_the_words_beside_the_link(before, after, unnamed):
    text = "§ 3-2"
    assert names_no_other_document(before, after) is unnamed, before + text + after
