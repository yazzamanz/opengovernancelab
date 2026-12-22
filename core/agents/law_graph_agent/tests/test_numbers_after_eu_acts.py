"""A number after a link to an EU act is not a section (issue #362). The texts are Lovdata's."""

from __future__ import annotations

import pytest

from law_graph_agent.parser import parse_law_html
from test_same_words_two_laws import document

MARK = '<sup class="footnotereference" data-footnotereferencevalue="1" data-unique-footnote-counter="4">1</sup>'

# What stands after the link: a footnote mark, an article, the next act, a date.
AFTER_AN_ACT = {
    "verdipapirhandelloven § 6-14": (f'i samsvar med nasjonale regler som gjennomfører direktiv <a href="eu/32004l0025">2004/25/EF</a>,{MARK} og godkjent av '
                                     'kontrollmyndigheten i vedkommende EØS-stat.', ["eu/32004l0025"]),
    "legemiddelloven § 28": ('eller forordning <a href="eu/32019r0006/a119">(EU) 2019/6 artikkel 119</a> til 121 eller forskrifter om reklame gitt med hjemmel i '
                             '<a href="lov/1992-12-04-132/§2d">§ 2 d</a>', ["eu/32019r0006/a119", "lov/1992-12-04-132/§2d"]),
    "jernbaneloven § 7d": ('om oppheving av rådsforordning <a href="eu/31969r1191*">(EØF) 1191/69</a> og 1107/70, med senere endringer).', ["eu/31969r1191*"]),
    "forskrift 2000-12-15-1268 § 1": ('godkjent ved kommisjonsbeslutning <a href="eu/31997d0393">1997/393/EF</a>, 6. juni 1997.', ["eu/31997d0393"]),
    "revisorforskriften § 2-3": ('<a href="eu/32006l0043/a26">artikkel 26</a> og kravene etter <a href="eu/32006l0043/a22">artikkel 22</a>, 22b og '
                                 '<a href="eu/32006l0043/a25">25</a>, eller tilsvarende standarder', ["eu/32006l0043/a26", "eu/32006l0043/a22", "eu/32006l0043/a25"]),
}
# Personopplysningsloven § 1, and article 4 no. 25 of the regulation the act prints: the mark went to § 1 of the act.
PRIVACY_1 = "Personvernforordningen gjelder som lov."
PRIVACY_4 = f'definert i artikkel 1 nr. 1 bokstav b) i europaparlaments- og rådsdirektiv (EU) <a href="eu/32015l1535">2015/1535</a>,{MARK}'


def links(sections: dict[str, str], number: str) -> tuple[list[str], list[str]]:
    """What the links of one section say they go to, and the nodes they landed on."""
    graph = parse_law_html(document("NL/lov/1999-01-01-1", "LOV-1999-01-01-1", "Lov", sections), source="nl-19990101-001.xml", validate=True)
    section = next(n["id"] for n in graph["nodes"] if n["type"] == "section" and n["number"] == number)
    edges = [e for e in graph["edges"] if e["type"] == "HENVISER_TIL" and e["from"] == section]
    return [e["evidence"] for e in edges], [e["to"] for e in edges]


@pytest.mark.parametrize("place", AFTER_AN_ACT)
def test_only_the_links_themselves_are_references(place: str):
    text, addresses = AFTER_AN_ACT[place]
    assert links({"50": text}, "50")[0] == addresses


def test_a_footnote_mark_after_an_eu_act_is_not_a_link_to_the_laws_own_section():
    said, landed = links({"1": PRIVACY_1, "4": PRIVACY_4}, "4")
    assert said == ["eu/32015l1535"]
    assert not any(node.startswith("section:") for node in landed)


def test_a_list_after_a_link_to_a_law_is_still_read():
    """Legemiddelloven § 28 links "legemiddelloven §§ 19" and "21"; here the second number has no link of its own."""
    said, _ = links({"28": 'Ved overtredelse av <a href="lov/1992-12-04-132/§19">legemiddelloven §§ 19</a> og 21 eller forskrifter'}, "28")
    assert said == ["lov/1992-12-04-132/§19", "linked section list"]
