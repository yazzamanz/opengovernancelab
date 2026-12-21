"""Issue #174: a basis a regulation's header states and the words "hjemmel i" in running text are two edge types.

The regulation is the shape of the case QA found: it is issued under one law, and its § 1 exempts something that was
granted "med hjemmel i" another law. The second is a mention and must not be read as the regulation's basis.
"""

from __future__ import annotations

from law_graph_agent.parser import parse_law_html

REGULATION = """<html lang="nb"><head><title>Forskrift om prøving</title></head><body>
<header class="documentHeader"><dl class="data-document-key-info">
<dt class="legacyID">Datokode</dt><dd class="legacyID">FOR-2002-02-02-2</dd>
<dt class="dokid">DokumentID</dt><dd class="dokid">SF/forskrift/2002-02-02-2</dd>
<dt class="title">Tittel</dt><dd class="title">Forskrift om prøving</dd>
<dt class="basedOn">Hjemmel</dt><dd class="basedOn"><ul><li><a href="lov/2001-01-01-1/§2">lov/2001-01-01-1/§2</a></li></ul></dd>
</dl></header>
<main class="documentBody" id="dokument">
<article class="legalArticle" data-name="§1" id="paragraf-1"><h2 class="legalArticleHeader"><span class="legalArticleValue">§ 1</span></h2>
<article class="legalP">Unntatt er botilbud gitt med hjemmel i <a href="lov/2009-12-18-131/§27">sosialtjenesteloven § 27</a>.</article></article>
</main></body></html>"""


def test_a_basis_in_the_header_and_hjemmel_i_in_the_text_are_two_types():
    graph = parse_law_html(REGULATION, source="made-up", validate=True)
    nodes = {n["id"]: n for n in graph["nodes"]}

    def rows(edge_type: str) -> list[tuple[str, str | None, str | None]]:
        return [(nodes[e["from"]]["type"], nodes[e["to"]].get("href"), e.get("evidence")) for e in graph["edges"] if e["type"] == edge_type]

    assert rows("HJEMLER") == [("forskrift", "lov/2001-01-01-1/§2", "metadata basedOn")]
    assert rows("HJEMMEL_IN_TEXT") == [("section", "lov/2009-12-18-131/§27", "hjemmel i")]
