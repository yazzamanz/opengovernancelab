"""Law graph questions: who refers to a section, most referenced, EU acts cited. Hand-made graph, no packs."""

from __future__ import annotations

import json

import pytest

from ogl_ontology.lawgraph import (LawGraph, act_kind_of, celex, collection_of, document_kinds, eu_acts,
                                   most_referenced, referring_to)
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
        edge("HJEMMEL_IN_TEXT", r2["id"], s28["id"], "hjemmel i"),  # running text in another regulation says "hjemmel i"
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
        "referring_laws_in_their_own_right": 1, "referring_acts_that_amend_repeal_or_put_into_force": 0,
        "referring_by_collection": {"None": 3},  # the made-up documents have no dokid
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


def _law(number, title, dokid=None):
    return {"id": f"law:{number}", "type": "law", "title": title, "eli": None, "dokid": dokid or f"NL/lov/{number}"}


def test_an_act_is_an_amendment_repeal_or_entry_into_force_act_only_when_its_title_starts_that_way():
    kinds = {
        "Lov om endringer i sentralbankloven og finansieringsvirksomhetsloven": "amendment_act",
        "Lov om endringar i straffegjennomføringsloven mv.": "amendment_act",
        "Lov om endring i folketrygdloven": "amendment_act",
        "Lov om midlertidige endringer i lovverket som følge av ankomst av fordrevne fra Ukraina": "amendment_act",
        "Lov om oppheving av lov om erverv av næringsverksemd": "repeal_act",
        "Lov om opphevelse av og endringer i gjeldende lovgivning om allmenninger m.v.": "repeal_act",
        "Lov om ikraftsetting av straffeloven 2005 (straffelovens ikraftsettingslov)": "entry_into_force_act",
        "Lov om ikrafttredelse av ny gjeldsforhandlings- og konkurslovgivning m m": "entry_into_force_act",
        "Lov om endring av juridisk kjønn": None,  # a law in its own right
        "Lov om fastsetjing og endring av kommune- og fylkesgrenser (inndelingslova)": None,
        "Lov om rettergangsordningens ikrafttræden": None,
        "Lov om behandlingsmåten i forvaltningssaker (forvaltningsloven)": None,
    }
    for title, kind in kinds.items():
        assert act_kind_of(_law("2020-01-01-1", title)) == kind, title
    assert act_kind_of({"type": "forskrift", "title": "Forskrift om endringer i forskrift om x"}) is None


def test_the_collection_is_lovdatas_folder_from_the_dokid():
    assert [collection_of({"dokid": d}) for d in ("NL/lov/1967-02-10", "SF/forskrift/2010-11-12-1426",
                                                    "DEL/forskrift/2011-12-16-1253", "INS/forskrift/2005-01-01-1",
                                                    "STV/forskrift/2025-12-22-2790")] == ["nl", "sf", "del", "ins", "stv"]
    assert collection_of({"dokid": "XX/forskrift/2000-01-01-1"}) is None and collection_of({}) is None


def _kinds_graph():
    base, amend, repeal = "law:1967-02-10-0", "law:2024-06-21-40", "law:2024-12-20-90"
    other = "law:2011-06-24-30"
    target = section(base, "p28", "28", "klage")
    sources = [section(amend, "p1", "I"), section(repeal, "p1", "1"), section(other, "p1", "2-1")]
    documents = [
        _law("1967-02-10-0", "Lov om behandlingsmåten i forvaltningssaker"),
        _law("2024-06-21-40", "Lov om endringer i forvaltningsloven"),
        _law("2024-12-20-90", "Lov om oppheving av lov om x"),
        _law("2011-06-24-30", "Lov om kommunale helse- og omsorgstjenester m.m."),
        {"id": "forskrift:2010-11-12-1426", "type": "forskrift", "title": "Forskrift", "eli": None, "dokid": "SF/forskrift/2010-11-12-1426"},
        {"id": "forskrift:2011-12-16-1253", "type": "forskrift", "title": "Delegering", "eli": None, "dokid": "DEL/forskrift/2011-12-16-1253"},
        {"id": "forskrift:2025-12-22-2790", "type": "forskrift", "title": "Stortingsvedtak", "eli": None, "dokid": "STV/forskrift/2025-12-22-2790"},
    ]
    edges = [edge("HENVISER_TIL", s["id"], target["id"]) for s in sources]
    edges += [edge("HJEMLER", "forskrift:2010-11-12-1426", target["id"], "metadata basedOn"),
              edge("HJEMLER", "forskrift:2011-12-16-1253", target["id"], "metadata basedOn")]
    return LawGraph([*documents, target, *sources], edges)


def test_document_kinds_say_what_the_counts_hold():
    kinds = document_kinds(_kinds_graph())
    assert kinds["laws"] == {"documents": 4, "laws_in_their_own_right": 2, "amendment_acts": 1, "repeal_acts": 1,
                             "entry_into_force_acts": 0}
    assert kinds["regulations_pack"] == {"documents": 3, "delegations": 1, "regulations": 1, "storting_resolutions": 1,
                                         "without_a_known_collection": 0}
    assert kinds["act_kind_basis"] == "title"


def test_acts_that_amend_are_counted_apart_by_refs_and_do_not_decide_the_order_of_top():
    g = _kinds_graph()
    record = referring_to(g, "LOV-1967-02-10 § 28", {"1967-02-10": None})
    totals = record["totals"]
    assert totals["referring_documents"] == 5 and totals["referring_laws"] == 3 and totals["referring_regulations"] == 2
    assert totals["referring_laws_in_their_own_right"] == 1
    assert totals["referring_acts_that_amend_repeal_or_put_into_force"] == 2
    assert totals["referring_by_collection"] == {"del": 1, "nl": 3, "sf": 1}
    assert {r["id"]: r["act_kind"] for r in record["referring"] if r["type"] == "law"} == {
        "law:2011-06-24-30": None, "law:2024-06-21-40": "amendment_act", "law:2024-12-20-90": "repeal_act"}
    top = most_referenced(g, "section", 5)
    assert top["ordered_by"] == "referring_documents_without_amending_acts"
    assert [(r["referring_documents"], r["of_which_amending_acts"], r["referring_documents_without_amending_acts"])
            for r in top["rows"]] == [(5, 2, 3)]


def test_top_puts_a_target_that_laws_refer_to_before_one_only_amendment_acts_refer_to():
    one, two = _law("2000-01-01-1", "Lov om en ting"), _law("2000-01-01-2", "Lov om to ting")
    acts = [_law(f"2024-01-0{n}-{n}", "Lov om endringer i lov om en ting") for n in (1, 2, 3)]
    others = [_law(f"2010-01-0{n}-{n}", f"Lov om noe {n}") for n in (1, 2)]
    edges = [edge("HENVISER_TIL", a["id"], one["id"]) for a in acts] + [edge("HENVISER_TIL", o["id"], two["id"]) for o in others]
    rows = most_referenced(LawGraph([one, two, *acts, *others], edges), "document", 5)["rows"]
    assert [(r["id"], r["referring_documents"], r["of_which_amending_acts"]) for r in rows] == [
        (two["id"], 2, 0), (one["id"], 3, 3)]
