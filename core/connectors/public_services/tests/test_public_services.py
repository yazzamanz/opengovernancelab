"""Offline tests for the public service connector (issue #6).

No network: sources are replaced by fakes that serve small fixtures shaped like
the real answers, including their quirks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from public_services import __main__ as cli  # noqa: E402
from public_services import model as m  # noqa: E402
from public_services import vocab as v  # noqa: E402
from public_services.model import lit, uri  # noqa: E402
from public_services.sources import fdk, ptv  # noqa: E402

RETRIEVED_AT = "2026-12-18T12:00:00Z"
SHA = "a" * 64
ORG = "https://organization-catalogue.fellesdatakatalog.digdir.no/organizations/"
BRREG = "https://data.brreg.no/oppgaveregisteret/api/skjema/103"
ALTINN = "https://platform.altinn.no/resourceRegistry/ssb-vedtak"
RULE = "https://example.org/rule/1"
LAW = "https://example.org/legal/1"


def fdk_rows():
    return [
        (BRREG, v.RDF_TYPE, uri(v.CPSV_PUBLIC_SERVICE)),
        (BRREG, v.DCT_IDENTIFIER, lit("103")),
        (BRREG, v.DCT_TITLE, lit("Konsernmelding", "nb")),
        (BRREG, v.DCT_DESCRIPTION, lit("Holde oversikt over grunndata. ", "nb")),
        (BRREG, v.CV_COMPETENT_AUTHORITY, uri(ORG + "974760673")),
        (BRREG, v.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1970-01-16-1/§")),
        (BRREG, v.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4")),
        (ORG + "974760673", v.RDF_TYPE, uri(v.ROV + "RegisteredOrganization")),
        (ORG + "974760673", v.ROV_LEGAL_NAME, lit("REGISTERENHETEN I BRØNNØYSUND")),
        (ALTINN, v.RDF_TYPE, uri(v.CPSV_PUBLIC_SERVICE)),
        (ALTINN, v.DCT_IDENTIFIER, lit("ssb-vedtak")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev fra SSB", "nb")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev frå SSB", "nn")),
        (ALTINN, v.DCT_TITLE, lit("Read decision letters", "en")),
        (ALTINN, v.DCT_TITLE, lit("Lese vedtaksbrev", "en")),
        (ALTINN, v.DCT_DESCRIPTION, lit('Info om "tvangsmulkt"\nog plikt', "nb")),
        (ALTINN, v.DCT_KEYWORD, lit("statistikk", "nb")),
        (ALTINN, v.CV_COMPETENT_AUTHORITY, uri(ORG + "971526920")),
        (ALTINN, v.CV_CONTACT_POINT, uri(ALTINN + "/contactpoint/0")),
        (ALTINN + "/contactpoint/0", v.RDF_TYPE, uri(v.CV_CONTACT_POINT_CLASS)),
        (ALTINN + "/contactpoint/0", v.CV_EMAIL, lit("post@ssb.no")),
    ]


def build(rows, profile=fdk.PROFILE):
    return m.build_records(rows, profile, RETRIEVED_AT, SHA)


@pytest.fixture
def records():
    return build(fdk_rows())


# ---------------------------------------------------------------- core, Norway


def test_one_record_per_service_with_ids(records):
    services, _ = records
    assert [s["id"] for s in services] == ["service:brreg:103", "service:altinn:ssb-vedtak"]
    assert all(s["uri"] and s["type"] == "public_service" and s["jurisdiction"] == "NO" for s in services)


def test_authority_id_and_name_come_from_the_linked_record(records):
    services, _ = records
    assert services[0]["competent_authority"] == [
        {
            "uri": ORG + "974760673",
            "role": "competent_authority",
            "id": "974760673",
            "id_scheme": "no-orgnr",
            "name": {"und": "REGISTERENHETEN I BRØNNØYSUND"},
        }
    ]


def test_contact_point_details(records):
    services, _ = records
    assert services[1]["contact_points"] == [
        {"uri": ALTINN + "/contactpoint/0", "email": ["post@ssb.no"], "telephone": [], "page": []}
    ]


def test_titles_grouped_by_language_and_conflicts_kept(records):
    altinn = records[0][1]
    assert altinn["title"]["nb"] == "Lese vedtaksbrev fra SSB"
    # Two different English titles in the source: both are kept, none is dropped.
    assert altinn["title_variants"] == {"en": ["Lese vedtaksbrev", "Read decision letters"]}
    assert altinn["title"]["en"] == "Lese vedtaksbrev"


def test_direct_url_legal_links_are_copied_and_flagged(records):
    services, links = records
    assert [s["legal_link_count"] for s in services] == [2, 0]
    assert {link["pattern"] for link in links} == {"direct_url"}
    assert all(link["asserted_by"] == "source" and link["parser"] == "lovdata" for link in links)
    by_target = {link["target_url"]: link["parsed"] for link in links}
    assert by_target["https://lovdata.no/dokument/NL/lov/1970-01-16-1/§"] == {
        "lovdata_doc": "NL/lov/1970-01-16-1",
        "section_raw": None,
        "granularity": "law",
    }
    assert by_target["https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4"]["section_raw"] == "4"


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
    assert chain["rule_uri"] == RULE and chain["legal_resource_uri"] == LAW
    assert chain["target_url"] == "https://lovdata.no/dokument/NL/lov/2019-06-21-32"
    assert chain["legal_resource_title"] == {"nb": "Statistikkloven"}
    assert chain["parsed"]["lovdata_doc"] == "NL/lov/2019-06-21-32"
    empty = next(link for link in mine if link["pattern"] == "rule_without_legal_resource")
    assert empty["target_url"] is None and empty["parsed"] == {}


@pytest.mark.parametrize(
    "url, doc, section, granularity",
    [
        ("https://lovdata.no/dokument/NL/lov/1997-06-13-44/§8-2a", "NL/lov/1997-06-13-44", "8-2a", "section"),
        ("https://lovdata.no/dokument/NL/lov/1997-02-28-19/KAPITTEL_10-1#%C2%A725-1", "NL/lov/1997-02-28-19", "25-1", "section"),
        ("https://lovdata.no/dokument/SF/forskrift/2004-04-01-631", "SF/forskrift/2004-04-01-631", None, "law"),
        ("https://lovdata.no/lov/1970-01-16-1", None, None, "unparsed"),
        ("https://example.org/noe", None, None, "unparsed"),
    ],
)
def test_parse_lovdata_url(url, doc, section, granularity):
    parsed = fdk.parse_lovdata_url(url)
    assert (parsed["lovdata_doc"], parsed["section_raw"], parsed["granularity"]) == (doc, section, granularity)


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
    assert services[0]["other_predicates"] == []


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


def test_every_record_has_provenance(records):
    services, links = records
    for record in services + links:
        prov = record["provenance"]
        assert prov == {
            "source": "fdk",
            "source_url": fdk.ENDPOINT,
            "source_uri": record.get("uri", record.get("service_uri")),
            "retrieved_at": RETRIEVED_AT,
            "query_sha256": SHA,
        }


def test_validate_passes_on_complete_data(records):
    report = m.validate(*records, 2, fdk.PROFILE)
    assert report["ok"] is True
    assert (report["service_count"], report["legal_link_count"]) == (2, 2)
    assert report["distinct_competent_authorities"] == 2
    assert report["services_with_conflicting_text"] == 1
    assert report["legal_links_by_pattern"] == {"direct_url": 2}


def test_validate_fails_on_count_mismatch(records):
    report = m.validate(*records, 3, fdk.PROFILE)
    assert report["ok"] is False and report["count_matches_endpoint"] is False


@pytest.mark.parametrize(
    "predicate, field",
    [(v.DCT_TITLE, "missing_title"), (v.CV_COMPETENT_AUTHORITY, "missing_competent_authority")],
)
def test_validate_fails_when_required_field_is_missing(predicate, field):
    rows = [r for r in fdk_rows() if not (r[0] == BRREG and r[1] == predicate)]
    report = m.validate(*build(rows), 2, fdk.PROFILE)
    assert report["ok"] is False and report[field] == ["service:brreg:103"]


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


def test_ntriples_are_sorted_deduplicated_and_escaped():
    rows = fdk_rows()
    lines = m.to_ntriples(rows + rows[:3]).splitlines()
    assert lines == sorted(lines) and len(lines) == len(rows)
    assert any(line.endswith('"Info om \\"tvangsmulkt\\"\\nog plikt"@nb .') for line in lines)
    assert any("<https://lovdata.no/dokument/NL/lov/1994-06-03-15/%C2%A74> ." in line for line in lines)


def test_ntriples_keep_unusual_line_breaks_on_one_line():
    text = m.to_ntriples([(BRREG, v.DCT_DESCRIPTION, lit("a\u2028b\x0cc\\d"))])
    assert text.splitlines() == [f'<{BRREG}> <{v.DCT_DESCRIPTION}> "a\\u2028b\\u000Cc\\\\d" .']


def test_ntriples_blank_nodes_and_datatypes():
    text = m.to_ntriples([("_:n1", v.DCT_TITLE, lit("5", datatype="http://www.w3.org/2001/XMLSchema#integer")),
                          (BRREG, v.CV_CONTACT_POINT, m.Term("bnode", "n1"))])
    assert '_:bn1 <http://purl.org/dc/terms/title> "5"^^<http://www.w3.org/2001/XMLSchema#integer> .' in text
    assert f"<{BRREG}> <{v.CV_CONTACT_POINT}> _:bn1 ." in text


# -------------------------------------------------------------- FDK over SPARQL


def _binding(term):
    if term.kind == "uri":
        return {"type": "uri", "value": term.value}
    out = {"type": "literal", "value": term.value}
    if term.lang:
        out["xml:lang"] = term.lang
    return out


class FakeSparql:
    """Serves the count query and pages of the triple queries."""

    def __init__(self, rows, count=2):
        self.rows, self.count, self.queries = rows, count, []

    def __call__(self, query):
        self.queries.append(query)
        if "COUNT(DISTINCT ?s)" in query:
            return {"results": {"bindings": [{"n": {"type": "literal", "value": str(self.count)}}]}}
        if "?link" in query or "cpsv:implements" in query:
            rows = [r for r in self.rows if r[0] not in (BRREG, ALTINN)] if "VALUES ?link" in query and "?svc a cpsv:PublicService ; ?link ?s" in query else []
        else:
            rows = [r for r in self.rows if r[0] in (BRREG, ALTINN)]
        limit = int(query.split("LIMIT ")[1].split()[0])
        offset = int(query.split("OFFSET ")[1].split()[0])
        page = rows[offset : offset + limit]
        return {"results": {"bindings": [{"s": {"type": "uri", "value": s}, "p": {"type": "uri", "value": p}, "o": _binding(o)} for s, p, o in page]}}


def test_fdk_fetch_pages_and_merges_all_queries(monkeypatch):
    monkeypatch.setattr(fdk, "PAGE_SIZE", 5)
    fake = FakeSparql(fdk_rows())
    rows = fdk.fetch_rows(fake, page_size=5)
    assert set(rows) == set(fdk_rows())
    assert sum("OFFSET" in q for q in fake.queries) >= 6  # 16 service rows in pages of 5, plus the other queries


def test_fdk_run_writes_files_and_is_deterministic(tmp_path):
    a = cli.run_fdk(tmp_path / "a", RETRIEVED_AT, FakeSparql(fdk_rows()))
    cli.run_fdk(tmp_path / "b", RETRIEVED_AT, FakeSparql(list(reversed(fdk_rows()))))
    assert a["ok"] is True and a["service_count"] == 2 and a["triple_count"] == len(fdk_rows())
    for name in ("fdk_services.jsonl", "fdk_legal_links.jsonl", "fdk_services.ttl", "fdk_services.manifest.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name


def test_fdk_run_fails_when_endpoint_count_differs(tmp_path):
    assert cli.run_fdk(tmp_path, RETRIEVED_AT, FakeSparql(fdk_rows(), count=5))["ok"] is False


# ------------------------------------------------------------- Finland (mapped)

PTV_ID = "c4b4694d-c758-4a84-9088-a5bfe9bac2e1"
PTV_ORG = "97b5355c-1d74-407b-9508-452b376be153"


def ptv_service():
    return {
        "id": PTV_ID,
        "generalDescriptionId": "e4315af5-abcb-45a0-ab00-688e7ecd5313",
        "areaType": "LimitedType",
        "serviceNames": [
            {"language": "fi", "value": "Varhaiskasvatus", "type": "Name"},
            {"language": "fi", "value": "Päivähoito", "type": "AlternativeName"},
        ],
        "serviceDescriptions": [
            {"language": "fi", "value": "Lyhyt", "type": "Summary"},
            {"language": "fi", "value": "Pitkä kuvaus", "type": "Description"},
        ],
        "keywords": [{"value": "päivähoito", "language": "fi"}],
        "organizations": [
            {"organization": {"id": PTV_ORG, "name": "Pyhtään kunta"}, "roleType": "Responsible"},
            {"organization": {"id": "00000000-0000-0000-0000-000000000000", "name": "Tuottaja"}, "roleType": "Producer"},
            {"organization": None, "roleType": "Responsible"},
        ],
        "targetGroups": [{"name": [{"value": "Children and families", "language": "en"}], "uri": "http://old/kr", "newUri": "http://uri.suomi.fi/codelist/ptv/ptvkohderyhmat/code/KR1.2"}],
        "lifeEvents": [{"name": [{"value": "Having a child", "language": "en"}], "uri": "http://urn.fi/URN:NBN:fi:au:ptvl:v3001", "newUri": None}],
        "serviceClasses": [{"name": [{"value": "Early childhood education", "language": "en"}], "newUri": "http://uri.suomi.fi/codelist/ptv/ptvserclass2/code/P3.4"}],
        "ontologyTerms": [{"name": [{"value": "daghem", "language": "sv"}], "uri": "http://www.yso.fi/onto/koko/p69458"}],
        "areas": [{"type": "Municipality", "municipalities": [{"code": "624", "name": [{"value": "Pyhtää", "language": "fi"}]}]}],
        "legislation": [{"names": [{"value": "Varhaiskasvatuslaki", "language": "fi"}], "webPages": [{"url": "https://www.finlex.fi/fi/laki/ajantasa/2018/20180540", "language": "fi"}]}],
    }


def test_ptv_service_maps_to_the_same_record_shape():
    services, links = build(ptv.rows_for([ptv_service()]), ptv.PROFILE)
    (s,) = services
    assert s["id"] == f"service:ptv:{PTV_ID}" and s["jurisdiction"] == "FI"
    assert s["title"] == {"fi": "Varhaiskasvatus"} and s["description"] == {"fi": "Pitkä kuvaus"}
    assert s["keywords"] == [{"lang": "fi", "value": "päivähoito"}]
    assert [(a["id"], a["id_scheme"], a["name"]) for a in s["competent_authority"]] == [
        (PTV_ORG, "fi-ptv-organization", {"und": "Pyhtään kunta"})
    ]
    assert s["audiences"] == [{"uri": "http://uri.suomi.fi/codelist/ptv/ptvkohderyhmat/code/KR1.2", "label": {"en": "Children and families"}}]
    assert s["events"] == [{"uri": "http://urn.fi/URN:NBN:fi:au:ptvl:v3001", "kind": "life_event", "label": {"en": "Having a child"}}]
    rows = ptv.to_rows(ptv_service())
    assert ("http://urn.fi/URN:NBN:fi:au:ptvl:v3001", v.RDF_TYPE, uri(v.CV_EVENT)) in rows
    assert s["thematic_areas"][0]["label"] == {"en": "Early childhood education"}
    assert s["classifications"][0]["uri"] == "http://www.yso.fi/onto/koko/p69458"
    assert s["spatial"] == [{"uri": "urn:ogl:fi:municipality:624", "label": {"fi": "Pyhtää"}}]
    assert s["other_predicates"] == [ptv.DCT_IS_VERSION_OF]
    (link,) = links
    assert link["pattern"] == "legal_resource" and link["legal_resource_title"] == {"fi": "Varhaiskasvatuslaki"}
    assert link["target_url"] == "https://www.finlex.fi/fi/laki/ajantasa/2018/20180540"
    assert m.validate(services, links, 1, ptv.PROFILE)["ok"] is True


def test_ptv_nationwide_service_and_summary_fallback():
    service = ptv_service() | {"areaType": "Nationwide", "areas": []}
    service["serviceDescriptions"] = [{"language": "fi", "value": "Lyhyt", "type": "Summary"}]
    (s,), _ = build(ptv.rows_for([service]), ptv.PROFILE)
    assert s["spatial"] == [{"uri": ptv.COUNTRY_FI, "label": {}}]
    assert (ptv.COUNTRY_FI, v.RDF_TYPE, uri(v.DCT_LOCATION)) in ptv.to_rows(service)
    assert s["description"] == {"fi": "Lyhyt"}


def test_ptv_run_reads_ids_in_batches(tmp_path):
    ids = [f"{i:08d}-0000-0000-0000-000000000000" for i in range(250)]
    calls = []

    def fetch(url):
        calls.append(url)
        if "/Service?page=" in url:
            page = int(url.rsplit("=", 1)[1])
            return {"pageCount": 3, "itemList": [{"id": i} for i in ids[(page - 1) * 100 : page * 100]]}
        return [ptv_service() | {"id": i} for i in url.split("guids=")[1].split(",")]

    report = cli.run_ptv(tmp_path, None, RETRIEVED_AT, fetch)
    assert report["ok"] is True and report["service_count"] == 250
    assert sum("/Service/list" in c for c in calls) == 3
    limited = cli.run_ptv(tmp_path / "limited", 120, RETRIEVED_AT, fetch)
    assert limited["service_count"] == 120


def test_ptv_ids_listed_but_not_served_are_explained_not_dropped(tmp_path):
    import urllib.error

    ids = [f"{i:08d}-0000-0000-0000-000000000000" for i in range(205)]
    gone = {ids[3], ids[150]} | set(ids[200:])  # the last batch holds only IDs that are gone
    late = ids[7]  # missing from its batch, but served when asked for alone

    def not_found(url):
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)

    def fetch(url):
        if "/Service?page=" in url:
            return {"pageCount": 1, "itemList": [{"id": i} for i in ids]}
        if "guids=" in url:
            wanted = [i for i in url.split("guids=")[1].split(",") if i not in gone and i != late]
            return [ptv_service() | {"id": i} for i in wanted] if wanted else not_found(url)
        single = url.rsplit("/", 1)[1]
        return not_found(url) if single in gone else ptv_service() | {"id": single}

    report = cli.run_ptv(tmp_path, None, RETRIEVED_AT, fetch)
    assert report["ok"] is True
    assert report["listed_ids"] == 205 and report["service_count"] == 198
    assert sorted(report["listed_but_not_served"]) == sorted(gone)


def test_ptv_other_http_errors_are_not_swallowed(tmp_path):
    import urllib.error

    def fetch(url):
        if "/Service?page=" in url:
            return {"pageCount": 1, "itemList": [{"id": PTV_ID}]}
        raise urllib.error.HTTPError(url, 500, "Server Error", None, None)

    with pytest.raises(urllib.error.HTTPError):
        cli.run_ptv(tmp_path, None, RETRIEVED_AT, fetch)


# ------------------------------------------------------------- file source

TURTLE = """
@prefix cpsv: <http://purl.org/vocab/cpsv#> . @prefix dct: <http://purl.org/dc/terms/> .
@prefix cv: <http://data.europa.eu/m8g/> .
<https://example.org/s/1> a cpsv:PublicService ; dct:identifier "s1" ; dct:title "Bygglov"@sv ;
  cv:hasCompetentAuthority <https://example.org/org/1> ; cv:contactPoint [ a cv:ContactPoint ; cv:email "a@b.se" ] .
"""


def test_any_cpsv_ap_file_goes_through_the_same_core(tmp_path):
    pytest.importorskip("rdflib")
    path = tmp_path / "se.ttl"
    path.write_text(TURTLE, encoding="utf-8")
    report = cli.run_rdf(path, "demo", "SE", tmp_path / "out", RETRIEVED_AT)
    assert report["ok"] is True and report["service_count"] == 1 and report["jurisdiction"] == "SE"
    record = json.loads((tmp_path / "out" / "demo_services.jsonl").read_text())
    assert record["id"] == "service:demo:s1" and record["title"] == {"sv": "Bygglov"}
    assert record["contact_points"][0]["email"] == ["a@b.se"]


# ------------------------------------------------------- committed snapshot

COMMITTED = Path(__file__).resolve().parents[4] / "data" / "derived" / "services"


@pytest.mark.skipif(not (COMMITTED / "fdk_services.jsonl").exists(), reason="no committed snapshot")
def test_committed_snapshot_is_consistent():
    """The snapshot in the repository must agree with its own manifest."""
    manifest = json.loads((COMMITTED / "fdk_services.manifest.json").read_text())
    services = [json.loads(line) for line in (COMMITTED / "fdk_services.jsonl").read_text().splitlines()]
    links = [json.loads(line) for line in (COMMITTED / "fdk_legal_links.jsonl").read_text().splitlines()]
    assert manifest["ok"] is True
    assert len(services) == manifest["service_count"] == manifest["endpoint_count"]
    assert len(links) == manifest["legal_link_count"]
    report = m.validate(services, links, manifest["endpoint_count"], fdk.PROFILE)
    assert report["ok"] is True
    for key in ("services_with_legal_links", "distinct_competent_authorities", "services_with_conflicting_text"):
        assert report[key] == manifest[key], key
    ttl_lines = (COMMITTED / "fdk_services.ttl").read_text().splitlines()
    assert len(ttl_lines) == manifest["triple_count"] and ttl_lines == sorted(ttl_lines)
