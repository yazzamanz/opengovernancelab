"""An article that stands for a run of sections (issue #112), and a law with no sections (issue #113)."""

import pytest

from law_graph_agent.errors import InputError
from law_graph_agent.parser import parse_law_html

HEAD = """<html lang="nb"><head><title>Lov om prøving</title></head><body>
<header><dl class="data-document-key-info"><dt class="dokid">DokumentID</dt><dd class="dokid">NL/lov/1918-08-14-4</dd>
<dt class="title">Tittel</dt><dd class="title">Lov om prøving</dd></dl></header><main class="documentBody" id="dokument">"""
TAIL = "</main></body></html>"


def article(data_name: str, value: str, anchor: str) -> str:
    return (f'<article class="legalArticle" data-name="{data_name}" id="{anchor}"><h3 class="legalArticleHeader">'
            f'<span class="legalArticleValue">{value}</span>. <span class="legalArticleTitle">(Opphevet)</span></h3></article>')


def sections(html: str) -> list[dict]:
    graph = parse_law_html(HEAD + html + TAIL, source="nl/nl-19180814-004.xml", validate=True)
    return [n for n in graph["nodes"] if n["type"] == "section"]


@pytest.mark.parametrize(("data_name", "value", "first", "last"), [
    ("§§14til91", "§§ 14 til 91", "14", "91"),
    ("§§6-8", "§§ 6-8", "6", "8"),
    ("§§7–9", "§§ 7 – 9", "7", "9"),
    ("§§3a-3c", "§§ 3 a-3 c", "3a", "3c"),
])
def test_a_run_of_sections_is_one_node_that_names_the_run(data_name, value, first, last):
    found = sections(article("§13", "§ 13", "paragraf-13") + article(data_name, value, "paragraf-14"))
    assert [n["number"] for n in found] == ["13", f"{first}–{last}"]
    assert (found[1]["number_first"], found[1]["number_last"]) == (first, last)
    assert "number_first" not in found[0]


def test_a_section_number_with_a_hyphen_is_not_a_run():
    found = sections(article("§6-8", "§ 6-8", "paragraf-1"))
    assert found[0]["number"] == "6-8" and "number_first" not in found[0]


def test_a_lovdata_law_with_no_sections_is_a_bare_document():
    graph = parse_law_html(HEAD + '<h1>Lov om prøving</h1><article class="legalP" id="ledd-1">Løpende tekst.</article>' + TAIL,
                           source="nl/nl-18120225-000.xml", validate=True)
    assert [(n["type"], n.get("text")) for n in graph["nodes"]] == [("law", None), ("outside_text", "Løpende tekst.")]   # its words are there (issue #515)


def test_a_law_with_no_sections_and_no_lovdata_header_is_refused():
    with pytest.raises(InputError, match="no sections extracted"):
        parse_law_html("<html><head><title>Lov om prøving</title></head><body><p>Tekst uten paragrafer.</p></body></html>",
                       source="nl/nl-20010101-001.xml")


@pytest.mark.parametrize(("data_name", "value", "number"), [("a1", "Article 1", "art-1"), ("a5a", "Artikel 5a", "art-5a")])
def test_an_article_headed_in_another_language_is_numbered_from_its_name(data_name, value, number):
    """Issue #114: 50 such articles in five regulations in the pinned pack had no section node."""
    found = sections(article(data_name, value, "paragraf-1"))
    assert [n["number"] for n in found] == [number]


def test_a_link_inside_a_document_to_a_number_two_sections_share_lands_on_neither():
    """Issue #114, QA on PR 126: the link is read before the second section with the number is seen."""
    def part(anchor: str, body: str) -> str:
        return (f'<article class="legalArticle" data-name="§1" id="{anchor}"><h3 class="legalArticleHeader">'
                f'<span class="legalArticleValue">§ 1</span></h3><article class="legalP">{body}</article></article>')
    link = 'Se <a href="lov/1918-08-14-4/§1">§ 1</a> og <a href="lov/1918-08-14-4/§2">§ 2</a>.'
    two = ('<article class="legalArticle" data-name="§2" id="del-1-paragraf-2"><h3 class="legalArticleHeader">'
           f'<span class="legalArticleValue">§ 2</span></h3><article class="legalP">{link}</article></article>')
    graph = parse_law_html(HEAD + part("del-1-paragraf-1", "Tekst.") + two + part("del-2-paragraf-1", "Tekst.") + TAIL,
                           source="nl/nl-19180814-004.xml", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}
    links = [e for e in graph["edges"] if e["type"] == "HENVISER_TIL"]
    to_one = [e for e in links if nodes[e["to"]].get("target_section") == "1"]
    assert len(to_one) == 1 and nodes[to_one[0]["to"]]["type"] == "reference" and nodes[to_one[0]["to"]]["resolved"] is False
    assert not any(nodes[e["to"]]["type"] == "section" and nodes[e["to"]]["number"] == "1" for e in links)
    numbers = [int(e["id"].rsplit(":", 1)[1]) for e in graph["edges"]]
    assert numbers == sorted(numbers) and len(numbers) == len(set(numbers))
