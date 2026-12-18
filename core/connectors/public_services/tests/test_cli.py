"""Command line: exit codes and options."""

from __future__ import annotations

import json

import pytest

from conftest import RecordedSparql, require_conformance
from public_services import __main__ as cli
from public_services import conformance
from public_services.http import HttpConfig, SourceError
from public_services.sources import fdk

TURTLE = """
@prefix cpsv: <http://purl.org/vocab/cpsv#> . @prefix dct: <http://purl.org/dc/terms/> .
@prefix cv: <http://data.europa.eu/m8g/> .
<https://example.org/s/1> a cpsv:PublicService ; dct:identifier "s1" ; dct:title "Bygglov"@sv ;
  cv:hasCompetentAuthority <https://example.org/org/1> ; cv:contactPoint [ a cv:ContactPoint ; cv:email "a@b.se" ] .
"""


def use(monkeypatch, fake):
    seen = {}

    def http_fetcher(endpoint=fdk.ENDPOINT, config=HttpConfig()):
        seen["config"] = config
        return fake

    monkeypatch.setattr(fdk, "http_fetcher", http_fetcher)
    return seen


def test_exit_0_when_all_hard_checks_pass(tmp_path, monkeypatch, capsys):
    use(monkeypatch, RecordedSparql())
    assert cli.main(["fdk", "--out", str(tmp_path), "--retrieved-at", "2026-12-18T12:00:00Z"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["ok"] is True and printed["service_count"] == 8
    assert printed["shacl_shapes_sha256"] == conformance.NO_SHAPES_SHA256
    assert conformance.CPSV_AP_NO_VERSION == "1.2.0"
    assert printed["cpsv_ap_no_version"] == "1.2.0"
    assert (tmp_path / "fdk_services.manifest.json").exists()


def test_exit_1_when_a_hard_check_fails_and_the_manifest_says_why(tmp_path, monkeypatch, capsys):
    use(monkeypatch, RecordedSparql(count=8, count_after=9))
    assert cli.main(["fdk", "--out", str(tmp_path)]) == 1
    manifest = json.loads((tmp_path / "fdk_services.manifest.json").read_text())
    assert manifest["ok"] is False and "source_stable_during_fetch" in manifest["failures"]


def test_exit_2_and_nothing_written_when_the_source_cannot_be_read(tmp_path, monkeypatch, capsys):
    def broken(query):
        raise SourceError("gave up on https://example.org after 5 attempts; last problem: HTTP 503")

    use(monkeypatch, broken)
    out = tmp_path / "out"
    assert cli.main(["fdk", "--out", str(out)]) == 2
    assert "gave up on" in capsys.readouterr().err
    assert not out.exists()


def test_exit_2_when_the_source_is_larger_than_the_limit(tmp_path, monkeypatch, capsys):
    use(monkeypatch, RecordedSparql())
    out = tmp_path / "out"
    assert cli.main(["fdk", "--out", str(out), "--max-triples", "50"]) == 2
    assert "exceed the limit of 50" in capsys.readouterr().err
    assert not out.exists()


def test_timeout_and_retries_options_reach_the_http_layer(tmp_path, monkeypatch, capsys):
    seen = use(monkeypatch, RecordedSparql())
    cli.main(["fdk", "--out", str(tmp_path), "--timeout", "7", "--retries", "1"])
    assert seen["config"] == HttpConfig(timeout=7.0, retries=1)


def test_missing_source_argument_is_a_usage_error():
    with pytest.raises(SystemExit) as error:
        cli.main([])
    assert error.value.code == 2


def test_any_cpsv_ap_file_goes_through_the_same_core(tmp_path, capsys):
    require_conformance()
    path = tmp_path / "se.ttl"
    path.write_text(TURTLE, encoding="utf-8")
    code = cli.main(["rdf", str(path), "--key", "demo", "--jurisdiction", "SE", "--out", str(tmp_path / "out")])
    assert code == 0
    record = json.loads((tmp_path / "out" / "demo_services.jsonl").read_text())
    assert record["id"] == "service:demo:s1" and record["title"] == {"sv": "Bygglov"} and record["jurisdiction"] == "SE"
    assert record["contact_points"][0]["email"] == ["a@b.se"]
    assert record["provenance"]["licence"] is None  # unknown licence is not guessed
