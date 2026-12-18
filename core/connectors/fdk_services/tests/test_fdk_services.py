"""Offline tests for the FDK public service connector (issue #6).

No network: the SPARQL endpoint is replaced by a fake that serves a small
fixture shaped like the real endpoint's answers (including its quirks).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fdk_services import connector as c  # noqa: E402

RETRIEVED_AT = "2026-12-18T12:00:00Z"
ORG = "https://organization-catalogue.fellesdatakatalog.digdir.no/organizations/"
BRREG = "https://data.brreg.no/oppgaveregisteret/api/skjema/103"
ALTINN = "https://platform.altinn.no/resourceRegistry/ssb-vedtak"


def uri(value):
    return {"type": "uri", "value": value}


def lit(value, lang=None):
    term = {"type": "literal", "value": value}
    if lang:
        term["xml:lang"] = lang
    return term


def row(s, p, o):
    return {"s": uri(s), "p": uri(p), "o": o}


def fixture_rows():
    return [
        row(BRREG, c.RDF_TYPE, uri(c.CPSV_PUBLIC_SERVICE)),
        row(BRREG, c.DCT_IDENTIFIER, lit("103")),
        row(BRREG, c.DCT_TITLE, lit("Konsernmelding", "nb")),
        row(BRREG, c.DCT_DESCRIPTION, lit("Holde oversikt over grunndata. ", "nb")),
        row(BRREG, c.CV_COMPETENT_AUTHORITY, uri(ORG + "974760673")),
        row(BRREG, c.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1970-01-16-1/§")),
        row(BRREG, c.CPSV_FOLLOWS, uri("https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4")),
        row(ALTINN, c.RDF_TYPE, uri(c.CPSV_PUBLIC_SERVICE)),
        row(ALTINN, c.DCT_IDENTIFIER, lit("ssb-vedtak")),
        row(ALTINN, c.DCT_TITLE, lit("Lese vedtaksbrev fra SSB", "nb")),
        row(ALTINN, c.DCT_TITLE, lit("Lese vedtaksbrev frå SSB", "nn")),
        row(ALTINN, c.DCT_TITLE, lit("Read decision letters", "en")),
        row(ALTINN, c.DCT_TITLE, lit("Lese vedtaksbrev", "en")),
        row(ALTINN, c.DCT_DESCRIPTION, lit('Info om "tvangsmulkt"\nog plikt', "nb")),
        row(ALTINN, c.DCT_KEYWORD, lit("statistikk", "nb")),
        row(ALTINN, c.CV_COMPETENT_AUTHORITY, uri(ORG + "971526920")),
        row(ALTINN, c.CV_CONTACT_POINT, uri(ALTINN + "/contactpoint/0")),
    ]


class FakeEndpoint:
    """Serves the count query and pages of the triples query."""

    def __init__(self, rows, count=None):
        self.rows = rows
        self.count = count if count is not None else len({r["s"]["value"] for r in rows})
        self.queries = []

    def __call__(self, query):
        self.queries.append(query)
        if "COUNT(DISTINCT ?s)" in query:
            return {"results": {"bindings": [{"n": {"type": "literal", "value": str(self.count)}}]}}
        limit = int(query.split("LIMIT ")[1].split()[0])
        offset = int(query.split("OFFSET ")[1].split()[0])
        return {"results": {"bindings": self.rows[offset : offset + limit]}}


@pytest.fixture
def records():
    return c.build_records(fixture_rows(), RETRIEVED_AT)


def test_one_record_per_service_with_ids(records):
    services, _ = records
    assert [s["id"] for s in services] == ["service:brreg:103", "service:altinn:ssb-vedtak"]
    assert all(s["uri"] and s["type"] == "public_service" for s in services)


def test_competent_authority_orgnr(records):
    services, _ = records
    assert services[0]["competent_authority"] == [{"uri": ORG + "974760673", "orgnr": "974760673"}]
    assert c.orgnr_from_authority("https://example.org/organizations/12345") is None


def test_titles_grouped_by_language_and_conflicts_kept(records):
    services, _ = records
    altinn = services[1]
    assert altinn["title"]["nb"] == "Lese vedtaksbrev fra SSB"
    assert altinn["title"]["nn"] == "Lese vedtaksbrev frå SSB"
    # Two different English titles in the source: both are kept, none is dropped.
    assert altinn["title_variants"] == {"en": ["Lese vedtaksbrev", "Read decision letters"]}
    assert altinn["title"]["en"] == "Lese vedtaksbrev"
    assert services[0]["title_variants"] == {}


def test_legal_links_copied_from_source_only(records):
    services, links = records
    assert [s["legal_link_count"] for s in services] == [2, 0]
    assert len(links) == 2
    assert all(link["asserted_by"] == "source" and link["service_id"] == "service:brreg:103" for link in links)
    by_target = {link["target_url"]: link for link in links}
    bare = by_target["https://lovdata.no/dokument/NL/lov/1970-01-16-1/§"]
    assert (bare["lovdata_doc"], bare["section_raw"], bare["granularity"]) == ("NL/lov/1970-01-16-1", None, "law")
    sect = by_target["https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4"]
    assert (sect["lovdata_doc"], sect["section_raw"], sect["granularity"]) == ("NL/lov/1994-06-03-15", "4", "section")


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
    parsed = c.parse_lovdata_url(url)
    assert (parsed["lovdata_doc"], parsed["section_raw"], parsed["granularity"]) == (doc, section, granularity)


def test_every_record_has_provenance(records):
    services, links = records
    for record in services + links:
        prov = record["provenance"]
        assert prov["source"] == "fdk"
        assert prov["source_url"] == c.ENDPOINT
        assert prov["retrieved_at"] == RETRIEVED_AT
        assert prov["source_uri"] == record.get("uri", record.get("service_uri"))
        assert len(prov["query_sha256"]) == 64


def test_validate_passes_on_complete_data(records):
    report = c.validate(*records, expected_count=2)
    assert report["ok"] is True
    assert report["service_count"] == 2
    assert report["services_with_legal_links"] == 1
    assert report["legal_link_count"] == 2
    assert report["distinct_competent_authorities"] == 2
    assert report["services_with_conflicting_text"] == 1


def test_validate_fails_on_count_mismatch(records):
    report = c.validate(*records, expected_count=3)
    assert report["ok"] is False and report["count_matches_endpoint"] is False


@pytest.mark.parametrize(
    "predicate, field",
    [(c.DCT_TITLE, "missing_title"), (c.CV_COMPETENT_AUTHORITY, "missing_competent_authority")],
)
def test_validate_fails_when_required_field_is_missing(predicate, field):
    rows = [r for r in fixture_rows() if not (r["s"]["value"] == BRREG and r["p"]["value"] == predicate)]
    report = c.validate(*c.build_records(rows, RETRIEVED_AT), expected_count=2)
    assert report["ok"] is False
    assert report[field] == ["service:brreg:103"]


def test_validate_fails_on_authority_without_orgnr():
    rows = fixture_rows() + [row(BRREG, c.CV_COMPETENT_AUTHORITY, uri("https://example.org/org/x"))]
    report = c.validate(*c.build_records(rows, RETRIEVED_AT), expected_count=2)
    assert report["ok"] is False and report["missing_orgnr"] == ["service:brreg:103"]


def test_unmodelled_predicates_are_reported_not_dropped_silently():
    rows = fixture_rows() + [row(BRREG, "http://data.europa.eu/m8g/isGroupedBy", uri("https://example.org/event"))]
    services, links = c.build_records(rows, RETRIEVED_AT)
    assert services[0]["other_predicates"] == ["http://data.europa.eu/m8g/isGroupedBy"]
    assert c.validate(services, links, 2)["unmodelled_predicates"] == ["http://data.europa.eu/m8g/isGroupedBy"]


def test_ntriples_are_sorted_deduplicated_and_escaped():
    rows = fixture_rows()
    text = c.to_ntriples(rows + rows[:3])
    lines = text.splitlines()
    assert lines == sorted(lines) and len(lines) == len(rows)
    assert '"Info om \\"tvangsmulkt\\"\\nog plikt"@nb .' in text
    assert "<https://lovdata.no/dokument/NL/lov/1994-06-03-15/%C2%A74> ." in text


def test_ntriples_keep_unusual_line_breaks_on_one_line():
    text = c.to_ntriples([row(BRREG, c.DCT_DESCRIPTION, lit("a\u2028b\x0cc\\d"))])
    assert text.splitlines() == [f'<{BRREG}> <{c.DCT_DESCRIPTION}> "a\\u2028b\\u000Cc\\\\d" .']


def test_run_pages_writes_files_and_is_deterministic(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "PAGE_SIZE", 5)
    fake = FakeEndpoint(fixture_rows())
    original = c.fetch_triples
    monkeypatch.setattr(c, "fetch_triples", lambda fetch: original(fetch, page_size=5))
    report = c.run(tmp_path / "a", fetch=fake, retrieved_at=RETRIEVED_AT)
    assert report["ok"] is True and report["service_count"] == 2
    assert sum("OFFSET" in q for q in fake.queries) == 4  # 17 rows in pages of 5
    c.run(tmp_path / "b", fetch=FakeEndpoint(list(reversed(fixture_rows()))), retrieved_at=RETRIEVED_AT)
    for name in ("fdk_services.jsonl", "fdk_legal_links.jsonl", "fdk_services.ttl", "fdk_services.manifest.json"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name
    first = json.loads((tmp_path / "a" / "fdk_services.jsonl").read_text().splitlines()[0])
    assert first["id"] == "service:brreg:103"


def test_run_reports_failure_when_endpoint_count_differs(tmp_path):
    report = c.run(tmp_path, fetch=FakeEndpoint(fixture_rows(), count=5), retrieved_at=RETRIEVED_AT)
    assert report["ok"] is False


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
    assert len({s["id"] for s in services}) == len(services)
    report = c.validate(services, links, manifest["endpoint_count"])
    assert report["ok"] is True
    for key in ("services_with_legal_links", "distinct_competent_authorities", "services_with_conflicting_text"):
        assert report[key] == manifest[key], key
    ttl_lines = (COMMITTED / "fdk_services.ttl").read_text().splitlines()
    assert len(ttl_lines) == manifest["triple_count"] and ttl_lines == sorted(ttl_lines)
