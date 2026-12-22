"""Two laws cited with the same words in one document are two references (issue #345). The texts of the laws are Lovdata's."""

from __future__ import annotations

from law_graph_agent.parser import GraphBuilder, parse_law_html


def document(dokid: str, legacy: str, title: str, sections: dict[str, str], header: str = "") -> str:
    articles = "".join(
        f'<article class="legalArticle" data-name="§{n}" id="paragraf-{n}"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ {n}</span></h2>'
        f'<article class="legalP" id="paragraf-{n}-ledd-1">{text}</article></article>' for n, text in sections.items())
    return (f'<html lang="nb"><head><title>{title}</title></head><body><header class="documentHeader"><dl class="data-document-key-info">'
            f'<dd class="dokid">{dokid}</dd><dd class="legacyID">{legacy}</dd><dd class="title">{title}</dd>{header}</dl></header>'
            f'<main class="documentBody" id="dokument">{articles}</main></body></html>')


def goes_to(html: str, number: str, edge_type: str = "HENVISER_TIL") -> set[tuple[str | None, str | None]]:
    """The law and the section each reference from one section goes to."""
    graph = parse_law_html(html, source="nl-19740628-058.xml", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    source = next(n["id"] for n in graph["nodes"] if n["type"] == "section" and n["number"] == number)
    return {(nodes[e["to"]].get("target_law"), nodes[e["to"]].get("target_section"))
            for e in graph["edges"] if e["type"] == edge_type and e["from"] == source and nodes[e["to"]]["type"] == "reference"}


# Odelslova §§ 6 and 9, as the pack has them: "§ 7" is mortifikasjonslova in the first and arvelova in the second.
SIX = ('Innkalling til skjønnet kan skje i samsvar med reglane i <a href="lov/1959-12-18-1">lov 18. desember 1959 nr. 1</a> om mortifikasjon av '
       'skuldbrev mv. <a href="lov/1959-12-18-1/§7">§ 7</a> andre ledd.')
NINE = ('Barn får odelsrett etter faren og farsslekta når farskapen er fastsett slik at han gir grunnlag for arverett etter '
        '<a href="lov/2019-06-14-21/§7">§ 7</a> første stykket i <a href="lov/2019-06-14-21">arvelova</a>.')


def odelslova(sections: dict[str, str]) -> str:
    return document("NL/lov/1974-06-28-58", "LOV-1974-06-28-58", "Lov om odelsretten og åsetesretten", sections)


def test_each_section_of_odelslova_goes_to_the_law_its_own_link_names():
    html = odelslova({"6": SIX, "9": NINE})
    assert goes_to(html, "6") == {("1959-12-18-1", None), ("1959-12-18-1", "7")}
    assert goes_to(html, "9") == {("2019-06-14-21", None), ("2019-06-14-21", "7")}


def test_two_laws_with_the_same_words_in_one_section_are_two_links():
    assert {t for t in goes_to(odelslova({"9": SIX + " " + NINE}), "9") if t[1]} == {("1959-12-18-1", "7"), ("2019-06-14-21", "7")}


def test_the_same_words_to_the_same_place_are_one_node_and_the_first_keeps_its_id():
    graph = parse_law_html(odelslova({"6": SIX, "9": NINE, "10": SIX}), source="nl-19740628-058.xml")
    sevens = {n["id"]: n["target_law"] for n in graph["nodes"] if n["type"] == "reference" and n["citation"] == "§ 7"}
    assert sevens == {"reference:s-7": "1959-12-18-1", "reference:s-7--2019-06-14-21-7": "2019-06-14-21"}


def test_the_words_hjemmel_i_go_to_the_law_their_own_link_names():
    """Skatteloven § 21-2 names § 10-2 of the act of 1991. § 10-2 is also a section of skatteloven itself."""
    html = document("NL/lov/1999-03-26-14", "LOV-1999-03-26-14", "Lov om skatt av formue og inntekt (skatteloven)", {
        "10-1": 'Reglene i <a href="lov/2011-06-24-30/§10-2">§ 10-2</a> gjelder.',
        "21-2": 'Realisasjon av aksje hvor inngangsverdien er oppregulert med hjemmel i den tidligere <a href="lov/1991-07-20-65/§10-2">'
                'selskapsskatteloven av 20. juli 1991 nr. 65 § 10-2</a> nr. 4 annet og tredje ledd, behandles på følgende måte:'})
    assert goes_to(html, "21-2", "HJEMMEL_IN_TEXT") == {("1991-07-20-65", "10-2")}


def test_a_law_and_a_regulation_with_the_same_number_are_two_places():
    builder = GraphBuilder("1999-01-01-1")
    law = builder.get_or_create_reference("§ 3", href="lov/2007-06-29-75/§3", target_section="3", target_law="2007-06-29-75")
    regulation = builder.get_or_create_reference("§ 3", href="forskrift/2007-06-29-75/§3", target_section="3", target_law="2007-06-29-75")
    assert law == "reference:s-3" and regulation == "reference:s-3--forskrift-2007-06-29-75-3"
    assert builder.get_or_create_reference("§ 3", href="lov/2007-06-29-75/§3/ledd/2", target_section="3", target_law="2007-06-29-75") == law


def test_a_name_without_a_section_is_not_given_the_section_of_another_link():
    builder = GraphBuilder("1999-01-01-1")
    whole = builder.get_or_create_reference("arvelova", href="lov/2019-06-14-21", target_law="2019-06-14-21")
    part = builder.get_or_create_reference("arvelova", href="lov/2019-06-14-21/§7", target_section="7", target_law="2019-06-14-21")
    assert whole != part and [n["target_section"] for n in builder.nodes] == [None, "7"]


def test_a_citation_that_does_not_say_its_law_is_read_as_before():
    builder = GraphBuilder("1999-01-01-1")
    open_node = builder.get_or_create_reference("§ 7", target_section="7")
    assert builder.get_or_create_reference("§ 7", href="lov/2019-06-14-21/§7", target_section="7", target_law="2019-06-14-21") == open_node
    assert builder.nodes[0]["target_law"] == "2019-06-14-21"
    assert builder.get_or_create_reference("§ 7", target_section="7", target_law="other:named") == open_node


def test_a_header_that_names_the_sections_it_changes_keeps_them():
    """Forskrift 9 October 2026 no. 2216: its header gives the changes as addresses with a section."""
    changes = "".join(f'<li><a href="lov/1981-03-13-6/§{n}">lov/1981-03-13-6/§{n}</a></li>' for n in ("88", "74", "3"))
    graph = parse_law_html(document("SF/forskrift/2026-10-09-2216", "FOR-2026-10-09-2216", "Forskrift", {"1": "x"},
                                    f'<dd class="changesToDocuments"><ul>{changes}</ul></dd>'), source="sf-20261009-2216.xml")
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert {nodes[e["to"]]["target_section"] for e in graph["edges"] if e["type"] == "ENDRER"} == {"88", "74", "3"}
