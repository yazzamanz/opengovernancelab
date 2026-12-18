"""ogl_ontology.links.chain: services and regulations that share a legal basis (issue #23)."""

from __future__ import annotations

from ogl_ontology.links import CONTEXT_TYPE, BasedOnIndex, shared_basis
from ogl_ontology.links.chain import summarise

RL = "1998-07-17-56"  # regnskapsloven
LAWS = {RL: "https://lovdata.no/eli/lov/1998/07/17/56"}

REGULATIONS = {
    "forskrift:2006-09-07-1062": {
        "id": "forskrift:2006-09-07-1062",
        "eli": "https://lovdata.no/eli/forskrift/2006/09/07/1062",
        "title": "Forskrift til utfylling og gjennomføring mv. av regnskapsloven",
        "short_title": "Forskrift til regnskapsloven",
    },
    "forskrift:1998-07-17-1555": {"id": "forskrift:1998-07-17-1555", "eli": "e", "title": "Delegering"},
}


def edge(regulation: str, href: str, n: int = 1) -> dict:
    """A ``based_on.jsonl`` row as ``export_regulations`` writes it."""
    return {
        "from_id": regulation,
        "edge_id": f"edge:HJEMLER:{regulation}:{n}",
        "href": href,
        "resolved_node_id": None,
        "resolution_status": "resolved_section",
        "evidence": "metadata basedOn",
    }


BASED_ON = [
    edge("forskrift:2006-09-07-1062", f"lov/{RL}/§8-2", 1),
    edge("forskrift:2006-09-07-1062", f"lov/{RL}/§3-1", 2),
    edge("forskrift:1998-07-17-1555", f"lov/{RL}/§3-1", 3),
    edge("forskrift:1970-01-01-1", "lov/1970-01-16-1/§10.", 4),  # law not in the pack, trailing dot
    edge("forskrift:2006-09-07-1062", "forskrift/2004-12-01-1558", 5),  # based on another regulation
    edge("forskrift:1999-01-01-9", "lov/1814-05-17/§75", 6),  # law with no number
]


def service_link(target_url: str, n: int = 1, service: str = "service:brreg:ZS") -> dict:
    """An asserted ``HAR_LOVHJEMMEL`` record with the fields the join reads."""
    return {
        "id": f"link:{n:020x}",
        "type": "HAR_LOVHJEMMEL",
        "link_class": "asserted",
        "from": service,
        "service_uri": f"https://data.brreg.no/x/{service}",
        "to": "section:x",
        "to_document": f"law:{target_url.split('/lov/')[1].split('/')[0]}",
        "target_status": "current",
        "target_url": target_url,
    }


def run(links: list[dict]) -> list[dict]:
    return shared_basis(links, BasedOnIndex(BASED_ON, LAWS), REGULATIONS, LAWS)


def test_regulation_on_the_same_section_is_a_section_match():
    got = run([service_link(f"https://lovdata.no/dokument/NL/lov/{RL}/§8-2")])
    by_regulation = {r["regulation_id"]: r for r in got}
    hit = by_regulation["forskrift:2006-09-07-1062"]
    assert hit["match"] == "section" and hit["section_number"] == "8-2"
    assert [e["href"] for e in hit["based_on_edges"]] == [f"lov/{RL}/§8-2"]  # only the edge that matched
    assert hit["regulation_title"] == "Forskrift til regnskapsloven"
    assert hit["regulation_eli"] == "https://lovdata.no/eli/forskrift/2006/09/07/1062"
    # The other regulation is under the same law but another section.
    other = by_regulation["forskrift:1998-07-17-1555"]
    assert other["match"] == "law" and [e["section_number"] for e in other["based_on_edges"]] == ["3-1"]
    assert len(got) == 2


def test_records_are_context_and_never_a_legal_basis_link():
    link = service_link(f"https://lovdata.no/dokument/NL/lov/{RL}/§8-2")
    for record in run([link]):
        assert record["type"] == CONTEXT_TYPE != "HAR_LOVHJEMMEL"
        assert (record["link_class"], record["method"]) == ("context", "shared_legal_basis")
        assert record["confidence"] is None and record["review_status"] is None
        assert record["service_id"] == link["from"] and record["service_link_id"] == link["id"]
        assert record["id"].startswith("link:") and len(record["id"]) == 25 and record["id"] != link["id"]


def test_law_level_service_link_gives_only_law_matches():
    got = run([service_link(f"https://lovdata.no/dokument/NL/lov/{RL}")])
    assert {r["match"] for r in got} == {"law"} and len(got) == 2
    assert all(len(r["based_on_edges"]) >= 1 for r in got)
    bare = run([service_link(f"https://lovdata.no/dokument/NL/lov/{RL}/§")])
    assert {r["match"] for r in bare} == {"law"}


def test_law_outside_the_pack_still_joins_and_section_text_is_normalised():
    got = run([service_link("https://lovdata.no/dokument/NL/lov/1970-01-16-1/§10")])
    assert [(r["regulation_id"], r["match"]) for r in got] == [("forskrift:1970-01-01-1", "section")]
    assert got[0]["regulation_in_pack"] is False and got[0]["regulation_title"] is None


def test_law_without_a_number_joins_on_the_lovdata_id():
    got = run([service_link("https://lovdata.no/dokument/NL/lov/1814-05-17/§75")])
    assert [(r["regulation_id"], r["match"], r["lov_id"]) for r in got] == [
        ("forskrift:1999-01-01-9", "section", "1814-05-17")
    ]


def test_regulation_to_regulation_edges_and_non_law_targets_do_not_join():
    index = BasedOnIndex(BASED_ON, LAWS)
    assert (index.edges, index.edges_to_laws, index.edges_unparsed) == (6, 5, 0)
    assert "forskrift:2006-09-07-1062" in index.regulations_under(RL)
    assert index.regulations_under("2004-12-01-1558") == {}
    assert run([service_link("https://lovdata.no/dokument/NL/lov/2011-06-24-30/§3-1")]) == []
    not_a_law = dict(service_link(f"https://lovdata.no/dokument/NL/lov/{RL}"), target_url="https://www.nav.no/")
    assert run([not_a_law]) == []


def test_summary_counts_per_law():
    links = [
        service_link(f"https://lovdata.no/dokument/NL/lov/{RL}/§8-2", 1, "service:brreg:ZS"),
        service_link(f"https://lovdata.no/dokument/NL/lov/{RL}/§8-2", 2, "service:brreg:ZR"),
        service_link("https://lovdata.no/dokument/NL/lov/2011-06-24-30/§3-1", 3, "service:brreg:ZR"),
    ]
    index = BasedOnIndex(BASED_ON, LAWS)
    records = shared_basis(links, index, REGULATIONS, LAWS)
    summary = summarise(links, records, index)
    assert summary["service_links"] == 3 and summary["service_links_with_regulations"] == 2
    assert summary["services"] == 2 and summary["services_with_regulations"] == 2
    assert summary["context_records"] == 4 and summary["context_records_by_match"] == {"section": 2, "law": 2}
    assert summary["distinct_regulations"] == 2 and summary["distinct_regulations_on_same_section"] == 1
    assert summary["laws"][f"law:{RL}"] == {
        "target_status": "current",
        "services": 2,
        "service_links": 2,
        "regulations_under_law": 2,
        "regulations_on_same_section": 1,
    }
    assert summary["laws"]["law:2011-06-24-30"]["regulations_under_law"] == 0
