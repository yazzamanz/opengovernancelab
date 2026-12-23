"""The editor's marks in a consolidated EU act are kept in the graph and taken out of what is read and shown (issue #502)."""

from __future__ import annotations

import pytest

from law_graph_agent.eu_markers import without_markers
from law_graph_agent.parser import parse_law_html
from test_every_block import SECTION, article, default, left_out
from test_nested_lists import p, paragraphs


@pytest.mark.parametrize(("written", "shown"), [
    ("1. ► M4 Den skal handle i nær kontakt. ◄ M4", "1. Den skal handle i nær kontakt."),
    ("◄M3", ""), ("►M1 ◄M1", ""), ("► M7 M7 ◄", ""), ("M1►", ""), ("►M9 ◄", ""),
    ("fastsatt i del 5 i vedlegg ►M1VII–XVIII◄M1, dersom", "fastsatt i del 5 i vedlegg VII–XVIII, dersom"),
    ("ført på unionslisten ► M19 ◄ M19 .", "ført på unionslisten."),
    ("i nr. 3. ◄ M2 Denne rapporten", "i nr. 3. Denne rapporten"),
    ("KAPITTEL IV►M19 Merking", "KAPITTEL IV Merking"),
    ("i henhold ►C1 til artikkel 31", "i henhold til artikkel 31"),
    ("►M2 M1-kjøretøyer og M2 kjøretøyer", "M1-kjøretøyer og M2 kjøretøyer"),   # a class of vehicle is a word of the rule
    ("staten. ◄ B ► EØS Norge ◄ EØS ► B", "staten. ► EØS Norge ◄ EØS"),          # what is adapted for the EEA keeps its mark
    ("►Norge◄ og Finland", "►Norge◄ og Finland"), ("Kjøretøy i klasse M1 og B", "Kjøretøy i klasse M1 og B"),
])
def test_the_marks_go_and_the_words_stay(written, shown):
    assert without_markers(written) == shown


def test_the_graph_keeps_the_marks_and_a_reference_is_read_without_them():
    body = default("► M1") + p("Reglene i § ► M1 1 ◄ M1 gjelder.") + default("◄ M1")
    assert [text for _, text in paragraphs(article(body), SECTION)] == ["► M1", "Reglene i § ► M1 1 ◄ M1 gjelder.", "◄ M1"] and left_out(article(body)) == []
    graph = parse_law_html(article(body), source="nl/nl-20010101-001.xml")
    assert [e["to"] for e in graph["edges"] if e["type"] == "HENVISER_TIL"] == [SECTION]
