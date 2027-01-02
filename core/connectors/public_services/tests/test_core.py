"""Core: rows in, records, checks and files out."""

from __future__ import annotations

import hashlib
import json

import pytest

from conftest import ALTINN, BRREG, ORG, RETRIEVED_AT, SHA, fdk_rows
from public_services import model as m
from public_services import vocab as v
from public_services.model import lit, uri
from public_services.sources import fdk

RULE = "https://example.org/rule/1"
LAW = "https://example.org/legal/1"


def build(rows, profile=fdk.PROFILE):
    return m.build_records(rows, profile, RETRIEVED_AT, SHA)


@pytest.fixture
def records():
    return build(fdk_rows())


def test_one_record_per_service_with_ids(records):
    services, _ = records
    assert [s["id"] for s in services] == ["service:brreg:103", "service:altinn:ssb-vedtak"]
    assert all(s["uri"] and s["type"] == "public_service" and s["jurisdiction"] == "NO" for s in services)


def test_authority_id_and_name_come_from_the_linked_record(records):
    assert records[0][0]["competent_authority"] == [
        {
            "uri": ORG + "974760673",
            "role": "competent_authority",
            "id": "974760673",
            "id_scheme": "no-orgnr",
            "name": {"und": "REGISTERENHETEN I BRØNNØYSUND"},
            "organisation_form": None,
        }
    ]


# As Felles datakatalog states it for Brønnøy kommune, read on 22 December 2026.
ORG_TYPE = "https://raw.githubusercontent.com/Informasjonsforvaltning/organization-catalog/main/src/main/resources/ontology/org-type.ttl#"


@pytest.mark.parametrize(("stated", "form"), [(["KOMM"], "KOMM"), (["KOMM", "ORGL"], None), ([], None)])
def test_the_organisation_form_is_the_one_the_source_states_and_never_chosen(stated, form):
    """Issue #191: a kommune is told by the catalogue's own statement, not by the body's name."""
    rows = fdk_rows() + [(ORG + "974760673", v.ROV_ORG_TYPE, uri(ORG_TYPE + code)) for code in stated]
    assert build(rows)[0][0]["competent_authority"][0]["organisation_form"] == form


def test_contact_point_details(records):
    assert records[0][1]["contact_points"] == [
        {"uri": ALTINN + "/contactpoint/0", "email": ["post@ssb.no"], "telephone": [], "page": []}
    ]


def test_titles_grouped_by_language_and_conflicts_kept(records):
    altinn = records[0][1]
    assert altinn["title"]["nb"] == "Lese vedtaksbrev fra SSB"
    # Two different English titles in the source: both are kept, none is dropped.
    assert altinn["title_variants"] == {"en": ["Lese vedtaksbrev", "Read decision letters"]}
    assert altinn["title"]["en"] == "Lese vedtaksbrev"


# ------------------------------------------------------------------ legal links


def test_direct_url_links_keep_the_source_predicate_and_are_flagged(records):
    services, links = records
    assert [s["legal_link_count"] for s in services] == [2, 0]
    assert {link["pattern"] for link in links} == {"direct_url"}
    assert all(link["predicate"] == v.CPSV_FOLLOWS for link in links)
    assert all(link["asserted_by"] == "source" and link["parser"] == "lovdata" for link in links)


def test_link_to_law_in_force_gets_lovdatas_own_eli(records):
    link = next(x for x in records[1] if "1997-06-13-44" in x["target_url"])
    assert link["target_eli"] == "https://lovdata.no/eli/lov/1997/06/13/44"
    assert link["target_in_current_law"] is True
    assert link["parsed"] == {
        "lovdata_doc": "NL/lov/1997-06-13-44",
        "lov_id": "1997-06-13-44",
        "section_raw": "8-2a",
        "granularity": "section",
        "in_current_laws": True,
        "target_eli": "https://lovdata.no/eli/lov/1997/06/13/44",
        "law_graph_id": "law:1997-06-13-44",
    }


def test_link_to_law_not_in_force_is_flagged_and_gets_no_invented_eli(records):
    link = next(x for x in records[1] if "1970-01-16-1" in x["target_url"])
    assert link["target_in_current_law"] is False
    assert link["target_eli"] is None  # unknown stays unknown
    assert link["parsed"]["granularity"] == "law" and link["parsed"]["section_raw"] is None
    report = m.validate(*records, 2, fdk.PROFILE)
    assert report["legal_links_target_not_in_current_law"] == 1 and report["legal_links_with_eli"] == 1


def test_link_id_is_a_hash_of_service_and_target_not_a_position(records):
    _, links = records
    by_target = {link["target_url"]: link["id"] for link in links}
    # Adding a link that sorts first must not change the ids of the others.
    more = fdk_rows() + [(BRREG, v.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1900-01-01-1"))]
    _, links2 = build(more)
    for link in links2:
        if link["target_url"] in by_target:
            assert link["id"] == by_target[link["target_url"]]
    assert len({link["id"] for link in links2}) == 3
    assert links[0]["id"] == m.legal_link_id("service:brreg:103", "direct_url", None, None, links[0]["target_url"])
    assert links[0]["id"].startswith("link:") and len(links[0]["id"]) == 25


def test_rule_chain_and_legal_resource_patterns():
    rows = fdk_rows() + [
        (ALTINN, v.CPSV_FOLLOWS, uri(RULE)),
        (RULE, v.RDF_TYPE, uri(v.CPSV_RULE)),
        (RULE, v.CPSV_IMPLEMENTS, uri(LAW)),
        (LAW, v.RDF_TYPE, uri(v.ELI_LEGAL_RESOURCE)),
        (LAW, v.DCT_TITLE, lit("Statistikkloven", "nb")),
        (LAW, v.RDFS_SEE_ALSO, uri("https://lovdata.no/dokument/NL/lov/2019-06-21-32")),
        (ALTINN, v.CV_HAS_LEGAL_RESOURCE, uri(LAW)),
        (ALTINN, v.CPSV_FOLLOWS, uri("https://example.org/rule/empty")),
        ("https://example.org/rule/empty", v.RDF_TYPE, uri(v.CPSV_RULE)),
    ]
    _, links = build(rows)
    mine = [link for link in links if link["service_id"] == "service:altinn:ssb-vedtak"]
    assert sorted(link["pattern"] for link in mine) == ["legal_resource", "rule_chain", "rule_without_legal_resource"]
    chain = next(link for link in mine if link["pattern"] == "rule_chain")
    assert chain["predicate"] == v.CPSV_FOLLOWS
    assert chain["rule_uri"] == RULE and chain["legal_resource_uri"] == LAW
    assert chain["target_url"] == "https://lovdata.no/dokument/NL/lov/2019-06-21-32"
    assert chain["legal_resource_title"] == {"nb": "Statistikkloven"}
    assert chain["target_eli"] == "https://lovdata.no/eli/lov/2019/06/21/32"
    direct = next(link for link in mine if link["pattern"] == "legal_resource")
    assert direct["predicate"] == v.CV_HAS_LEGAL_RESOURCE and direct["id"] != chain["id"]
    empty = next(link for link in mine if link["pattern"] == "rule_without_legal_resource")
    assert empty["target_url"] is None and empty["parsed"] == {} and empty["target_eli"] is None


@pytest.mark.parametrize(
    "url, doc, section, granularity, in_force, eli",
    [
        ("https://lovdata.no/dokument/NL/lov/1997-06-13-44/§8-2a", "NL/lov/1997-06-13-44", "8-2a", "section", True, "https://lovdata.no/eli/lov/1997/06/13/44"),
        ("https://lovdata.no/dokument/NL/lov/1997-02-28-19/KAPITTEL_10-1#%C2%A725-1", "NL/lov/1997-02-28-19", "25-1", "section", True, "https://lovdata.no/eli/lov/1997/02/28/19"),
        # Lovdata's ELI for this law has a zero-padded number; computing it from the id would be wrong.
        ("https://lovdata.no/lov/1884-06-14-3", "NL/lov/1884-06-14-3", None, "law", True, "https://lovdata.no/eli/lov/1884/06/14/03"),
        ("https://lovdata.no/eli/lov/1884/06/14/03", "NL/lov/1884-06-14-3", None, "law", True, "https://lovdata.no/eli/lov/1884/06/14/03"),
        ("https://lovdata.no/eli/lov/1884/06/14/3", "NL/lov/1884-06-14-3", None, "law", True, "https://lovdata.no/eli/lov/1884/06/14/03"),
        ("https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4", "NL/lov/1994-06-03-15", "4", "section", False, None),
        ("https://lovdata.no/dokument/SF/forskrift/2004-04-01-631", "SF/forskrift/2004-04-01-631", None, "regulation", None, None),
        ("https://example.org/noe", None, None, "unparsed", None, None),
    ],
)
def test_parse_lovdata_url(url, doc, section, granularity, in_force, eli):
    parsed = fdk.parse_lovdata_url(url)
    assert (parsed["lovdata_doc"], parsed["section_raw"], parsed["granularity"]) == (doc, section, granularity)
    assert (parsed["in_current_laws"], parsed["target_eli"]) == (in_force, eli)


def test_the_laws_of_a_pack_go_before_the_list_in_the_repository():
    """Issue #1589: petroleumsskatteloven was in the list of December 2026 and was repealed on 1 January 2027."""
    url = "https://lovdata.no/dokument/NL/lov/2011-06-24-30"
    assert fdk.parse_lovdata_url(url)["in_current_laws"] is True and fdk.parse_lovdata_url(url, {})["in_current_laws"] is False
    newer = fdk.parse_lovdata_url("https://lovdata.no/dokument/NL/lov/2027-01-05-1", {"2027-01-05-1": "https://lovdata.no/eli/lov/2027/01/05/1"})
    assert (newer["in_current_laws"], newer["target_eli"]) == (True, "https://lovdata.no/eli/lov/2027/01/05/1")
    assert fdk.parse_lovdata_url("https://lovdata.no/dokument/NL/lov/1975-06-13-35")["in_current_laws"] is False


def test_law_reference_is_the_pinned_lovdata_pack():
    ref = fdk.current_laws()
    assert ref["pack_sha256"] == "58e72b06fd7fe7870eab3056c6cc132131d4683363346a3724b3316c2f7aaa75"
    assert ref["law_count"] == len(ref["laws"]) == 738
    assert all(e is None or e.startswith("https://lovdata.no/eli/lov/") for e in ref["laws"].values())


# ------------------------------------------------------------- events, owners


def test_events_are_found_from_either_side():
    event_a, event_b = "https://example.org/event/a", "https://example.org/event/b"
    rows = fdk_rows() + [
        (BRREG, v.CV_IS_GROUPED_BY, uri(event_a)),
        (event_a, v.RDF_TYPE, uri(v.CV_BUSINESS_EVENT)),
        (event_a, v.DCT_TITLE, lit("Starte bedrift", "nb")),
        (event_b, v.RDF_TYPE, uri(v.CV_LIFE_EVENT)),
        (event_b, v.CPSVNO_MAY_TRIGGER_NEED_FOR, uri(BRREG)),
        ("https://example.org/not-an-event", v.CV_RELATED_SERVICE, uri(BRREG)),
    ]
    services, _ = build(rows)
    assert services[0]["events"] == [
        {"uri": event_a, "kind": "business_event", "label": {"nb": "Starte bedrift"}},
        {"uri": event_b, "kind": "life_event", "label": {}},
    ]


def test_owner_is_used_for_services_that_are_not_public_services():
    svc = "https://example.org/svc/1"
    rows = [
        (svc, v.RDF_TYPE, uri(v.CPSVNO_SERVICE)),
        (svc, v.DCT_TITLE, lit("Tjeneste", "nb")),
        (svc, v.CV_OWNED_BY, uri("https://example.org/org/9")),
    ]
    profile = m.SourceProfile("demo", "NO", "file", service_types=(v.CPSV_PUBLIC_SERVICE, v.CPSVNO_SERVICE))
    services, links = build(rows, profile)
    assert services[0]["id"] == "service:demo:1"
    assert services[0]["competent_authority"][0]["role"] == "owner"
    assert m.validate(services, links, 1, profile)["ok"] is True


# ------------------------------------------------------- provenance, licence


def test_every_record_has_provenance_with_licence_and_attribution(records):
    services, links = records
    for record in services + links:
        assert record["provenance"] == {
            "source": "fdk",
            "source_url": fdk.ENDPOINT,
            "source_page": fdk.SOURCE_PAGE,
            "source_uri": record.get("uri", record.get("service_uri")),
            "retrieved_at": RETRIEVED_AT,
            "query_sha256": SHA,
            "licence": "CC0-1.0",
            "licence_verified": False,
            "attribution": "Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)",
        }


@pytest.mark.parametrize("field", ["source", "source_url", "source_uri", "retrieved_at", "query_sha256"])
def test_validate_fails_when_a_provenance_field_is_missing(records, field):
    services, links = records
    del services[1]["provenance"][field]
    report = m.validate(services, links, 2, fdk.PROFILE)
    assert report["ok"] is False and "every_record_has_provenance" in report["failures"]
    assert "service:altinn:ssb-vedtak" in report["missing_provenance"]


def test_validate_fails_when_provenance_is_missing_altogether(records):
    services, links = records
    services[0]["provenance"] = None
    links[0].pop("provenance")
    report = m.validate(services, links, 2, fdk.PROFILE)
    assert report["ok"] is False and len(report["missing_provenance"]) == 2


# ---------------------------------------------------------------- hard checks


def test_validate_passes_on_complete_data(records):
    report = m.validate(*records, 2, fdk.PROFILE)
    assert report["ok"] is True and report["failures"] == []
    assert (report["service_count"], report["legal_link_count"]) == (2, 2)
    assert report["distinct_competent_authorities"] == 2
    assert report["services_with_conflicting_text"] == 1
    assert report["legal_links_by_pattern"] == {"direct_url": 2}


def test_validate_fails_on_count_mismatch(records):
    report = m.validate(*records, 3, fdk.PROFILE)
    assert report["ok"] is False and report["failures"] == ["count_matches_source"]


@pytest.mark.parametrize(
    "predicate, field, failure",
    [
        (v.DCT_TITLE, "missing_title", "every_service_has_title"),
        (v.CV_COMPETENT_AUTHORITY, "missing_competent_authority", "every_service_has_authority"),
    ],
)
def test_validate_fails_when_required_field_is_missing(predicate, field, failure):
    rows = [r for r in fdk_rows() if not (r[0] == BRREG and r[1] == predicate)]
    report = m.validate(*build(rows), 2, fdk.PROFILE)
    assert report["ok"] is False and report[field] == ["service:brreg:103"] and report["failures"] == [failure]


def test_validate_fails_on_authority_without_id_when_profile_requires_it():
    rows = fdk_rows() + [(BRREG, v.CV_COMPETENT_AUTHORITY, uri("https://example.org/org/x"))]
    report = m.validate(*build(rows), 2, fdk.PROFILE)
    assert report["ok"] is False and report["missing_authority_id"] == ["service:brreg:103"]


def test_validate_fails_on_duplicate_ids():
    twin = "https://platform.altinn.no/other/ssb-vedtak"
    rows = fdk_rows() + [(twin, p, o) for s, p, o in fdk_rows() if s == ALTINN]
    report = m.validate(*build(rows), 3, fdk.PROFILE)
    assert report["ok"] is False and report["duplicate_ids"] == ["service:altinn:ssb-vedtak"]


def test_unmodelled_predicates_are_reported_not_dropped_silently():
    rows = fdk_rows() + [(BRREG, "http://www.w3.org/ns/adms#status", uri("https://example.org/status"))]
    services, links = build(rows)
    assert services[0]["other_predicates"] == ["http://www.w3.org/ns/adms#status"]
    assert m.validate(services, links, 2, fdk.PROFILE)["unmodelled_predicates"] == ["http://www.w3.org/ns/adms#status"]


# -------------------------------------------------------------------- writing


def test_ntriples_are_sorted_deduplicated_and_escaped():
    rows = fdk_rows()
    lines = m.to_ntriples(rows + rows[:3]).splitlines()
    assert lines == sorted(lines) and len(lines) == len(rows)
    assert any(line.endswith('"Info om \\"tvangsmulkt\\"\\nog plikt"@nb .') for line in lines)
    assert any("<https://lovdata.no/dokument/NL/lov/1997-06-13-44/%C2%A78-2a> ." in line for line in lines)


def test_ntriples_keep_unusual_line_breaks_on_one_line():
    text = m.to_ntriples([(BRREG, v.DCT_DESCRIPTION, lit("a\u2028b\x0cc\\d"))])
    assert text.splitlines() == [f'<{BRREG}> <{v.DCT_DESCRIPTION}> "a\\u2028b\\u000Cc\\\\d" .']


def test_blank_node_labels_that_differ_only_in_punctuation_stay_distinct():
    rows = [
        ("_:b_1", v.DCT_TITLE, lit("one")),
        ("_:b-1", v.DCT_TITLE, lit("two")),
        (BRREG, v.CV_CONTACT_POINT, m.Term("bnode", "b_1")),
        (BRREG, v.CV_CONTACT_POINT, m.Term("bnode", "_:b-1")),
    ]
    lines = m.to_ntriples(rows).splitlines()
    subjects = {line.split(" ")[0] for line in lines if line.startswith("_:")}
    objects = {line.split(" ")[2] for line in lines if line.startswith("<")}
    assert len(subjects) == 2 and subjects == objects  # two nodes, and links still point at them
    label = "_:b" + hashlib.sha256(b"b_1").hexdigest()[:16]
    assert f'{label} <{v.DCT_TITLE}> "one" .' in lines


def test_ntriples_datatypes():
    text = m.to_ntriples([(BRREG, v.DCT_TITLE, lit("5", datatype="http://www.w3.org/2001/XMLSchema#integer"))])
    assert text == f'<{BRREG}> <{v.DCT_TITLE}> "5"^^<http://www.w3.org/2001/XMLSchema#integer> .\n'


def test_run_writes_files_and_a_manifest_with_checksums_and_licence(tmp_path):
    report = m.run(fdk_rows(), fdk.PROFILE, tmp_path, "fdk", RETRIEVED_AT, SHA, expected_count=2)
    manifest = json.loads((tmp_path / "fdk_services.manifest.json").read_text())
    assert manifest == report and manifest["ok"] is True
    assert set(manifest["outputs"]) == {"fdk_services.jsonl", "fdk_legal_links.jsonl", "fdk_services.ttl"}
    for name, info in manifest["outputs"].items():
        data = (tmp_path / name).read_bytes()
        assert info == {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    assert manifest["licence"] == {
        "claimed": "CC0-1.0",
        "verified": False,
        "evidence": (
            "https://data.norge.no/nb/datasets/1c1bea60-90de-3f52-9b2f-0329386a1013 "
            "(Tjenestebeskrivelser på data.norge.no; Lisens: Creative Commons CC0 1.0 Universal; "
            "dct:license http://publications.europa.eu/resource/authority/licence/CC0). "
            "Parent dataset Felles datakatalog "
            "https://data.norge.no/nb/datasets/134eae07-31bb-3449-8c58-55c8829bd787 "
            "says Lisens: Ikke oppgitt. "
            "written confirmation requested from Digdir / DVV"
        ),
        "attribution": "Digitaliseringsdirektoratet, Felles datakatalog (data.norge.no)",
    }
    assert "1c1bea60-90de-3f52-9b2f-0329386a1013" in manifest["licence"]["evidence"]
    assert manifest["licence"]["evidence"].endswith("written confirmation requested from Digdir / DVV")


def test_run_is_deterministic_whatever_the_row_order(tmp_path):
    m.run(fdk_rows(), fdk.PROFILE, tmp_path / "a", "fdk", RETRIEVED_AT, SHA)
    m.run(list(reversed(fdk_rows())), fdk.PROFILE, tmp_path / "b", "fdk", RETRIEVED_AT, SHA)
    for path in (tmp_path / "a").iterdir():
        assert path.read_bytes() == (tmp_path / "b" / path.name).read_bytes(), path.name


def test_run_refuses_more_triples_than_the_limit_and_writes_nothing(tmp_path):
    with pytest.raises(m.TooManyTriples, match="exceed the limit of 5"):
        m.run(fdk_rows(), fdk.PROFILE, tmp_path / "out", "fdk", RETRIEVED_AT, SHA, max_triples=5)
    assert not (tmp_path / "out").exists()


def test_extra_failures_from_a_source_make_the_run_fail(tmp_path):
    report = m.run(fdk_rows(), fdk.PROFILE, tmp_path, "fdk", RETRIEVED_AT, SHA, extra_failures=["source_stable_during_fetch"])
    assert report["ok"] is False and report["failures"] == ["source_stable_during_fetch"]
