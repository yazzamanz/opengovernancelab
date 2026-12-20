"""A heading that stands above other headings gets a chapter node, and an edge to each heading under it (issue #108)."""

from __future__ import annotations

from law_graph_agent.parser import parse_law_html
from law_graph_agent.shacl_validate import validate_graph_shacl

HEAD = """<html lang="nb"><head><title>Forskrift om oppdiktet forvaltning</title></head><body>
<header><dl class="data-document-key-info"><dt class="dokid">Dato</dt><dd class="dokid">SF/forskrift/2016-11-23-1360</dd>
<dt class="title">Tittel</dt><dd class="title">Forskrift om oppdiktet forvaltning</dd></dl></header><main class="documentBody">"""
TAIL = "</main></body></html>"
DOC = "2016-11-23-1360"


def article(number: str, anchor: str) -> str:
    return (f'<article class="legalArticle" data-name="§{number}" id="{anchor}"><h5 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ {number}</span></h5><article class="legalP">Tekst.</article></article>')


def section(anchor: str | None, name: str, heading: str, inner: str) -> str:
    ident = f' id="{anchor}"' if anchor else ""
    return f'<section class="section" data-name="{name}"{ident}><h3>{heading}</h3>{inner}</section>'


NESTED = HEAD + section(
    "kapittel-6", "kap7", "Kapittel 7. Opplysningsplikt",
    section("kapittel-6-kapittel-2", "§7-3", "§ 7-3. Finansielle forhold",
            section("kapittel-6-kapittel-2-kapittel-1", "kapA", "A. Innskudd", article("7-3-1", "p1") + article("7-3-2", "p2"))
            + section("kapittel-6-kapittel-2-kapittel-2", "kapB", "B. Lån", article("7-3-3", "p3")))
    + section("kapittel-6-kapittel-4", "§7-6", "§ 7-6. Oppdragstakere", article("7-6-1", "p4")),
) + TAIL


def parse(html: str) -> dict:
    return parse_law_html(html, source="sf/sf-20161123-1360.xml", validate=True)


def chapters(graph: dict) -> dict[str, dict]:
    return {n["id"].split(":", 2)[2]: n for n in graph["nodes"] if n["type"] == "chapter"}


def contains(graph: dict) -> set[tuple[str, str]]:
    return {(e["from"], e["to"]) for e in graph["edges"] if e["type"] == "CONTAINS"}


def test_a_heading_that_holds_only_headings_gets_a_node():
    graph = parse(NESTED)
    found = chapters(graph)
    assert set(found) == {"kapittel-6", "kapittel-6-kapittel-2", "kapittel-6-kapittel-2-kapittel-1",
                          "kapittel-6-kapittel-2-kapittel-2", "kapittel-6-kapittel-4"}
    assert found["kapittel-6-kapittel-2"]["title"] == "§ 7-3. Finansielle forhold"
    assert found["kapittel-6"]["number"] == "7" and found["kapittel-6"]["title"] == "Opplysningsplikt"


def test_each_heading_names_the_heading_it_stands_under():
    graph = parse(NESTED)
    found = chapters(graph)
    c = f"chapter:{DOC}:"
    assert found["kapittel-6-kapittel-2-kapittel-1"]["parent_chapter_id"] == c + "kapittel-6-kapittel-2"
    assert found["kapittel-6-kapittel-2-kapittel-2"]["parent_chapter_id"] == c + "kapittel-6-kapittel-2"
    assert found["kapittel-6-kapittel-2"]["parent_chapter_id"] == c + "kapittel-6"
    assert found["kapittel-6-kapittel-4"]["parent_chapter_id"] == c + "kapittel-6"
    assert "parent_chapter_id" not in found["kapittel-6"]
    edges = contains(graph)
    for lower, node in found.items():
        if "parent_chapter_id" in node:
            assert (node["parent_chapter_id"], c + lower) in edges
        assert (f"forskrift:{DOC}", c + lower) in edges
    chapter_to_chapter = {(a, b) for a, b in edges if a.startswith("chapter:") and b.startswith("chapter:")}
    assert len(chapter_to_chapter) == 4


def test_a_section_keeps_the_nearest_heading_as_its_chapter():
    graph = parse(NESTED)
    by_number = {n["number"]: n for n in graph["nodes"] if n["type"] == "section"}
    assert by_number["7-3-1"]["chapter_id"] == f"chapter:{DOC}:kapittel-6-kapittel-2-kapittel-1"
    assert by_number["7-6-1"]["chapter_id"] == f"chapter:{DOC}:kapittel-6-kapittel-4"


def test_nothing_that_was_in_the_graph_before_gets_another_id():
    """The new nodes and edges come last, so the numbers in earlier edge ids stay as they were."""
    graph = parse(NESTED)
    upper = {f"chapter:{DOC}:kapittel-6", f"chapter:{DOC}:kapittel-6-kapittel-2"}
    new_edges = [e for e in graph["edges"] if e["from"] in upper or e["to"] in upper]
    old_edges = [e for e in graph["edges"] if e not in new_edges]
    assert [int(e["id"].rsplit(":", 1)[1]) for e in old_edges] == list(range(1, len(old_edges) + 1))
    assert graph["edges"][len(old_edges):] == new_edges
    assert {n["id"] for n in graph["nodes"][-2:]} == upper


def test_a_heading_without_an_anchor_is_passed_over():
    html = HEAD + section("kapittel-1", "kap1", "Kapittel 1. Øverst",
                          section(None, "del", "Uten anker",
                                  section("kapittel-1-kapittel-1", "kapA", "A. Nederst", article("1-1", "p1")))) + TAIL
    found = chapters(parse(html))
    assert set(found) == {"kapittel-1", "kapittel-1-kapittel-1"}
    assert found["kapittel-1-kapittel-1"]["parent_chapter_id"] == f"chapter:{DOC}:kapittel-1"


def test_a_document_with_one_level_of_headings_is_as_before():
    html = HEAD + section("kapittel-1", "kap1", "Kapittel 1. Først", article("1", "p1")) \
        + section("kapittel-2", "kap2", "Kapittel 2. Sist", article("2", "p2")) + TAIL
    graph = parse(html)
    assert all("parent_chapter_id" not in n for n in graph["nodes"])
    assert not [1 for a, b in contains(graph) if a.startswith("chapter:") and b.startswith("chapter:")]


def test_the_nested_graph_passes_the_shapes():
    assert validate_graph_shacl(parse(NESTED)) == []


def div_section(anchor: str, name: str, heading: str, level: int, inner: str) -> str:
    return (f'<section class="section" data-name="{name}" id="{anchor}">'
            f'<div role="heading" aria-level="{level}">{heading}</div>{inner}</section>')


def test_an_upper_heading_written_as_a_div_is_read():
    """Lovdata writes a heading below level 6 as a div with role heading. Above other headings it is a chapter."""
    html = HEAD + section("kapittel-4", "kap4", "Kapittel 4. Øverst",
                          div_section("kapittel-4-kapittel-2", "avsnitt2", "Avsnitt 2<br />Midten", 7,
                                      section("kapittel-4-kapittel-2-kapittel-1", "kapA", "A. Nederst", article("4-1", "p1"))
                                      + section("kapittel-4-kapittel-2-kapittel-2", "kapB", "B. Nederst", article("4-2", "p2")))) + TAIL
    found = chapters(parse(html))
    assert found["kapittel-4-kapittel-2"]["title"] == "Avsnitt 2 Midten"
    assert found["kapittel-4-kapittel-2"]["parent_chapter_id"] == f"chapter:{DOC}:kapittel-4"
    for lower in ("kapittel-4-kapittel-2-kapittel-1", "kapittel-4-kapittel-2-kapittel-2"):
        assert found[lower]["parent_chapter_id"] == f"chapter:{DOC}:kapittel-4-kapittel-2"


def div_article(number: str, anchor: str) -> str:
    """At that depth the pack writes the section's own header as a div too."""
    return (f'<article class="legalArticle" data-name="§{number}" id="{anchor}"><div role="heading" aria-level="8" '
            f'class="legalArticleHeader"><span class="legalArticleValue">§ {number}</span></div>'
            f'<article class="legalP">Tekst.</article></article>')


def test_a_div_heading_right_above_a_section_is_its_chapter():
    """Issue #110: the nearest heading is the section's chapter, also when it is written as a div."""
    html = HEAD + section("kapittel-4", "kap4", "Kapittel 4. Øverst",
                          div_section("kapittel-4-kapittel-2", "avsnitt2", "Avsnitt 2<br />Nederst", 7, div_article("4-1", "p1"))) + TAIL
    graph = parse(html)
    found = chapters(graph)
    assert set(found) == {"kapittel-4", "kapittel-4-kapittel-2"}
    assert found["kapittel-4-kapittel-2"]["title"] == "Avsnitt 2 Nederst"
    assert found["kapittel-4-kapittel-2"]["parent_chapter_id"] == f"chapter:{DOC}:kapittel-4"
    assert next(n for n in graph["nodes"] if n["type"] == "section")["chapter_id"] == f"chapter:{DOC}:kapittel-4-kapittel-2"


def test_the_header_of_an_article_is_never_read_as_a_heading():
    """At that depth an article's own header is a div with role heading too. It is not a chapter."""
    html = HEAD + section("kapittel-4", "kap4", "Kapittel 4. Øverst",
                          '<section class="section" data-name="del1" id="kapittel-4-kapittel-1">' + div_article("4-1", "p1") + "</section>") + TAIL
    graph = parse(html)
    assert set(chapters(graph)) == {"kapittel-4"}


def test_a_div_heading_on_a_section_without_an_anchor_is_passed_over():
    html = HEAD + section("kapittel-4", "kap4", "Kapittel 4. Øverst",
                          '<section class="section" data-name="del1"><div role="heading" aria-level="7">Avsnitt 1</div>'
                          + div_article("4-1", "p1") + "</section>") + TAIL
    graph = parse(html)
    assert set(chapters(graph)) == {"kapittel-4"}
