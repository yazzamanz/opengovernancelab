"""Law graph questions: who refers to a section, most referenced, EU acts cited. Hand-made graph, no packs."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.lawgraph import LawGraph, celex, eu_acts, most_referenced, referring_to
from ogl_ontology.lawgraph.__main__ import main

FVL, HOL, MATL = "law:1967-02-10-0", "law:2011-06-24-30", "law:2003-12-19-124"
REG, REG2 = "forskrift:2010-11-12-1426", "forskrift:2016-10-28-1250"
LAWS = {"1967-02-10": None, "2011-06-24-30": None, "2003-12-19-124": None}


def section(doc, anchor, number, title=""):
    return {"id": f"section:{doc.split(':')[1]}:{anchor}", "type": "section", "law_id": doc, "number": number, "title": title}


def edge(kind, source, target, evidence=None):
    return {"id": f"edge:{kind}:{source}:{target}", "type": kind, "from": source, "to": target, "evidence": evidence}


def graph():
    s28, s13 = section(FVL, "p28", "28", "klage"), section(FVL, "p13", "13", "taushetsplikt")
    s29 = section(FVL, "p29", "29")
    h1, h2 = section(HOL, "p1", "2-1"), section(HOL, "p2", "12-4")
    m1 = section(MATL, "p23", "23")
    r1 = section(REG, "p3", "3")
    r2 = section(REG2, "p1", "1-2")
    para = {"id": f"paragraph:{h2['id']}:1", "type": "paragraph", "section_id": h2["id"], "text": "x"}
    eu1 = {"id": f"{MATL}|reference:178", "type": "reference", "citation": "(EF) nr. 178/2002", "href": "eu/32002r0178"}
    eu2 = {"id": f"{REG}|reference:178", "type": "reference", "citation": "(EU) 178/2002", "href": "eu/32002R0178"}
    eu3 = {"id": f"{REG}|reference:dir", "type": "reference", "citation": "2006/123/EF", "href": "eu/32006l0123"}
    eu4 = {"id": f"{HOL}|reference:star", "type": "reference", "citation": "91/414/EØF", "href": "eu/31991l0414*"}
    eu5 = {"id": f"{HOL}|reference:art", "type": "reference", "citation": "(EU) 2019/6 artikkel 119", "href": "eu/32019r0006/a119"}
    treaty = {"id": f"{HOL}|reference:teu", "type": "reference", "citation": "TEU", "href": "eu/12016m"}
    named = {"id": f"{HOL}|reference:x", "type": "reference", "citation": "grunnlova", "href": None}
    nodes = [
        {"id": FVL, "type": "law", "title": "Lov om behandlingsmåten", "short_title": "Forvaltningsloven", "eli": "https://lovdata.no/eli/lov/1967/02/10/0"},
        {"id": HOL, "type": "law", "title": "Helse- og omsorgstjenesteloven", "eli": None},
        {"id": MATL, "type": "law", "title": "Matloven", "eli": None},
        {"id": REG, "type": "forskrift", "title": "Verdighetsgarantiforskriften", "eli": None},
        {"id": REG2, "type": "forskrift", "title": "Forskrift om ledelse", "eli": None},
        {"id": "chapter:x", "type": "chapter", "law_id": HOL},
        s28, s13, s29, h1, h2, m1, r1, r2, para, eu1, eu2, eu3, eu4, eu5, treaty, named,
    ]
    edges = [
        edge("CONTAINS", FVL, s28["id"]),
        edge("HENVISER_TIL", h1["id"], s28["id"]),        # section in another law
        edge("HENVISER_TIL", para["id"], s28["id"]),       # paragraph inside another section of the same law
        edge("HENVISER_TIL", h2["id"], s28["id"]),         # the same section again
        edge("HJEMLER", REG, s28["id"], "metadata basedOn"),  # a regulation issued under it, from its header
        edge("HJEMLER", r2["id"], s28["id"], "hjemmel i"),  # running text in another regulation says "hjemmel i"
        edge("HENVISER_TIL", r1["id"], s28["id"]),
        edge("HENVISER_TIL", s29["id"], s28["id"]),        # from inside the same law
        edge("HENVISER_TIL", m1["id"], FVL),                # to the law as a whole
        edge("HENVISER_TIL", REG2, FVL),
        edge("HENVISER_TIL", h1["id"], s13["id"]),
        edge("HENVISER_TIL", m1["id"], eu1["id"]),
        edge("HENVISER_TIL", r1["id"], eu2["id"]),
        edge("HENVISER_TIL", REG, eu3["id"]),
        edge("HENVISER_TIL", h1["id"], named["id"]),
        edge("HENVISER_TIL", h1["id"], eu4["id"]),
        edge("HENVISER_TIL", h2["id"], eu5["id"]),
        edge("HENVISER_TIL", h2["id"], treaty["id"]),
    ]
    return LawGraph(nodes, edges), nodes, edges


def test_referring_to_a_section():
    g, _, _ = graph()
    record = referring_to(g, "LOV-1967-02-10 § 28", LAWS)
    assert record["query"]["status"] == "ok" and record["query"]["section"] == "section:1967-02-10-0:p28"
    assert record["query"]["title"] == "Forvaltningsloven" and record["query"]["section_title"] == "klage"
    assert [(r["id"], r["type"], r["relations"], r["edges"]) for r in record["referring"]] == [
        (REG, "forskrift", ["HENVISER_TIL", "ISSUED_UNDER"], 2), (REG2, "forskrift", ["HJEMMEL_IN_TEXT"], 1),
        (HOL, "law", ["HENVISER_TIL"], 3)]
    hol = record["referring"][2]
    assert [s["number"] for s in hol["sections"]] == ["2-1", "12-4"]  # the paragraph counts as its section
    reg = record["referring"][0]
    assert [s["number"] for s in reg["sections"]] == ["3"]  # the edge from the document itself has no section
    assert record["totals"] == {
        "referring_documents": 3, "referring_laws": 1, "referring_regulations": 2, "referring_sections": 4,
        "issued_under_it": 1, "say_hjemmel_in_text_only": 1,  # a header basis counts; "hjemmel i" in text does not
        "references_from_the_same_document": 1,
        "documents_referring_to_the_law_as_a_whole_only": 1, "of_which_refer_to_the_law_node": None}
    assert "court decisions" in record["not_in_the_graph"]


def test_referring_to_a_whole_law():
    g, _, _ = graph()
    record = referring_to(g, "LOV-1967-02-10", LAWS)
    assert record["query"]["scope"] == "document" and record["query"]["section"] is None
    # everything that refers to the law or to any of its sections
    assert [r["id"] for r in record["referring"]] == [REG, REG2, MATL, HOL]
    assert record["totals"]["referring_documents"] == 4 and record["totals"]["of_which_refer_to_the_law_node"] == 2
    assert record["totals"]["documents_referring_to_the_law_as_a_whole_only"] is None
    assert record["totals"]["references_from_the_same_document"] == 1


def test_what_cannot_be_looked_up():
    g, _, _ = graph()
    assert referring_to(g, "LOV-1967-02-10 § 99", LAWS)["query"]["status"] == "section_not_found_in_graph"
    assert referring_to(g, "LOV-1814-05-17", {"1814-05-17": None})["query"]["status"] == "document_not_in_graph"
    record = referring_to(g, "noe annet", LAWS)
    assert record["query"]["status"] == "not_a_legal_reference" and record["referring"] == []


def test_most_referenced_counts_other_documents_once():
    g, _, _ = graph()
    sections = most_referenced(g, "section", 10)
    assert [(r["number"], r["referring_documents"]) for r in sections["rows"]] == [("28", 3), ("13", 1)]
    assert sections["rows"][0]["document_title"] == "Forvaltningsloven" and "is_not" in sections
    documents = most_referenced(g, "document", 1)
    assert [(r["id"], r["referring_documents"]) for r in documents["rows"]] == [(FVL, 4)]  # hol, matl and two regulations
    assert documents["targets_with_a_reference"] == 1
    with pytest.raises(ValueError):
        most_referenced(g, "chapter")


def test_eu_acts_by_celex():
    assert celex("eu/32009l0103") == "32009L0103" and celex("lov/1967-02-10/§28") is None and celex(None) is None
    g, _, _ = graph()
    record = eu_acts(g)
    assert celex("eu/31991l0414*") == "31991L0414" and celex("eu/32019r0006/a119") == "32019R0006"
    assert celex("eu/12016m") is None  # a treaty, not an act with a sector-3 CELEX number
    assert record["acts"] == 4 and record["by_kind"] == {"directive": 2, "regulation": 2}
    assert record["citing_documents"] == 3 and record["citing_laws"] == 2 and record["citing_regulations"] == 1
    assert record["eu_links_read"] == 5 and record["eu_links_not_read"] == 1
    assert record["eu_links_not_read_examples"] == ["eu/12016m"]
    first = record["rows"][0]
    assert first["celex"] == "32002R0178" and first["kind"] == "regulation"
    assert first["citations"] == ["(EF) nr. 178/2002", "(EU) 178/2002"]  # two spellings, one act
    assert [(d["id"], d["sections"]) for d in first["cited_in"]] == [
        (REG, ["section:2010-11-12-1426:p3"]), (MATL, ["section:2003-12-19-124:p23"])]
    assert first["eur_lex"].endswith("CELEX:32002R0178")
    directive = next(r for r in record["rows"] if r["celex"] == "32006L0123")
    assert directive["cited_in"][0]["sections"] == []  # cited from the regulation itself
    assert "implements" in record["is_not"]
    assert len(eu_acts(g, limit=1)["rows"]) == 1


def test_cli(tmp_path, capsys):
    _, nodes, edges = graph()
    path = tmp_path / "g.json"
    path.write_text(json.dumps({"nodes": nodes, "edges": edges}), "utf-8")
    assert main([str(path), "refs", "https://lovdata.no/dokument/NL/lov/1967-02-10/§28", "--out", str(tmp_path / "o.json")]) == 0
    assert json.loads(capsys.readouterr().out)["totals"]["referring_documents"] == 3
    assert json.loads((tmp_path / "o.json").read_text("utf-8"))["type"] == "referring_to"
    assert main([str(path), "refs", "LOV-1967-02-10 § 99"]) == 1
    capsys.readouterr()
    assert main([str(path), "top", "--level", "document", "--limit", "1"]) == 0
    assert len(json.loads(capsys.readouterr().out)["rows"]) == 1
    assert main([str(path), "eu", "--celex", "32006l0123"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert [r["celex"] for r in shown["rows"]] == ["32006L0123"] and shown["rows"][0]["cited_in"][0]["id"] == REG
    assert main([str(path), "eu"]) == 0
    assert json.loads(capsys.readouterr().out)["rows"][0]["cited_in"] == 2
