"""Norway, on a recorded real slice of the catalogue (tests/fixtures/fdk_slice.sparql.json)."""

from __future__ import annotations

import json

import pytest

from conftest import RETRIEVED_AT, RecordedSparql, require_conformance
from public_services import __main__ as cli
from public_services import conformance
from public_services.http import SourceError
from public_services.sources import fdk


@pytest.fixture
def out(tmp_path):
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, RecordedSparql())
    services = [json.loads(line) for line in (tmp_path / "fdk_services.jsonl").read_text().splitlines()]
    links = [json.loads(line) for line in (tmp_path / "fdk_legal_links.jsonl").read_text().splitlines()]
    return report, {s["id"]: s for s in services}, links, tmp_path


def test_slice_passes_all_hard_checks(out):
    report, services, links, _ = out
    assert report["ok"] is True and report["failures"] == []
    assert report["service_count"] == report["endpoint_count"] == 8
    assert report["services_by_host"] == {"data.brreg.no": 3, "platform.altinn.no": 5}
    assert report["source_changed_during_fetch"] is False
    assert report["linked_records_downloaded"] == report["linked_records_described_by_endpoint"] == 7
    assert report["law_reference"]["pack_sha256"] == fdk.current_laws()["pack_sha256"]


def test_brreg_service_keeps_its_cpsv_follows_links(out):
    _, services, links, _ = out
    mine = [x for x in links if x["service_id"] == "service:brreg:103"]
    assert services["service:brreg:103"]["title"] == {"nb": "Konsernmelding"}
    assert sorted(x["target_url"] for x in mine) == [
        "https://lovdata.no/dokument/NL/lov/1970-01-16-1/§",
        "https://lovdata.no/dokument/NL/lov/1994-06-03-15/§4",
    ]
    assert all(x["predicate"] == "http://purl.org/vocab/cpsv#follows" and x["pattern"] == "direct_url" for x in mine)


def test_links_to_laws_no_longer_in_force_are_flagged(out):
    report, _, links, _ = out
    gone = sorted({x["parsed"]["lov_id"] for x in links if x["target_in_current_law"] is False})
    assert gone == ["1970-01-16-1", "1985-06-21-78", "1994-06-03-15"]
    assert all(x["target_eli"] is None for x in links if x["target_in_current_law"] is False)
    in_force = [x for x in links if x["target_in_current_law"]]
    assert in_force and all(x["target_eli"].startswith("https://lovdata.no/eli/lov/") for x in in_force)
    assert report["legal_links_target_not_in_current_law"] + report["legal_links_with_eli"] == len(links)


def test_altinn_service_with_two_titles_keeps_both(out):
    _, services, _, _ = out
    service = services["service:altinn:app_brg_konkursbehandling"]
    assert service["title_variants"] == {"en": ["Bankruptcy proceedings", "Konkursbehandling"]}
    assert "test" in service["description_variants"]["en"]


def test_authority_and_contact_details_come_from_linked_records(out):
    _, services, _, _ = out
    ssb = services["service:altinn:ssb-correspondence-vedtak-prod"]
    assert ssb["competent_authority"][0]["id"] == "971526920"
    assert ssb["competent_authority"][0]["name"]
    assert ssb["contact_points"] and ssb["title"].keys() == {"en", "nb", "nn"}
    assert services["service:altinn:brg-migratedcorrespondence-3658-1"]["contact_points"] == []


def test_slice_output_is_byte_identical_across_runs(tmp_path):
    cli.run_fdk(tmp_path / "a", RETRIEVED_AT, RecordedSparql())
    cli.run_fdk(tmp_path / "b", RETRIEVED_AT, RecordedSparql())
    for path in (tmp_path / "a").iterdir():
        assert path.read_bytes() == (tmp_path / "b" / path.name).read_bytes(), path.name


def test_paging_reads_every_row(tmp_path):
    fake = RecordedSparql()
    rows = fdk.fetch_rows(fake, page_size=10)
    assert len(rows) == len({json.dumps(b, sort_keys=True) for part in fake.bindings.values() for b in part})
    assert sum("OFFSET" in q for q in fake.queries) >= 10 + 3 + 1 + 1


# ---------------------------------------------------------------- hard failures


def test_run_fails_when_catalogue_changes_during_download(tmp_path):
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, RecordedSparql(count=8, count_after=9))
    assert report["ok"] is False
    assert report["source_changed_during_fetch"] is True
    assert "source_stable_during_fetch" in report["failures"]


def test_run_fails_when_catalogue_changes_but_final_count_matches(tmp_path):
    # 9 before, 8 after: the count check alone would pass, the stability check must not.
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, RecordedSparql(count=9, count_after=8))
    assert report["count_matches_endpoint"] is True
    assert report["ok"] is False and report["failures"] == ["source_stable_during_fetch"]


def test_run_fails_when_fewer_services_arrive_than_the_endpoint_counts(tmp_path):
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, RecordedSparql(count=12))
    assert report["ok"] is False and report["failures"] == ["count_matches_source"]


def test_run_fails_when_linked_records_are_not_all_downloaded(tmp_path):
    def lose_linked_records(bindings):
        bindings["linked"][:] = bindings["linked"][:5]

    fake = RecordedSparql(mutate=lose_linked_records)
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, fake)
    assert report["ok"] is False and report["failures"] == ["linked_records_complete"]
    assert report["linked_records_downloaded"] < report["linked_records_described_by_endpoint"]


# ------------------------------------------------------------ malformed answers


def drop_key(key):
    def mutate(bindings):
        del bindings["services"][3][key]

    return mutate


def bad_term(bindings):
    bindings["services"][0]["o"] = {"type": "literal"}  # no value


def literal_subject(bindings):
    bindings["linked"][0]["s"] = {"type": "literal", "value": "not a resource"}


def unknown_term_type(bindings):
    bindings["services"][0]["o"] = {"type": "triple", "value": "x"}


def not_a_dict(bindings):
    bindings["services"][2] = "broken"


@pytest.mark.parametrize("mutate", [drop_key("s"), drop_key("p"), drop_key("o"), bad_term, literal_subject, unknown_term_type, not_a_dict])
def test_malformed_sparql_bindings_stop_the_run(tmp_path, mutate):
    with pytest.raises(SourceError, match="SPARQL"):
        cli.run_fdk(tmp_path / "out", RETRIEVED_AT, RecordedSparql(mutate=mutate))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("answer", [{}, {"results": {}}, {"results": {"bindings": "x"}}, [], None, {"results": {"bindings": [{"n": {"type": "literal", "value": "many"}}]}}])
def test_malformed_count_answer_stops_the_run(tmp_path, answer):
    with pytest.raises(SourceError):
        cli.run_fdk(tmp_path, RETRIEVED_AT, lambda query: answer)


# ------------------------------------------------------------------ SHACL gate


def test_shacl_gate_no_rule_break_is_caused_by_the_connector(out):
    """Fails on any rule break that is our fault. Source-data breaks are listed, not hidden."""
    require_conformance()
    _, _, _, folder = out
    report = conformance.check_no(folder / "fdk_services.ttl")
    assert report["shapes_sha256"] == conformance.NO_SHAPES_SHA256
    assert conformance.gate(report) == [], conformance.gate(report)
    assert report["results_by_cause"].keys() == {"source_data"}
    paths = {(g["path"].rsplit("/", 1)[-1], g["constraint"]) for g in report["groups"]}
    # The slice holds the known source problems, so the classifier is exercised on real data.
    assert ("hasCompetentAuthority", "ClassConstraintComponent") in paths
    assert ("cpsv#follows", "ClassConstraintComponent") in paths
    assert ("contactPoint", "MinCountConstraintComponent") in paths


def test_node_types_asks_in_short_queries_and_returns_what_the_source_holds():
    asked = []
    holds = {"https://example.org/a": ["http://x/T1", "http://x/T2"], "https://example.org/c": [None]}

    def fetch(query):
        asked.append(query)
        rows = []
        for node, types in holds.items():
            if f"<{node}>" in query:
                for t in types:
                    row = {"s": {"type": "uri", "value": node}}
                    if t:
                        row["t"] = {"type": "uri", "value": t}
                    rows.append(row)
        return {"results": {"bindings": rows}}

    nodes = {f"https://example.org/{c}" for c in "abcdefgh"}
    assert fdk.node_types(fetch, nodes, max_query_chars=60) == {
        "https://example.org/a": {"http://x/T1", "http://x/T2"},
        "https://example.org/c": set(),  # described, but without a type
    }
    assert len(asked) == 4 and all(len(q) < 250 for q in asked)
    assert fdk.node_types(fetch, set()) == {}


def test_every_service_gets_the_page_a_reader_can_open_and_the_uri_stays_the_identifier(out):
    report, services, _, _ = out
    brreg = services["service:brreg:103"]
    assert brreg["uri"] == "https://data.brreg.no/oppgaveregisteret/api/skjema/103"
    assert brreg["catalogue_page"].startswith("https://data.norge.no/nb/services/") and len(brreg["catalogue_page"]) == 70
    assert report["services_with_catalogue_page"] == 8 and len({s["catalogue_page"] for s in services.values()}) == 8
    assert brreg["provenance"]["source_url"] == fdk.ENDPOINT and brreg["provenance"]["source_page"] == fdk.SOURCE_PAGE
    assert report["source_page"] == fdk.SOURCE_PAGE


def test_no_page_is_made_up_when_the_catalogue_gives_no_id_two_ids_or_an_odd_one(tmp_path):
    fake = RecordedSparql()
    first, second, third, *_ = sorted(fake.record_ids)
    del fake.record_ids[first]
    fake.record_ids[second] = ["00000001-0000-4000-8000-000000000000", "00000002-0000-4000-8000-000000000000"]
    fake.record_ids[third] = ["../admin"]
    report = cli.run_fdk(tmp_path, RETRIEVED_AT, fake)
    services = {s["uri"]: s for s in map(json.loads, (tmp_path / "fdk_services.jsonl").read_text().splitlines())}
    assert [services[uri]["catalogue_page"] for uri in (first, second, third)] == [None, None, None]
    assert report["services_with_catalogue_page"] == 5 and report["ok"] is True
