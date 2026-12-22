"""Two EU acts linked with the same words in one document are two references (issue #360). The texts of the laws are Lovdata's."""

from __future__ import annotations

from law_graph_agent.parser import GraphBuilder, parse_law_html
from test_same_words_two_laws import document

# Lov om forvaltning av alternative investeringsfond §§ 6-9 and 9-6, as the pack has them: "23" is article 23 of
# directive 2011/61/EU in the first and of the ELTIF regulation in the second.
FUND_6_9 = ('Forvalteren skal sørge for at eventuelle gjenværende investorer i fondet mottar informasjon som nevnt i <a href="eu/32011l0061/a22">'
            'artikkel 22</a> og <a href="eu/32011l0061/a23">23</a> i Europaparlamentets og rådets direktiv <a href="eu/32011l0061">2011/61/EU</a>.')
FUND_9_6 = ('<a href="eu/32013r0345/a5">EuVECA-forordningen artikkel 5</a>, <a href="eu/32013r0345/a7">7</a>, <a href="eu/32013r0345/a12">12</a> til 14a og '
            '<a href="eu/32013r0346/a5">EuSEF-forordningen artikkel 5</a>, <a href="eu/32013r0346/a7">7</a>, '
            '<a href="eu/32015r0760/a4">ELTIF-forordningen artikkel 4</a>, <a href="eu/32015r0760/a13">13</a>, <a href="eu/32015r0760/a15">15</a>, '
            '<a href="eu/32015r0760/a23">23</a> til <a href="eu/32015r0760/a25">25</a>')
# Legemiddelforskriften §§ 6-1 and 15-6a: "vedlegg II" is an annex to the EEA Agreement in the first and to regulation 536/2014 in the second.
MEDICINE_6_1 = 'gjelder som forskrift med de tilpasninger som følger av <a href="avtale/avt-1992-05-02-1-v2">vedlegg II</a>, protokoll 1 til avtalen'
MEDICINE_15_6A = ('forordning <a href="eu/32022r2239">(EU) 2022/2239</a>, gjelder som forskrift med de tilpasninger som følger av '
                  '<a href="eu/32014r0536/vedleggII">vedlegg II</a>, protokoll 1 til avtalen')


def fund_act(sections: dict[str, str]) -> str:
    return document("NL/lov/2014-06-20-28", "LOV-2014-06-20-28", "Lov om forvaltning av alternative investeringsfond", sections)


def links(html: str, number: str, source: str) -> list[tuple[str, str]]:
    """What each link of a section says it goes to, and the address of the node it landed on (its id when that is no reference)."""
    graph = parse_law_html(html, source=source, validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    section = next(n["id"] for n in graph["nodes"] if n["type"] == "section" and n["number"] == number)
    return [(e["evidence"], nodes[e["to"]].get("href") or e["to"]) for e in graph["edges"] if e["type"] == "HENVISER_TIL" and e["from"] == section]


def test_article_23_of_two_eu_acts_are_two_references():
    found = links(fund_act({"6-9": FUND_6_9, "9-6": FUND_9_6}), "9-6", "nl-20140620-028.xml")
    assert ("eu/32015r0760/a23", "eu/32015r0760/a23") in found
    assert [said for said, landed in found if said != landed] == []


def test_annex_ii_of_an_eu_act_is_not_annex_ii_of_the_eea_agreement():
    html = document("SF/forskrift/2009-12-18-1839", "FOR-2009-12-18-1839", "Forskrift om legemidler", {"6-1": MEDICINE_6_1, "15-6a": MEDICINE_15_6A})
    assert ("eu/32014r0536/vedleggII", "eu/32014r0536/vedleggII") in links(html, "15-6a", "sf-20091218-1839.xml")
    assert links(html, "6-1", "sf-20091218-1839.xml") == [("avtale/avt-1992-05-02-1-v2", "avtale/avt-1992-05-02-1-v2")]


def test_the_same_article_number_of_two_eu_acts_in_one_section_is_two_links():
    """"7" stands twice in § 9-6, for two acts. The second link had no edge at all."""
    landed = [landed for _, landed in links(fund_act({"9-6": FUND_9_6}), "9-6", "nl-20140620-028.xml")]
    assert "eu/32013r0345/a7" in landed and "eu/32013r0346/a7" in landed


def test_a_list_of_articles_of_an_eu_act_is_not_read_as_sections():
    """"artikkel 5, 7, 12 til 14a": 14a is an article of the EuVECA regulation, not a "§ 14a"."""
    graph = parse_law_html(fund_act({"9-6": FUND_9_6}), source="nl-20140620-028.xml")
    assert [n["citation"] for n in graph["nodes"] if n["type"] == "reference" and (n["target_section"] or "§" in n["citation"])] == []


def test_the_number_of_a_protocol_is_not_a_section_of_the_law():
    """Article 65 of the EEA Agreement, printed in EØS-loven: "protokoll 1 til 7" went to § 7 of EØS-loven itself."""
    html = document("NL/lov/1992-11-27-109", "LOV-1992-11-27-109", "EØS-loven", {
        "7": "x", "65": 'Vedleggene til denne avtale og <a href="avtale/avt-1992-05-02-1-p1">protokoll 1</a> til <a href="avtale/avt-1992-05-02-1-p7">7</a>'})
    assert links(html, "65", "nl-19921127-109.xml") == [(p, p) for p in ("avtale/avt-1992-05-02-1-p1", "avtale/avt-1992-05-02-1-p7")]


def test_ids_the_first_keeps_its_own_and_the_next_has_its_address():
    graph = parse_law_html(fund_act({"6-9": FUND_6_9, "9-6": FUND_9_6, "10-1": FUND_6_9}), source="nl-20140620-028.xml")
    assert {n["id"]: n["href"] for n in graph["nodes"] if n["type"] == "reference" and n["citation"] == "23"} == {
        "reference:23": "eu/32011l0061/a23", "reference:23--eu-32015r0760-a23": "eu/32015r0760/a23"}


def test_an_act_written_with_and_without_a_star_is_one_reference():
    builder = GraphBuilder("1999-01-01-1")
    plain = builder.get_or_create_reference("2014/65/EU", href="eu/32014l0065")
    assert builder.get_or_create_reference("2014/65/EU", href="eu/32014l0065*") == plain
    assert builder.get_or_create_reference("2014/65/EU", href="eu/32014*0065") == plain
    assert builder.get_or_create_reference("2014/65/EU", href="eu/32014l0065/a4") != plain
