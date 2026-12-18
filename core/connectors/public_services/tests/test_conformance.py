"""SHACL check: who caused each rule break, and the gate that fails on ours."""

from __future__ import annotations

import pytest

from conftest import require_conformance
from public_services import conformance
from public_services import vocab as v

DATA = """
@prefix cpsv: <http://purl.org/vocab/cpsv#> . @prefix dct: <http://purl.org/dc/terms/> .
@prefix cv: <http://data.europa.eu/m8g/> .
<https://example.org/s/1> a cpsv:PublicService ;
  dct:identifier "s1" ; dct:title "Tjeneste"@nb ; dct:description "Beskrivelse"@nb ;
  cv:hasCompetentAuthority <https://example.org/org/1> ;
  cv:contactPoint <https://example.org/cp/1> ;
  cv:hasCost <https://example.org/cost/1> .
<https://example.org/org/1> a <http://www.w3.org/ns/regorg#RegisteredOrganization> ; dct:title "Etat"@nb .
<https://example.org/cp/1> a cv:ContactPoint ; cv:email "post@example.org" .
"""


@pytest.fixture
def data(tmp_path):
    require_conformance()
    path = tmp_path / "data.ttl"
    path.write_text(DATA, encoding="utf-8")
    return path


def causes(report):
    return {(g["path"].rsplit("/", 1)[-1], g["constraint"]): g["cause"] for g in report["groups"]}


def test_passthrough_missing_record_we_do_not_fetch_is_our_fault(data):
    report = conformance.check_no(data)
    found = causes(report)
    # cv:hasCost is not a link the connector follows, and the cost record is missing from the export.
    assert found[("hasCost", "ClassConstraintComponent")] == "connector"
    # The authority record is in the export; its type is what the source says.
    assert found[("hasCompetentAuthority", "ClassConstraintComponent")] == "source_data"
    gate = conformance.gate(report)
    assert [g["path"] for g in gate] == [v.CV + "hasCost"]
    assert report["results_by_cause"]["connector"] == 1


COST = "https://example.org/cost/1"


def test_record_the_source_does_not_describe_either_is_source_data(data):
    asked = []

    def source_types(nodes):
        asked.append(nodes)
        return {}  # the source holds nothing about the cost record

    report = conformance.check(data, conformance.no_shapes_path(), "NO", source_types=source_types)
    assert asked == [{COST}]
    assert causes(report)[("hasCost", "ClassConstraintComponent")] == "source_data"
    assert conformance.gate(report) == []
    assert report["unfetched_records_checked_with_source"] == {"asked": 1, "described_by_source": 0}


def test_record_the_source_holds_with_the_wanted_class_stays_our_fault(data):
    report = conformance.check(
        data, conformance.no_shapes_path(), "NO", source_types=lambda nodes: {COST: {v.CV + "Cost"}}
    )
    assert causes(report)[("hasCost", "ClassConstraintComponent")] == "connector"
    assert conformance.gate(report)


def test_record_the_source_describes_as_something_else_is_source_data(data):
    # Fetching it would not satisfy the rule, so the break is the source's.
    report = conformance.check(
        data,
        conformance.no_shapes_path(),
        "NO",
        source_types=lambda nodes: {COST: {"http://www.w3.org/2006/vcard/ns#Organization"}},
    )
    assert causes(report)[("hasCost", "ClassConstraintComponent")] == "source_data"
    assert conformance.gate(report) == []


def test_gate_passes_once_the_missing_record_is_in_the_export(data):
    data.write_text(DATA + "\n<https://example.org/cost/1> a <http://data.europa.eu/m8g/Cost> .\n", encoding="utf-8")
    report = conformance.check_no(data)
    assert conformance.gate(report) == []
    assert ("hasCost", "ClassConstraintComponent") not in causes(report)


def test_mapped_export_every_break_is_ours_unless_accepted_with_a_reason(data):
    plain = conformance.check(data, conformance.no_shapes_path(), "NO", export_mode="mapped")
    assert set(plain["results_by_cause"]) == {"connector"} and conformance.gate(plain)
    accepted = [(g["path"], g["constraint"], "documented choice") for g in plain["groups"]]
    report = conformance.check(data, conformance.no_shapes_path(), "NO", export_mode="mapped", accepted=accepted[:1])
    first = next(g for g in report["groups"] if g["cause"] == "connector_accepted")
    assert first["accepted_reason"] == "documented choice"
    assert len(conformance.gate(report)) == len(plain["groups"]) - 1


def test_report_carries_the_pinned_rules_checksum_and_totals(data):
    report = conformance.check_no(data)
    assert report["shapes_sha256"] == conformance.NO_SHAPES_SHA256
    assert report["shapes_commit"] == conformance.NO_SHAPES_COMMIT
    assert sum(report["results_by_cause"].values()) == report["result_count"] == sum(g["count"] for g in report["groups"])
    assert sum(report["results_by_severity"].values()) == report["result_count"]


def test_shipped_rules_file_is_the_pinned_one():
    assert conformance.sha256_file(conformance.no_shapes_path()) == conformance.NO_SHAPES_SHA256


def test_changed_rules_file_is_refused(data, tmp_path):
    other = tmp_path / "shapes.ttl"
    other.write_text(conformance.no_shapes_path().read_text("utf-8") + "\n# edited\n", encoding="utf-8")
    with pytest.raises(conformance.ShapesChanged):
        conformance.check(data, other, "edited", expected_sha256=conformance.NO_SHAPES_SHA256)
