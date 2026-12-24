"""A picture in the source is counted where it stands, so that the page can say that it is not shown (issue #516)."""

from __future__ import annotations

from law_graph_agent import parser
from law_graph_agent.parser import parse_law_html
from test_nested_lists import p
from test_outside_text import file, part, section

PICTURE = '<img src="static/SF/sf-20010101-0001-01.png"/>'
SHARED = '<table><tr><td><img src="static/SF/varseltrekant.jpg"/></td><td>Fare</td></tr></table>'
ICON = '<a href="static/SF/skjema-1.doc"><img src="static/SF/word.gif"/></a>'


def read(body: str) -> tuple[dict[str, tuple[int, str | None]], int]:
    graph = parse_law_html(file(body), source="nl/nl-20010101-001.xml")
    return ({n["id"].split(":")[-1]: (n.get("pictures", 0), n.get("text")) for n in graph["nodes"] if n["type"] in ("section", "outside_text")},
            graph["meta"]["pictures_not_told_of"])


def with_picture(n: int, body: str) -> str:
    return section(n).replace("</article></article>", f"</article>{body}</article>")


def test_each_picture_is_counted_on_the_section_or_the_text_it_stands_in():
    found, missing = read(with_picture(1, PICTURE + SHARED) + section(2) + part("vedlegg-1", "Vedlegg 1", p("Tegn: " + PICTURE)))
    assert {k: n for k, (n, _) in found.items()} == {"paragraf-1": 2, "paragraf-2": 0, "vedlegg-1": 1} and missing == 0
    assert found["vedlegg-1"][1] == "Tegn:"   # no word of ours is put into the text


def test_a_text_that_is_a_picture_alone_is_there():
    found, missing = read(section(1) + part("vedlegg-1", "Vedlegg 1", f'<article class="defaultP">{PICTURE}</article>') + f'<article class="defaultP">{PICTURE}</article>')
    assert found["vedlegg-1"] == (1, None) and found["dokument"] == (1, None) and missing == 0


def test_the_sign_for_a_file_type_in_a_link_is_no_picture_of_the_law_and_a_drawing_that_is_a_link_is_one():
    assert read(with_picture(1, ICON))[0]["paragraf-1"][0] == 0
    assert read(with_picture(1, f'<a href="x">{PICTURE}</a>'))[0]["paragraf-1"][0] == 1


def test_an_act_without_section_markup_has_them_on_its_parts():
    assert read(part("del-1", "I", p("Tekst.") + PICTURE)) == ({"del-1": (1, None)}, 0)   # the words are on the paragraphs under it


def test_a_picture_in_a_part_of_a_part_is_one_picture():
    body = part("del-1", "I", p("Tekst.") + part("del-1-1", "A", p("Mer.") + PICTURE, 3))
    found, missing = read(body)
    assert {k: n for k, (n, _) in found.items()} == {"del-1": 1, "del-1-1": 1} and missing == 0   # the text of both holds the place
    assert parse_law_html(file(body), source="nl/nl-20010101-001.xml")["meta"]["pictures"] == 1


def test_a_picture_that_no_node_tells_of_is_found(monkeypatch):
    monkeypatch.setattr(parser.GraphBuilder, "count_pictures", lambda self, element: None)
    assert read(with_picture(1, PICTURE))[1] == 1
