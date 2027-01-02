"""ogl_ontology.links.asserted: catalogue-stated legal links resolved to law-graph nodes (issue #23)."""

from __future__ import annotations

import io
import os
import tarfile
from pathlib import Path

import pytest

from ogl_ontology.ids import resolve_legal_ref
from ogl_ontology.links import LINK_TYPE, PackSectionIndex, link_id, resolve_asserted_link, resolve_asserted_links
from ogl_ontology.links.asserted import TARGET_STATUSES, summarise

HOL = "2011-06-24-30"
LAWS = {HOL: "https://lovdata.no/eli/lov/2011/06/24/30", "1997-02-28-19": "https://lovdata.no/eli/lov/1997/02/28/19"}


class FakeIndex:
    """Section ids as a law graph would hold them; nothing else is known."""

    def __init__(self, laws):
        self.laws = laws
        self.asked: list[str] = []

    def sections(self, lov_id):
        self.asked.append(lov_id)
        return self.laws.get(lov_id)


INDEX = {
    HOL: {
        "3-1": [f"section:{HOL}:kapittel-3-paragraf-1"],
        "3-2a": [f"section:{HOL}:kapittel-3-paragraf-2a"],
        "9": [f"section:{HOL}:kapittel-9-a", f"section:{HOL}:kapittel-9-b"],
    }
}


def source_link(target_url: str, n: int = 1) -> dict:
    """A ``service_legal_link`` record with the fields the connector writes."""
    return {
        "id": f"link:{n:020x}",
        "type": "service_legal_link",
        "service_id": "service:brreg:103",
        "service_uri": "https://data.brreg.no/oppgaveregisteret/api/skjema/103",
        "pattern": "direct_url",
        "predicate": "http://purl.org/vocab/cpsv#follows",
        "target_url": target_url,
        "asserted_by": "source",
        "provenance": {"source": "fdk", "retrieved_at": "2026-12-18T12:00:00Z", "licence": "CC0-1.0"},
    }


def resolve(url: str, index=None) -> dict:
    return resolve_asserted_link(source_link(url), index or FakeIndex(INDEX), LAWS)


def test_section_link_points_at_the_section_node_from_the_law_graph():
    got = resolve(f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-1")
    assert got["to"] == f"section:{HOL}:kapittel-3-paragraf-1"
    assert got["to_document"] == f"law:{HOL}"
    assert (got["target_granularity"], got["target_status"]) == ("section", "current")
    assert got["target_eli"] == LAWS[HOL] and got["target_eli_source"] == "pack"
    assert got["resolution_notes"] == []


def test_asserted_links_carry_no_score_and_keep_their_source():
    link = source_link(f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-1")
    got = resolve_asserted_link(link, FakeIndex(INDEX), LAWS)
    assert (got["type"], got["link_class"], got["method"]) == (LINK_TYPE, "asserted", "source_asserted")
    assert got["confidence"] is None and got["review_status"] is None
    assert got["from"] == link["service_id"] and got["service_uri"] == link["service_uri"]
    assert got["source_link_id"] == link["id"] and got["target_url"] == link["target_url"]
    assert got["source_predicate"] == link["predicate"] and got["provenance"] == link["provenance"]
    assert got["id"] == link_id(link["id"]) and got["id"].startswith("link:") and len(got["id"]) == 25
    assert got["id"] != link["id"]


def test_section_id_is_looked_up_never_built():
    # The number is real-looking but the law graph has no such section.
    got = resolve(f"https://lovdata.no/dokument/NL/lov/{HOL}/§99-9")
    assert got["to"] == f"law:{HOL}" and got["target_granularity"] == "law"
    assert got["section_number"] == "99-9"
    assert got["resolution_notes"] == ["section_not_found_in_law_graph"]


def test_written_citation_resolves_to_the_section_not_a_glued_number():
    """QA review of #32: "§ 3-1 om …" was once read as section "3-1om"."""
    got = resolve("lov 24. juni 2011 nr. 30 § 3-1 om kommunens ansvar")
    assert got["section_number"] == "3-1"
    assert got["to"] == f"section:{HOL}:kapittel-3-paragraf-1"
    assert (got["target_granularity"], got["target_status"]) == ("section", "current")
    assert got["resolution_notes"] == []


def test_letter_suffix_is_matched_whatever_the_spacing_or_case():
    assert resolve(f"https://lovdata.no/lov/{HOL}/§3-2 A")["to"] == f"section:{HOL}:kapittel-3-paragraf-2a"


def test_ambiguous_section_number_stays_at_law_level_with_candidates():
    got = resolve(f"https://lovdata.no/dokument/NL/lov/{HOL}/§9")
    assert got["to"] == f"law:{HOL}" and got["target_granularity"] == "law"
    assert got["resolution_notes"] == ["section_number_ambiguous_in_law_graph"]
    assert got["section_candidates"] == [f"section:{HOL}:kapittel-9-a", f"section:{HOL}:kapittel-9-b"]


def test_bare_section_sign_resolves_to_the_law_and_says_so():
    got = resolve(f"https://lovdata.no/dokument/NL/lov/{HOL}/§")
    assert (got["to"], got["target_granularity"], got["section_raw"]) == (f"law:{HOL}", "law", "")
    assert got["resolution_notes"] == ["bare_section_sign_in_source"]


def test_law_outside_the_pack_is_kept_flagged_and_not_called_repealed():
    index = FakeIndex(INDEX)
    got = resolve("https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4", index)
    assert got["target_status"] == "not_in_current_pack"
    assert got["to"] == "law:1994-06-03-15" and got["target_granularity"] == "law"
    assert got["target_eli"] == "https://lovdata.no/eli/lov/1994/06/03/15" and got["target_eli_source"] == "rule"
    assert got["resolution_notes"] == ["law_not_in_current_pack", "section_not_looked_up_law_not_in_pack"]
    assert index.asked == []  # no lookup in a graph that cannot have the law
    assert "repealed" not in TARGET_STATUSES


def test_current_law_missing_from_the_graph_is_reported():
    got = resolve("https://lovdata.no/dokument/NL/lov/1997-02-28-19/§25-1")
    assert (got["to"], got["target_status"]) == ("law:1997-02-28-19", "current")
    assert got["resolution_notes"] == ["law_graph_missing_for_law"]


def test_regulation_target_gets_the_forskrift_id_and_is_unverified():
    got = resolve("https://lovdata.no/dokument/SF/forskrift/2011-12-16-1256/§3")
    assert got["to"] == got["to_document"] == "forskrift:2011-12-16-1256"
    assert (got["target_granularity"], got["target_status"]) == ("forskrift", "unverified")
    assert got["resolution_notes"] == ["regulation_not_checked_against_pack", "regulation_section_not_looked_up"]


@pytest.mark.parametrize("url", ["https://www.nav.no/samarbeidspartner", "https://eur-lex.europa.eu/eli/dir/2010/40", "", None])
def test_non_lovdata_target_is_kept_unresolved(url):
    link = source_link("x")
    link["target_url"] = url
    got = resolve_asserted_link(link, FakeIndex(INDEX), LAWS)
    assert got["to"] is None and got["to_document"] is None and got["target_eli"] is None
    assert got["target_status"] == "unresolved" and got["target_url"] == url
    assert got["resolution_notes"] == ["target_not_a_lovdata_document"]


def test_every_input_link_gives_one_output_link_in_order():
    urls = [
        f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-1",
        "https://lovdata.no/dokument/NL/lov/1970-01-16-1/§",
        "https://www.nav.no/",
        f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-1",  # a second service may state the same target
    ]
    links = [source_link(url, n) for n, url in enumerate(urls)]
    got = resolve_asserted_links(links, FakeIndex(INDEX), LAWS)
    assert [g["source_link_id"] for g in got] == [link["id"] for link in links]
    assert len({g["id"] for g in got}) == len(links)
    assert all(g["target_status"] in TARGET_STATUSES for g in got)
    summary = summarise(got)
    assert summary["links"] == 4 and summary["services"] == 1
    assert summary["target_status"] == {"current": 2, "not_in_current_pack": 1, "unresolved": 1}
    assert summary["resolved_to_section_node"] == 2 and summary["with_target_eli"] == 3
    assert summary["laws_not_in_current_pack"] == ["law:1970-01-16-1"]


def test_pack_index_reads_section_ids_from_the_real_law_graph():
    pack = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    if not pack.is_file():
        pytest.skip("NLOD laws pack not available")
    index = PackSectionIndex(pack)
    sections = index.sections(HOL)
    assert sections["3-1"] == [f"section:{HOL}:kapittel-3-paragraf-1"]
    assert index.sections("1970-01-16-1") is None  # not in the current-laws pack
    citation = resolve_asserted_link(source_link("lov 24. juni 2011 nr. 30 § 3-1 om kommunens ansvar"), index)
    assert citation["to"] == f"section:{HOL}:kapittel-3-paragraf-1" and citation["resolution_notes"] == []
    # A law with no number: Lovdata writes 1814-05-17, the graph node is law:1814-05-17-0.
    assert len(index.sections("1814-05-17")) > 100
    grunnloven = resolve_asserted_link(source_link("https://lovdata.no/dokument/NL/lov/1814-05-17/§100"), index)
    assert grunnloven["to_document"] == "law:1814-05-17-0"
    assert grunnloven["to"].startswith("section:1814-05-17-0:") and grunnloven["target_granularity"] == "section"
    got = resolve_asserted_link(source_link(f"https://lovdata.no/dokument/NL/lov/{HOL}/§3-1"), index)
    assert got["to"] == f"section:{HOL}:kapittel-3-paragraf-1"


def pack_of(tmp_path, **heads):
    """A pack with one file per ``nl_<date>_<number>``: the header of each as given."""
    pack = tmp_path / "laws.tar.bz2"
    with tarfile.open(pack, "w:bz2") as archive:
        for name, head in heads.items():
            member = tarfile.TarInfo("nl/" + name.replace("_", "-") + ".xml")
            member.size = len(head.encode())
            archive.addfile(member, io.BytesIO(head.encode()))
    return pack


def head(lov_id, title, eli):
    return f'<header><dd class="dokid">NL/lov/{lov_id}</dd><dd class="title">{title}</dd><dd class="eli">/eli/lov/{eli}</dd></header>'


@pytest.fixture
def newer_pack(tmp_path):
    """Lovdata's pack some day after the list in the repository: one law is new, and petroleumsskatteloven is gone."""
    return pack_of(tmp_path, nl_20110624_030=head(HOL, "Lov om kommunale helse- og omsorgstjenester m.m. (helse- og omsorgstjenesteloven)", "2011/06/24/30"),
                   nl_20270105_001=head("2027-01-05-1", "Lov om prøving (prøvingsloven)", "2027/01/05/01"), nl_18140517_000="")


def test_a_law_in_the_pack_and_in_no_list_is_found_by_its_name(newer_pack):
    """Issue #1589. The same for a law that is in the list and not in the pack: it is not called current."""
    from ogl_ontology.groups import _legal
    index = PackSectionIndex(newer_pack)
    assert resolve_legal_ref("prøvingsloven kapittel 1")["status"] == "unparsed"
    found = _legal("prøvingsloven kapittel 1", index, None)
    assert (found["document"], found["eli"]) == ("law:2027-01-05-1", "https://lovdata.no/eli/lov/2027/01/05/01") and found["status"] != "not_in_current_pack"
    assert resolve_legal_ref("barnehageloven § 1")["status"] == "resolved"
    assert _legal("lov 17. juni 2005 nr. 64 § 1", index, None)["status"] == "not_in_current_pack"


def test_the_laws_in_force_are_those_of_the_pack_and_not_of_the_pinned_list(newer_pack):
    """Petroleumsskatteloven was in the list of December 2026 and was repealed on 1 January 2027; a law newer than the list is in no list."""
    laws = PackSectionIndex(newer_pack).laws()
    assert laws[HOL] == "https://lovdata.no/eli/lov/2011/06/24/30" and laws["2027-01-05-1"] == "https://lovdata.no/eli/lov/2027/01/05/01" and laws["1814-05-17"] is None and "1975-06-13-35" not in laws
    got = resolve_asserted_links([source_link("https://lovdata.no/dokument/NL/lov/1975-06-13-35")], FakeIndex(INDEX), laws)[0]
    assert (got["to"], got["target_status"]) == ("law:1975-06-13-35", "not_in_current_pack")
