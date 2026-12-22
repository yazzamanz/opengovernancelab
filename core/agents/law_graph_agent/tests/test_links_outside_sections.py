"""Links in the text outside a document's sections (issue #312). The texts are Lovdata's, cut short."""

from __future__ import annotations

from law_graph_agent.parser import parse_law_html
from law_graph_agent.validate import validate_graph

REGISTER_2014 = "lov/2014-06-20-43"


def document(number: str, title: str, body: str) -> str:
    return (f'<html lang="nb"><head><title>{title}</title></head><body><header class="documentHeader"><dl class="data-document-key-info">'
            f'<dd class="dokid">SF/forskrift/{number}</dd><dd class="legacyID">FOR-{number}</dd><dd class="title">{title}</dd></dl></header>'
            f'<main class="documentBody" id="dokument">{body}</main></body></html>')


SECTION = ('<article class="legalArticle" data-name="§1" id="paragraf-1"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h2>'
           '<article class="legalP">Forskriftens formål er å unngå utilbørlig påvirkning.</article>'
           '<article class="changesToParent">Endret ved <a href="forskrift/2004-01-17-61">forskrift 17 jan 2004 nr. 61</a>.</article></article>')


def remarks(text: str, heading: str = "Merknader til de enkelte bestemmelsene") -> str:
    return SECTION + f'<section class="section" id="kapittel-1"><h2>{heading}</h2><section class="section"><h3>Til § 1</h3><article class="legalP">{text}</article></section></section>'


def found(html: str) -> tuple[dict[str, str], int]:
    """Every link read outside the sections, by its address, with its place; and how many were left out."""
    graph = parse_law_html(html)
    assert validate_graph(graph) == []
    source = next(n["id"] for n in graph["nodes"] if n["type"] in ("law", "forskrift"))
    edges = [e for e in graph["edges"] if e.get("place")]
    assert all(e["from"] == source and e["type"] == "HENVISER_TIL" for e in edges)
    return {e["evidence"]: e["place"] for e in edges}, graph["meta"]["links_to_a_later_act_left_out"]


def test_remarks_that_name_an_act_older_than_the_regulation_are_read():
    """forskrift:2005-08-29-941: the remarks name helseforetaksloven § 5."""
    html = document("2005-08-29-941", "Forskrift om begrensninger i helsepersonells adgang til å motta gave", remarks(
        'Det er fastsatt i helseforetaksloven (<a href="lov/2001-06-15-93">lov 15. juni 2001 nr. 93</a> om helseforetak m.m.) '
        '<a href="lov/2001-06-15-93/§5">§ 5</a> tredje ledd at tjenestemannsloven ikke gjelder for foretak, jf. <a href="forskrift/2005-08-29-941/§1">§ 1</a>.'))
    links, left_out = found(html)
    assert links == {"lov/2001-06-15-93": "remarks", "lov/2001-06-15-93/§5": "remarks", "forskrift/2005-08-29-941/§1": "remarks"}
    assert left_out == 0
    graph = parse_law_html(html)
    own = next(e for e in graph["edges"] if e.get("evidence") == "forskrift/2005-08-29-941/§1")
    assert next(n for n in graph["nodes"] if n["id"] == own["to"])["type"] == "section"


def test_remarks_older_than_the_act_the_link_goes_to_are_left_out():
    """forskrift:2005-06-17-610: helseregisterloven § 6 is the act of 2001 there, and Lovdata links the act of 2014."""
    html = document("2005-06-17-610", "Forskrift om smittevern i helse- og omsorgstjenesten", remarks(
        f'Registrering av helseopplysninger i et slikt system er å anse som behandlingsrettede helseregistre, jf. <a href="{REGISTER_2014}/§6">helseregisterloven § 6</a>.'))
    assert found(html) == ({}, 1)


def test_a_later_act_is_read_when_the_paragraph_gives_its_date():
    html = document("2005-06-17-610", "Forskrift om smittevern", remarks(
        f'Se helseregisterloven (<a href="{REGISTER_2014}">lov 20. juni 2014 nr. 43</a>) <a href="{REGISTER_2014}/§6">§ 6</a>.'))
    assert found(html) == ({REGISTER_2014: "remarks", f"{REGISTER_2014}/§6": "remarks"}, 0)


def test_a_delegation_written_as_a_list_is_read():
    """forskrift:2001-12-21-1478: no sections; the text names psykisk helsevernloven § 4-2."""
    html = document("2001-12-21-1478", "Delegering av myndighet til Helse- og omsorgsdepartementet", (
        '<ol class="defaultList"><li><article class="listArticle"><article class="legalP">Følgende myndighet delegeres: '
        '<a href="lov/1999-07-02-62">Lov 2. juli 1999 nr. 62</a> om psykisk helsevern <a href="lov/1999-07-02-62/§4-1">§ 4-1</a>, '
        '<a href="lov/1999-07-02-62/§4-2/ledd/1">§ 4-2</a>.</article></article></li></ol>'
        '<article class="changesToParent">Endret ved <a href="forskrift/2001-02-18-218">forskrifter 18 feb 2001 nr. 218</a>.</article>'))
    links, _ = found(html)
    assert links == {"lov/1999-07-02-62": "outside_sections", "lov/1999-07-02-62/§4-1": "outside_sections", "lov/1999-07-02-62/§4-2/ledd/1": "outside_sections"}


def test_the_same_words_for_two_laws_give_two_references():
    html = document("2010-01-01-1", "Forskrift om noe", remarks(
        'Tjenestemannsloven <a href="lov/1983-03-04-3/§20">§ 20</a> og en annen lov <a href="lov/1999-07-02-64/§20">§ 20</a>.'))
    graph = parse_law_html(html)
    nodes = {n["id"]: n for n in graph["nodes"]}
    assert {nodes[e["to"]]["target_law"] for e in graph["edges"] if e.get("place")} == {"1983-03-04-3", "1999-07-02-64"}


def test_a_link_in_the_text_and_in_the_remarks_stands_in_the_text():
    html = document("2010-01-01-1", "Forskrift om noe", '<article class="legalP">Etter <a href="lov/1999-07-02-64/§9">§ 9</a>.</article>'
                    + remarks('Se <a href="lov/1999-07-02-64/§9">helsepersonelloven § 9</a>.'))
    assert found(html)[0] == {"lov/1999-07-02-64/§9": "outside_sections"}
