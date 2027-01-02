"""ogl_ontology.ids: id builders and the legal-reference resolver (issue #4)."""

from __future__ import annotations

import json
import os
import tarfile
from pathlib import Path

import pytest

from ogl_ontology import ids
from ogl_ontology.ids.legal import law_graph_id, parse_document_ref
from ogl_ontology.ids.pack import laws_of_pack
from ogl_ontology.ids.resolve_legal_ref import current_laws, main, resolve_legal_ref, resolve_legal_refs
from public_services.model import service_id as connector_service_id
from public_services.sources import fdk

HOL = "2011-06-24-30"
HOL_ELI = "https://lovdata.no/eli/lov/2011/06/24/30"


# ------------------------------------------------------------------ lov_id and ELI


@pytest.mark.parametrize(
    "lov_id, eli",
    [
        (HOL, HOL_ELI),
        ("1884-06-14-3", "https://lovdata.no/eli/lov/1884/06/14/03"),  # number padded to two digits
        ("1814-05-17", "https://lovdata.no/eli/lov/1814/05/17/0"),  # no number
        ("2023-12-20-110", "https://lovdata.no/eli/lov/2023/12/20/110"),
    ],
)
def test_canonical_eli_and_back(lov_id, eli):
    assert ids.canonical_eli(lov_id) == eli
    assert ids.lov_id_from_eli(eli) == ("lov", lov_id)


def test_every_law_in_the_pack_round_trips():
    laws = current_laws()
    assert len(laws) == 738
    assert all(laws.values())  # every law's header states its ELI
    for lov_id, eli in laws.items():
        assert ids.canonical_eli(lov_id) == eli
        assert ids.lov_id_from_eli(eli) == ("lov", lov_id)
    assert len({ids.canonical_eli(lov_id) for lov_id in laws}) == 738  # no two laws share an ELI


def test_forskrift_eli_matches_the_contract_example():
    assert ids.canonical_eli("2011-12-16-1256", "forskrift") == "https://lovdata.no/eli/forskrift/2011/12/16/1256"
    assert ids.lov_id_from_eli("/eli/forskrift/2011/12/16/1256") == ("forskrift", "2011-12-16-1256")


def test_lov_id_is_normalised_not_renumbered():
    assert ids.normalise_lov_id("1884-06-14-03") == "1884-06-14-3"
    assert ids.normalise_lov_id("1814-05-17-0") == "1814-05-17"
    assert ids.law_graph_id(HOL) == "law:2011-06-24-30"
    # A law with no number: Lovdata writes 1814-05-17, the law graph node has -0.
    assert ids.law_graph_id("1814-05-17") == "law:1814-05-17-0"
    assert ids.lov_id_from_any("law:1814-05-17-0") == "1814-05-17"
    assert resolve_legal_ref("LOV-1814-05-17")["law_graph_id"] == "law:1814-05-17-0"
    assert ids.law_graph_id("2011-12-16-1256", "forskrift") == "forskrift:2011-12-16-1256"
    with pytest.raises(ids.InvalidLegalId):
        ids.law_graph_id(HOL, "rundskriv")


@pytest.mark.parametrize(
    "bad", ["", "helsepersonelloven", "2011-6-24-30", "2011-13-24-30", "2011-06-32-30", "2011-02-31-5", "2011-06-31-1"]
)
def test_bad_ids_are_rejected(bad):
    with pytest.raises(ids.InvalidLegalId):
        ids.normalise_lov_id(bad)


def test_bad_eli_and_kind_are_rejected():
    with pytest.raises(ids.InvalidLegalId):
        ids.lov_id_from_eli("https://lovdata.no/dokument/NL/lov/2011-06-24-30")
    with pytest.raises(ids.InvalidLegalId):
        ids.canonical_eli(HOL, "rundskriv")


@pytest.mark.parametrize(
    "ref, form, kind",
    [
        ("https://lovdata.no/dokument/NL/lov/2011-06-24-30", "document_url", "lov"),
        ("http://www.lovdata.no/dokument/NL/lov/2011-06-24-30/KAPITTEL_3#%C2%A73-1", "document_url", "lov"),
        ("https://lovdata.no/dokument/NLE/lov/2011-06-24-30", "document_url", "lov"),
        ("https://lovdata.no/lov/2011-06-24-30/§3-1", "document_url", "lov"),
        ("lov/2011-06-24-30/§12-7", "document_url", "lov"),  # href form in the law graph
        ("NL/lov/2011-06-24-30", "document_url", "lov"),
        (HOL_ELI, "eli", "lov"),
        ("/eli/lov/2011/06/24/30", "eli", "lov"),
        (HOL_ELI + "/nob", "eli", "lov"),
        ("LOV-2011-06-24-30", "dokid", "lov"),
        ("law:2011-06-24-30", "law_graph_id", "lov"),
        (HOL, "lov_id", None),
        ("lov 24. juni 2011 nr. 30 om kommunale helse- og omsorgstjenester", "citation", "lov"),
        ("Lov av 24 juni 2011 nr 30 § 3-1", "citation", "lov"),
    ],
)
def test_lov_id_from_any_form(ref, form, kind):
    assert ids.lov_id_from_any(ref) == HOL
    parsed = parse_document_ref(ref)
    assert (parsed["form"], parsed["kind"]) == (form, kind)


def test_citation_without_number_and_forskrift_forms():
    assert ids.lov_id_from_any("lov 17. mai 1814") == "1814-05-17"
    assert ids.lov_id_from_any("forskrift 16. desember 2011 nr. 1256") == "2011-12-16-1256"
    assert ids.lov_id_from_any("FOR-2011-12-16-1256") == "2011-12-16-1256"
    assert ids.lov_id_from_any("https://lovdata.no/dokument/SF/forskrift/2011-12-16-1256") == "2011-12-16-1256"


@pytest.mark.parametrize(
    "ref",
    [
        "Helsepersonelloven",  # a title is never turned into an id
        "https://example.org/lov/2011-06-24-30x",
        "https://lovdata.no/dokument/NL/lov/2011-06-24-30-",
        "https://lovdata.no/dokument/NL/lov/2011-06-244",
        "https://lovdata.no/eli/lov/2011/13/24/30",
        "lov 24. brumaire 2011 nr. 30",
        "",
    ],
)
def test_unknown_forms_give_no_id(ref):
    assert ids.lov_id_from_any(ref) is None


# ------------------------------------------------------------------------ sections


@pytest.mark.parametrize(
    "text, number, raw",
    [
        ("/KAPITTEL_10-1#%C2%A725-1", "25-1", "25-1"),
        ("/§4", "4", "4"),
        ("/§3-2a", "3-2a", "3-2a"),
        (" § 3-2 a", "3-2a", "3-2 a"),
        ("#§2 A-1", "2A-1", "2 A-1"),
        (" §§ 17aa", "17aa", "17aa"),
        # A word after the number is not a letter suffix (QA review of ae57f6c).
        (" § 4 og 5", "4", "4 og 5"),
        (" §§ 4 og 5", "4", "4 og 5"),
        (" § 4 i loven", "4", "4 i loven"),
        (" § 3-1 om helse", "3-1", "3-1 om helse"),
        (" § 1 jf. § 2", "1", "1 jf. § 2"),
        (" § 19 og", "19", "19 og"),
        (" § 4 å gjøre", "4", "4 å gjøre"),
        (" § 4 e-post", "4", "4 e-post"),
        (" § 12 a-c", "12", "12 a-c"),
        (" § 3-2 a, b og c", "3-2a", "3-2 a, b og c"),
        (" § 3 a.", "3a", "3 a."),
        # A list point is not a part of the number (issue #350), unless the bracket closes one opened before the §.
        (" § 5-4 a)", "5-4", "5-4 a)"),
        (" § 8-1 L.2", "8-1", "8-1 L.2"),
        ("uføretrygd (§ 20-7 a)", "20-7a", "20-7 a)"),
        ("1) jf. § 18 c)", "18", "18 c)"),
        (" § 5-6lov", None, "5-6lov"),
        ("/§3-3-1", "3-3-1", "3-3-1"),  # three levels, as in forskrift/2016-11-23-1360
        ("/§3-3-1-4", None, "3-3-1-4"),  # never cut a longer number short
        ("/§", None, ""),  # bare § in a Brreg link
        ("/§ første ledd", None, "første ledd"),
        ("/KAPITTEL_3", None, None),
        ("", None, None),
    ],
)
def test_section_number(text, number, raw):
    assert ids.section_number(text) == (number, raw)


# ------------------------------------------------------------------------ resolver


def test_resolves_a_section_link_to_the_stated_eli():
    got = resolve_legal_ref("https://lovdata.no/dokument/NL/lov/1997-02-28-19/KAPITTEL_10-1#%C2%A725-1")
    assert got == {
        "input": "https://lovdata.no/dokument/NL/lov/1997-02-28-19/KAPITTEL_10-1#%C2%A725-1",
        "form": "document_url",
        "kind": "lov",
        "lov_id": "1997-02-28-19",
        "eli": "https://lovdata.no/eli/lov/1997/02/28/19",
        "eli_source": "pack",
        "in_current_laws": True,
        "law_graph_id": "law:1997-02-28-19",
        "section_number": "25-1",
        "section_raw": "25-1",
        "sections": ["25-1"],
        "section_range": [],
        "places": [{"section": "25-1"}],
        "unread": [],
        "candidates": [],
        "granularity": "section",
        "status": "resolved",
    }


def test_written_citation_does_not_report_a_glued_section():
    got = resolve_legal_ref("lov 24. juni 2011 nr. 30 § 3-1 om kommunens ansvar")
    assert (got["section_number"], got["granularity"], got["status"]) == ("3-1", "section", "resolved")
    assert resolve_legal_ref("lov 24. juni 2011 nr. 30 § 4 og 5")["section_number"] == "4"


def test_bare_paragraph_sign_resolves_to_the_law_only():
    got = resolve_legal_ref("https://lovdata.no/dokument/NL/lov/1970-01-16-1/§")
    assert (got["lov_id"], got["granularity"], got["section_number"], got["section_raw"]) == (
        "1970-01-16-1",
        "law",
        None,
        "",
    )
    # The 1970 law is not in the current-laws pack, so the ELI comes from the rule.
    assert got["status"] == "not_in_current_laws"
    assert (got["eli"], got["eli_source"]) == ("https://lovdata.no/eli/lov/1970/01/16/01", "rule")


def test_law_outside_the_pack_is_reported_not_resolved():
    got = resolve_legal_ref("https://lovdata.no/dokument/NL/lov/1900-01-01-99", laws={})
    assert got["status"] == "not_in_current_laws" and got["in_current_laws"] is False
    assert (got["eli"], got["eli_source"]) == ("https://lovdata.no/eli/lov/1900/01/01/99", "rule")


def test_law_whose_header_has_no_eli_gets_the_rule_eli():
    got = resolve_legal_ref("LOV-2023-12-20-110", laws={"2023-12-20-110": None})
    assert (got["status"], got["eli_source"]) == ("resolved", "rule")
    assert got["eli"] == "https://lovdata.no/eli/lov/2023/12/20/110"


def test_regulation_is_marked_unverified():
    got = resolve_legal_ref("https://lovdata.no/dokument/SF/forskrift/2011-12-16-1256/§3")
    assert (got["kind"], got["status"], got["granularity"]) == ("forskrift", "regulation_unverified", "section")
    assert got["in_current_laws"] is None and got["eli_source"] == "rule"
    assert got["law_graph_id"] == "forskrift:2011-12-16-1256"
    assert resolve_legal_ref("FOR-2011-12-16-1256")["granularity"] == "regulation"
    from_node = resolve_legal_ref("forskrift:2011-12-16-1256")
    assert (from_node["kind"], from_node["form"]) == ("forskrift", "law_graph_id")


def test_bare_id_is_a_law_only_when_the_pack_has_it():
    assert resolve_legal_ref(HOL)["kind"] == "lov"
    unknown = resolve_legal_ref("2011-12-16-1256")
    assert (unknown["kind"], unknown["eli"], unknown["status"]) == (None, None, "not_in_current_laws")
    assert unknown["lov_id"] == "2011-12-16-1256" and unknown["granularity"] == "unparsed"
    assert unknown["law_graph_id"] is None  # the prefix depends on the kind, which is not known


def test_law_node_id_names_a_law_even_outside_the_pack():
    got = resolve_legal_ref("law:1970-01-16-1")
    assert (got["kind"], got["status"], got["law_graph_id"]) == ("lov", "not_in_current_laws", "law:1970-01-16-1")


def test_unparsed_reference_keeps_every_field_empty():
    got = resolve_legal_ref("https://www.regjeringen.no/no/dokumenter/id123/")
    assert got["status"] == got["granularity"] == "unparsed"
    assert all(got[key] in (None, []) for key in got if key not in ("input", "status", "granularity"))


@pytest.mark.parametrize(
    "url",
    [
        "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4",
        "https://lovdata.no/dokument/NL/lov/1970-01-16-1/§",
        "https://lovdata.no/lov/1997-06-13-44/§8-2",
        "https://lovdata.no/eli/lov/1884/06/14/03",
        "https://lovdata.no/dokument/SF/forskrift/2011-12-16-1256",
        "https://lovdata.no/dokument/NL/lov/1900-01-01-99",
        # Laws Lovdata writes without a number (issue #36), in its three kinds of address; the ELI has the number 0.
        "https://lovdata.no/dokument/NL/lov/1814-05-17/§100",
        "https://lovdata.no/lov/1967-02-10/§28",
        "https://lovdata.no/eli/lov/1967/02/10/0",
        "https://lovdata.no/dokument/NL/lov/1884-06-14-03",
        "https://lovdata.no/lov/1967-02-31",
    ],
)
def test_agrees_with_the_public_service_connector(url):
    mine, theirs = resolve_legal_ref(url), fdk.parse_lovdata_url(url)
    assert mine["lov_id"] == (theirs["lov_id"] or mine["lov_id"])
    assert mine["in_current_laws"] == theirs["in_current_laws"]
    assert mine["granularity"] == theirs["granularity"]
    assert (mine["section_raw"] or None) == theirs["section_raw"]
    if theirs["target_eli"]:
        assert mine["eli"] == theirs["target_eli"]
    if theirs["law_graph_id"]:
        assert mine["law_graph_id"] == theirs["law_graph_id"]


def test_the_connector_gives_every_current_law_the_law_graphs_id_from_each_kind_of_address():
    """Issue #36: 25 current laws have no number, and the connector gave them an id that is no node in the graph."""
    laws = current_laws()
    without_number = [lov_id for lov_id in laws if lov_id.count("-") == 2]
    assert len(without_number) == 25 and all(laws[lov_id].endswith("/0") for lov_id in without_number)
    for lov_id, eli in laws.items():
        for url in (f"https://lovdata.no/dokument/NL/lov/{lov_id}", f"https://lovdata.no/lov/{lov_id}", eli):
            got = fdk.parse_lovdata_url(url)
            assert (got["lov_id"], got["law_graph_id"], got["in_current_laws"], got["target_eli"]) == (lov_id, law_graph_id(lov_id), True, eli), url


def test_cli_prints_one_json_line_per_reference(capsys):
    assert main(["LOV-2011-06-24-30", "nonsense"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2 and '"status": "resolved"' in lines[0] and '"status": "unparsed"' in lines[1]
    assert main([]) == 2


# ------------------------------------------------------------------------ builders


def test_service_id_matches_the_connector():
    cases = [
        ("https://platform.altinn.no/resourceRegistry/ssb-vedtak", None),
        ("https://data.brreg.no/tjenester/103", "103"),
        ("https://example.org/services#abc", "https://example.org/services#abc"),
        ("https://example.org/services/xyz/", None),
    ]
    for uri, identifier in cases:
        assert ids.service_id(
            uri, identifier, source="fdk", host_sources=fdk.PROFILE.id_sources
        ) == connector_service_id(uri, identifier, fdk.PROFILE)
    assert ids.service_id(cases[0][0], source="fdk", host_sources=fdk.PROFILE.id_sources) == "service:altinn:ssb-vedtak"
    with pytest.raises(ids.InvalidId):
        ids.service_id("", source="fdk")


def test_region_id_keeps_leading_zeros():
    assert ids.region_id(131, "0301", "2024-01-01") == "region:131:0301@2024-01-01"
    for args in [(131, 301, "2024-01-01"), (131, "0301", "2024"), ("kommune", "0301", "2024-01-01")]:
        with pytest.raises(ids.InvalidId):
            ids.region_id(*args)


def test_budget_id_from_kapittel_and_post():
    assert ids.budget_id(2025, 571, 60) == "budget:state:2025:0571:60"
    assert ids.budget_id("2025", "0571") == "budget:state:2025:0571"
    assert ids.budget_id_from_post_id(2025, "057160") == ids.budget_id(2025, 571, 60)
    for short in ("123", "57160", 57160, "0571600"):
        with pytest.raises(ids.InvalidId):
            ids.budget_id_from_post_id(2025, short)
    for args in [(25, 571, 60), (2025, 57100, 60), (2025, 571, 600), (2025, "5a", 1)]:
        with pytest.raises(ids.InvalidId):
            ids.budget_id(*args)


def test_kostra_id_keeps_the_code_as_written():
    assert ids.kostra_id("funksjon", "202") == "kostra:funksjon:202"
    assert ids.kostra_id("art", "010") == "kostra:art:010"
    for args in [("tjeneste", "202"), ("funksjon", 202), ("funksjon", "20 2")]:
        with pytest.raises(ids.InvalidId):
            ids.kostra_id(*args)


def test_node_ids_match_what_the_law_graph_emits_for_every_law_in_the_pack():
    """Cross-track check: ``law_graph_id`` must give the id ``law_graph_agent`` writes."""
    pack = Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2")
    if not pack.is_file():
        pytest.skip("NLOD laws pack not available")
    from law_graph_agent.errors import InputError
    from law_graph_agent.parser import parse_law_html

    emitted: dict[str, str] = {}
    with tarfile.open(pack) as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            html = archive.extractfile(member).read().decode("utf-8", "replace")
            try:
                graph = parse_law_html(html, source=member.name, validate=False)
            except InputError:
                continue  # a few historical members have no section body; the agent emits no graph for them
            document = next(n for n in graph["nodes"] if n["type"] == "law")
            emitted[ids.lov_id_from_any(document["id"])] = document["id"]
    laws = laws_of_pack(pack)[0]  # the pack's own, not the list in the repository, which may be from another day (issue #1589)
    assert set(emitted) <= set(laws)
    assert len(emitted) >= 740
    assert any(node_id.endswith("-0") for node_id in emitted.values())
    assert {lov_id: ids.law_graph_id(lov_id) for lov_id in emitted} == emitted


def test_the_reading_address_is_lovdatas_document_path_for_every_document_in_both_packs():
    """No request to lovdata.no: the path is the ``dokid`` Lovdata writes in the header of each pack file."""
    import re

    packs = [Path(os.environ.get("NLOD_PACK") or "/tmp/nlod/gjeldende-lover.tar.bz2"),
             Path(os.environ.get("NLOD_FORSKRIFT_PACK") or "/tmp/nlod/gjeldende-sentrale-forskrifter.tar.bz2")]
    if not all(pack.is_file() for pack in packs):
        pytest.skip("NLOD packs not available")
    header = re.compile(rb'<dd class="dokid">([^<]+)</dd>')
    folders: dict[str, int] = {}
    for pack in packs:
        with tarfile.open(pack) as archive:
            for member in archive:
                if not member.isfile() or not member.name.endswith(".xml"):
                    continue
                found = header.search(archive.extractfile(member).read(20000))
                assert found, f"{member.name} has no dokid"
                dokid = found.group(1).decode("utf-8")
                assert ids.document_url(dokid) == f"https://lovdata.no/dokument/{dokid}", member.name
                assert ids.document_url(dokid, "1") == f"https://lovdata.no/dokument/{dokid}/§1"
                folder = dokid.rsplit("/", 1)[0]
                folders[folder] = folders.get(folder, 0) + 1
    assert set(folders) >= {"NL/lov", "SF/forskrift", "DEL/forskrift"}  # regulations are not all in one folder


# ------------------------------------------------------------- citations by name (issue #253)


@pytest.mark.parametrize("ref, lov_id, number", [
    ("plan- og bygningsloven § 11-10", "2008-06-27-71", "11-10"),
    ("pbl. § 12-1", "2008-06-27-71", "12-1"),
    ("hol. § 3-2", "2011-06-24-30", "3-2"),
    ("opplæringslova § 13-1", "2023-06-09-30", "13-1"),
    ("Grunnloven § 49", "1814-05-17", "49"),
    ("EØS-loven § 2", "1992-11-27-109", "2"),
    ("lov om kommunale helse- og omsorgstjenester m.m. § 3-2", "2011-06-24-30", "3-2"),   # the title without its bracket
    ("Lov om barnehager (barnehageloven) § 10", "2005-06-17-64", "10"),                   # the whole title
    ("kommunelovens § 14-2 første ledd bokstav a", "2018-06-22-83", "14-2"),             # genitive s, words after the number
])
def test_a_citation_by_a_laws_name_resolves_against_the_pinned_titles(ref, lov_id, number):
    got = resolve_legal_ref(ref)
    assert (got["form"], got["lov_id"], got["status"], got["section_number"], got["sections"]) == ("name", lov_id, "resolved", number, [number])
    assert got["kind"] == "lov" and got["law_graph_id"] == law_graph_id(lov_id) and got["eli_source"] == "pack"


def test_a_name_two_current_laws_share_is_not_resolved_to_either():
    got = resolve_legal_ref("forvaltningsloven § 28")
    assert (got["status"], got["lov_id"], got["kind"], got["law_graph_id"]) == ("ambiguous_name", None, None, None)
    assert got["candidates"] == ["1967-02-10", "2025-06-20-81"] and got["sections"] == ["28"]
    assert resolve_legal_ref("fvl. § 28")["lov_id"] == "1967-02-10"   # the abbreviation is the act of 1967's alone


# Wordings of a legal basis on DiBK's checklists for building permits (issue #339), and the section each names. An AI
# session read the sections, and no lawyer has checked them (review_status: unreviewed; PR #330 has the whole key).
DIBK_WORDINGS = {
    "SAK 10 § 5-4 bokstav d": ("forskrift:2010-03-26-488", "5-4"),
    "Sak 10 § 5-4": ("forskrift:2010-03-26-488", "5-4"),
    "SAK10 § 11-4 sjette ledd": ("forskrift:2010-03-26-488", "11-4"),
    "SAK10 § 3-1, A": ("forskrift:2010-03-26-488", "3-1"),
    "SAK10 § 5-4 tredje ledd bokstav b, c, d, i og m": ("forskrift:2010-03-26-488", "5-4"),
    "SAK10 § 5-4, tredje ledd, bokstav j": ("forskrift:2010-03-26-488", "5-4"),
    "jf. SAK10 § 6-2": ("forskrift:2010-03-26-488", "6-2"),
    "TEK 17 §9-9": ("forskrift:2017-06-19-840", "9-9"),
    "TEK17 § 15-8 første ledd": ("forskrift:2017-06-19-840", "15-8"),
    "TEK17 § 8-9.": ("forskrift:2017-06-19-840", "8-9"),
    "TEK17 § 9-3 andre punktum": ("forskrift:2017-06-19-840", "9-3"),
    "jf. TEK17 § 9-4": ("forskrift:2017-06-19-840", "9-4"),
    "og TEK17 § 6-4 første ledd bokstav a, b og d.": ("forskrift:2017-06-19-840", "6-4"),
    "og TEK17 § 8-3": ("forskrift:2017-06-19-840", "8-3"),
    "pbl. 18-1 tredje ledd andre punktum": ("law:2008-06-27-71", "18-1"),
    "pbl. 18-1 tredje ledd andre punktum.": ("law:2008-06-27-71", "18-1"),
    "pbl. § 28.10": ("law:2008-06-27-71", "28-10"),
    "pbl. § 21-4femte ledd andre punktum bokstav b": ("law:2008-06-27-71", "21-4"),
    "Vegloven § 29": ("law:1963-06-21-23", "29"),
    "Plan og bygningsloven § 12-14": ("law:2008-06-27-71", "12-14"),
    "jf. Naturmangfoldloven-nml § 52": ("law:2009-06-19-100", "52"),
    "og Naturmangfoldloven-nml § 53": ("law:2009-06-19-100", "53"),
    "Forurensningsforskriften § 2-8 første ledd": ("forskrift:2004-06-01-931", "2-8"),
}


@pytest.mark.parametrize("ref", DIBK_WORDINGS)
def test_the_wordings_of_the_building_permit_checklists_are_read(ref):
    document, section = DIBK_WORDINGS[ref]
    got = resolve_legal_ref(ref)
    assert (got["status"], got["law_graph_id"], got["sections"]) == ("resolved", document, [section])


def test_a_short_code_is_the_regulations_own_and_not_the_amending_acts():
    from ogl_ontology.ids.citation import citation_names
    own, _ = citation_names("forskrift", "2010-03-26-488", "Forskrift om byggesak (byggesaksforskriften)", "Byggesaksforskriften (SAK 10)")
    assert {"sak10", "sak 10"} <= own
    own, read = citation_names("forskrift", "2026-12-15-2879", "Forskrift om endring i forskrift om byggesak (byggesaksforskriften)", "Endr. i byggesaksforskriften (SAK 10)")
    assert not {"sak10", "sak 10"} & own and "sak 10" in read


def test_a_section_without_a_sign_is_read_in_a_text_only_right_after_a_name():
    got = resolve_legal_refs("Søknad etter pbl. 18-1 tredje ledd og SAK10 § 5-4")
    assert [(r["law_graph_id"], r["sections"], r["input"]) for r in got["refs"]] == [
        ("law:2008-06-27-71", ["18-1"], "pbl. 18-1 tredje ledd"), ("forskrift:2010-03-26-488", ["5-4"], "SAK10 § 5-4")]
    for text in ("barnehageloven 2-3 ganger i året", "KPA 2-1", "pbl. gjelder 2-3, og mer", "kommuneloven 2018-2019"):
        assert resolve_legal_refs(text) == {"input": text, "refs": [], "unread": [text]}, text


def test_what_the_checklists_leave_open_stays_open():
    for ref in ("§ 21-3", "KPA § 2-1.2.1", "Kommuneplanens arealdel § 8", "Veiledning til SAK10 § 8-1"):
        assert resolve_legal_ref(ref)["status"] == "unparsed", ref
    assert resolve_legal_ref("Forvaltningsloven § 35")["status"] == "ambiguous_name"


def test_a_name_no_current_law_has_stays_unparsed():
    for ref in ("plan og bygningslov § 1", "loven § 3-2", "pbl 12", "plan- og bygningsloven", "§ 3-2"):
        got = resolve_legal_ref(ref)
        assert (got["status"], got["lov_id"], got["candidates"]) == ("unparsed", None, []), ref


def test_names_can_be_given_by_the_caller():
    from ogl_ontology.ids.citation import law_names
    names = law_names({"2001-01-01-1": {"title": "Lov om prøving (prøveloven)", "short_title": "Prøveloven – prl"}})
    got = resolve_legal_ref("prl. § 2", laws={}, names=names)
    assert (got["lov_id"], got["status"], got["eli_source"]) == ("2001-01-01-1", "not_in_current_laws", "rule")


@pytest.mark.parametrize("ref, sections, ends", [
    ("lov 27. juni 2008 nr. 71 §§ 11-10 og 11-11", ["11-10", "11-11"], []),
    ("plan- og bygningsloven §§ 11-9 til 11-11", ["11-9", "11-10", "11-11"], [["11-9", "11-11"]]),
    ("LOV-2008-06-27-71 §§ 11-9 – 11-11", ["11-9", "11-10", "11-11"], [["11-9", "11-11"]]),
    ("pbl. §§ 12-1, 12-3 og 12-7 annet ledd", ["12-1", "12-3", "12-7"], []),
    ("pbl. §§ 12-1 og § 12-3", ["12-1", "12-3"], []),
    ("pbl. §§ 12-1 til 13-2", ["12-1", "13-2"], [["12-1", "13-2"]]),          # two chapters: only the ends are known
    ("https://lovdata.no/dokument/NL/lov/2008-06-27-71/§11-10", ["11-10"], []),
])
def test_every_section_of_a_list_or_range_is_returned(ref, sections, ends):
    got = resolve_legal_ref(ref)
    assert (got["lov_id"], got["sections"], got["section_range"], got["section_number"]) == ("2008-06-27-71", sections, ends, sections[0])


def test_after_one_section_sign_only_the_first_number_is_read():
    # "§ 4 og 5" may be § 4 fifth ledd as well as two sections; only §§ says a list.
    assert resolve_legal_ref("lov 24. juni 2011 nr. 30 § 4 og 5")["sections"] == ["4"]
    assert resolve_legal_ref("pbl. § 12-1 og 12-3")["sections"] == ["12-1"]


# --------------------------- lists with a tail, chapters, regulations by name, and what is not read (issue #319)


@pytest.mark.parametrize("ref, places, unread", [
    ("kommuneloven §§ 19-1 andre ledd og 19-4", [{"section": "19-1", "ledd": [2]}, {"section": "19-4"}], []),
    ("kommuneloven §§ 5-1 første og andre ledd, 5-2 bokstav a og § 5-3",
     [{"section": "5-1", "ledd": [1, 2]}, {"section": "5-2", "letter": "a"}, {"section": "5-3"}], []),
    ("kommuneloven § 5-1 første til tredje ledd", [{"section": "5-1", "ledd": [1, 2, 3]}], []),
    ("pbl. § 12-1 og § 12-3", [{"section": "12-1"}, {"section": "12-3"}], []),
    ("pbl. § 12-1 tredje ledd og kapittel 19", [{"section": "12-1", "ledd": [3]}, {"chapter": "19"}], []),
    ("Kommuneloven kapittel 20", [{"chapter": "20"}], []),
    ("kommuneloven kapitlene 17 til 19 og 24", [{"chapter": n} for n in ("17", "18", "19", "24")], []),
    ("pbl. kap. 12 A", [{"chapter": "12A"}], []),
    ("fvl. kapittel VI", [{"chapter": "VI"}], []),
    ("LOV-2018-06-22-83 kapittel 5 og § 7-1", [{"chapter": "5"}, {"section": "7-1"}], []),
    # A list point as the law writes it is a letter in the section, not a part of its number (issue #350).
    ("SAK10 § 5-4 a)", [{"section": "5-4", "letter": "a"}], []),
    ("SAK10 § 5-4 tredje ledd b)", [{"section": "5-4", "ledd": [3], "letter": "b"}], []),
    ("SAK10 § 8-1 L.2", [{"section": "8-1"}], ["L.2"]),
    ("pbl. 5-4 a)", [{"section": "5-4", "letter": "a"}], []),
    ("akvakulturloven § 6 d) med unntak", [{"section": "6", "letter": "d"}], ["unntak"]),
    ("pbl. §§ 5-4 a), 8-1 b) og 8-2", [{"section": "5-4", "letter": "a"}, {"section": "8-1", "letter": "b"}, {"section": "8-2"}], []),
    ("pbl. § 5-4 a) og b)", [{"section": "5-4", "letter": "a"}], ["b)"]),
    ("pbl. § 5-4 a", [{"section": "5-4a"}], []),                                              # by design: "§ 7 a" is § 7a
    # What is not read is said, word for word.
    ("pbl. § 12-1 og 12-3", [{"section": "12-1"}], ["12-3"]),
    ("lov 24. juni 2011 nr. 30 § 4 og 5", [{"section": "4"}], ["5"]),
    ("pbl. §§ 12-1 nr. 2 og 12-3", [{"section": "12-1"}], ["nr. 2 og 12-3"]),
    ("fvl. § 28 siste ledd", [{"section": "28"}], ["siste ledd"]),
    ("straffeloven § 216 i", [{"section": "216"}], ["i"]),
    ("kommuneloven § 5-2 bokstav a og b", [{"section": "5-2", "letter": "a"}], ["b"]),
    ("pbl. kapitlene 12A til 14", [{"chapter": "12A"}, {"chapter": "14"}], ["12A til 14"]),   # what lies between is not known
    ("kommuneloven kapittel 5 i del 2", [{"chapter": "5"}], ["i del 2"]),
    ("barnehageloven § 8 og matloven § 7", [{"section": "8"}], ["matloven § 7"]),
])
def test_every_place_is_read_or_given_as_unread(ref, places, unread):
    got = resolve_legal_ref(ref)
    assert (got["status"], got["places"], got["unread"]) == ("resolved", places, unread)
    assert got["sections"] == [p["section"] for p in places if "section" in p]


@pytest.mark.parametrize("ref, lov_id, place", [
    ("integreringsforskriften § 3", "2020-12-15-2912", {"section": "3"}),
    ("Forskrift til integreringsloven § 3", "2020-12-15-2912", {"section": "3"}),           # not integreringsloven § 3
    ("Forurensningsforskriften § 11-3 bokstav k", "2004-06-01-931", {"section": "11-3", "letter": "k"}),
    ("Bestemmelser om økonomistyring i staten pkt. 6.3.6", "2003-12-12-1939", {"point": "6.3.6"}),
])
def test_a_regulation_is_read_by_its_title(ref, lov_id, place):
    got = resolve_legal_ref(ref)
    assert (got["kind"], got["lov_id"], got["law_graph_id"]) == ("forskrift", lov_id, f"forskrift:{lov_id}")
    assert (got["form"], got["status"], got["places"], got["unread"], got["in_current_laws"]) == ("name", "resolved", [place], [], None)


def test_a_law_comes_before_a_regulation_that_carries_its_name_in_brackets():
    regulations = [("2002-02-02-2", ({"prøveloven"}, set()))]
    from ogl_ontology.ids.citation import law_names
    names = law_names({"2001-01-01-1": {"title": "Lov om prøver (prøveloven)", "short_title": None}})
    assert resolve_legal_ref("prøveloven § 1", {}, names, regulations)["kind"] == "lov"
    assert resolve_legal_ref("prøveloven § 1", {}, [], regulations)["kind"] == "forskrift"


def read(text):
    got = ids.resolve_legal_refs(text)
    return [(r["lov_id"], r["places"]) for r in got["refs"]], got["unread"]


def test_a_bracket_that_closes_an_earlier_one_says_nothing_of_the_letter():
    """"… (skiftelovens § 12 a)", as a regulation in the pack writes it, is § 12a and not point a (issue #350)."""
    assert read("Fradrag (folketrygdloven § 20-7 a)")[0] == [("1997-02-28-19", [{"section": "20-7a"}])]
    assert read("Fradrag etter folketrygdloven § 20-7 a)")[0] == [("1997-02-28-19", [{"section": "20-7", "letter": "a"}])]
    assert read("a) Fradrag (f.eks.) etter folketrygdloven § 20-7 a)")[0] == [("1997-02-28-19", [{"section": "20-7", "letter": "a"}])]


def test_a_text_gives_every_document_it_names_and_the_words_left():
    assert read("Integreringsloven §§ 8 og 14 med integreringsforskriften § 3") == (
        [("2020-11-06-127", [{"section": "8"}, {"section": "14"}]), ("2020-12-15-2912", [{"section": "3"}])], [])
    assert read("Rundskriv R-35, kravet om enkeltvedtak etter sosialtjenesteloven § 17") == (
        [("2009-12-18-131", [{"section": "17"}])], ["Rundskriv R-35, kravet om enkeltvedtak"])
    assert read("lov 17. juni 2005 nr. 64 om barnehager (barnehageloven) § 10 og LOV-2003-12-19-124 § 7") == (
        [("2005-06-17-64", [{"section": "10"}]), ("2003-12-19-124", [{"section": "7"}])], [])
    assert read("Kommuneloven, reglene om særskilt klagenemnd") == ([], ["Kommuneloven, reglene om særskilt klagenemnd"])
    assert read("https://lovdata.no/dokument/NL/lov/2008-06-27-71/§11-10") == ([("2008-06-27-71", [{"section": "11-10"}])], [])


@pytest.mark.parametrize("text", [
    "sosialtjenesteloven og forskriften § 3",                          # which regulation is not said
    "forskrift til opplæringslova og privatskolelova § 3",             # the regulation's § 3, not privatskolelova's
    "endringer i prøveforskriften og kommuneloven § 5-1",
    "arbeidsmiljø- og ferieloven § 5",
    "Kommuneloven 1992 § 3",                                           # the current act is of 2018
    "Kommuneloven, reglene i forskriften kapittel 3",
    "kommuneloven kapittel 4.2",
])
def test_a_place_whose_document_is_not_plain_is_unread_and_never_given_to_a_law_nearby(text):
    assert read(text) == ([], [text])


def test_a_year_after_a_shared_name_says_which_law():
    assert read("forvaltningsloven 1967 § 28") == ([("1967-02-10", [{"section": "28"}])], [])


def test_the_pinned_regulations_are_the_pack_the_note_names():
    from importlib import resources
    pinned = json.loads(resources.files("public_services").joinpath("reference/no_current_regulations.json").read_text("utf-8"))
    assert pinned["source"].endswith("/gjeldende-sentrale-forskrifter.tar.bz2") and pinned["licence"] == "NLOD-2.0"
    assert pinned["pack_sha256"].startswith("ae9c377b") and pinned["regulation_count"] == len(pinned["names"]) == 5154
    assert all(title for title, _ in pinned["names"].values())


def test_the_pinned_titles_come_from_the_same_pack_as_the_ids():
    from importlib import resources
    pinned = json.loads(resources.files("public_services").joinpath("reference/no_current_laws.json").read_text("utf-8"))
    assert set(pinned["names"]) == set(pinned["laws"])
    assert pinned["names"]["2008-06-27-71"] == {"title": "Lov om planlegging og byggesaksbehandling (plan- og bygningsloven)",
                                                "short_title": "Plan- og bygningsloven – pbl"}
    assert [lov_id for lov_id, n in pinned["names"].items() if not n["title"]] == []


def test_the_law_with_the_longest_header_is_cited_by_name():
    # Its short title starts 8 300 bytes into the file; the builder read 8 000, and missed its ELI too (issue #322).
    got = resolve_legal_ref("Endringslov til konfliktrådsloven, straffeloven mv kapittel I")
    assert (got["lov_id"], got["form"], got["eli_source"]) == ("2023-12-20-110", "name", "pack")


def test_the_reference_builder_keeps_the_title_and_short_title_from_each_header(tmp_path):
    import importlib.util
    import io
    script = Path(__file__).resolve().parents[1] / "core/connectors/public_services/lab/build_law_reference.py"
    spec = importlib.util.spec_from_file_location("build_law_reference", script)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    head = ('<dd class="dokid">NL/lov/2005-06-17-64</dd><dd class="titleShort">Barnehageloven – bhl</dd>'
            '<dd class="title">Lov om barnehager\n (barnehageloven) &amp; <i>mer</i></dd><dd class="eli">/eli/lov/2005/06/17/64</dd>').encode()
    pack = tmp_path / "pack.tar.bz2"
    with tarfile.open(pack, "w:bz2") as archive:
        member = tarfile.TarInfo("nl/nl-20050617-064.xml")
        member.size = len(head)
        archive.addfile(member, io.BytesIO(head))
    built = builder.build(pack, "2026-12-19T02:31:00Z")
    assert built["laws"] == {"2005-06-17-64": "https://lovdata.no/eli/lov/2005/06/17/64"}
    assert built["names"] == {"2005-06-17-64": {"title": "Lov om barnehager (barnehageloven) & mer", "short_title": "Barnehageloven – bhl"}}


def test_the_law_builder_reads_a_title_far_into_a_long_header(tmp_path):
    import importlib.util
    import io
    script = Path(__file__).resolve().parents[1] / "core/connectors/public_services/lab/build_law_reference.py"
    spec = importlib.util.spec_from_file_location("build_law_reference", script)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    body = ('<header><dd class="dokid">NL/lov/2005-06-17-64</dd><dd class="eli">/eli/lov/2005/06/17/64</dd>' + "<li>LOV-2005-06-17-62</li>" * 1000
            + '<dd class="title">Lov om barnehager</dd></header><dd class="titleShort">not the header</dd>').encode()
    pack = tmp_path / "pack.tar.bz2"
    with tarfile.open(pack, "w:bz2") as archive:
        member = tarfile.TarInfo("nl/nl-20050617-064.xml")
        member.size = len(body)
        archive.addfile(member, io.BytesIO(body))
    assert builder.build(pack, "2026-12-19T02:31:00Z")["names"] == {"2005-06-17-64": {"title": "Lov om barnehager", "short_title": None}}


def test_the_regulation_builder_reads_a_title_far_into_a_long_header(tmp_path):
    import importlib.util
    import io
    script = Path(__file__).resolve().parents[1] / "core/connectors/public_services/lab/build_law_reference.py"
    spec = importlib.util.spec_from_file_location("build_law_reference", script)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    body = ('<header><dd class="dokid">SF/forskrift/2004-06-01-931</dd>' + "<li>§ 1</li>" * 2000
            + '<dd class="title">Forskrift om prøver</dd></header><dd class="titleShort">not the header</dd>').encode()
    pack = tmp_path / "pack.tar.bz2"
    with tarfile.open(pack, "w:bz2") as archive:
        member = tarfile.TarInfo("sf/sf-20040601-0931.xml")
        member.size = len(body)
        archive.addfile(member, io.BytesIO(body))
    record = builder.build_regulations(pack, "2026-12-19T02:31:00Z")
    assert record["names"] == {"2004-06-01-931": ["Forskrift om prøver", None]}
    builder.write_regulations(record, tmp_path / "out.json")
    assert json.loads((tmp_path / "out.json").read_text("utf-8")) == record


def test_a_bokmaal_name_cited_in_nynorsk_resolves_and_one_two_acts_share_resolves_to_neither():
    """Issue #325, point 3, on the pinned list of current laws: "barnehagelova" is barnehageloven, and "forvaltningslova"
    and "barneloven" each fit two acts, so neither is chosen."""
    for ref in ("barnehagelova § 10", "barnehagelovas § 10", "jf. barnehagelova § 10"):
        got = resolve_legal_ref(ref)
        assert (got["status"], got["lov_id"], got["section_number"]) == ("resolved", "2005-06-17-64", "10"), ref
    for ref, both in (("forvaltningslova § 28", ["1967-02-10", "2025-06-20-81"]), ("barneloven § 30", ["1981-04-08-7", "2025-06-20-40"])):
        got = resolve_legal_ref(ref)
        assert (got["status"], got["lov_id"], sorted(got["candidates"])) == ("ambiguous_name", None, both), ref


def test_a_chapter_keeps_its_letter_written_with_a_space_or_after_a_roman_number():
    # Issue #323: "kapittel 5 a" is not chapter 5. Laws write such chapters "Kapittel 5 a." and "Kap. II A.".
    assert resolve_legal_ref("folketrygdloven kapittel 11 a")["places"] == [{"chapter": "11a"}]
    assert resolve_legal_ref("veglova kapittel II A")["places"] == [{"chapter": "IIA"}]
    assert resolve_legal_ref("folketrygdloven kapittel 11 o.l.")["places"] == [{"chapter": "11"}]
