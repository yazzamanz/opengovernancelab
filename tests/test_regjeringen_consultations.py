"""The consultation index from regjeringen.no's CSV. No network: the file is made up here."""

from __future__ import annotations

import json

import pytest

from regjeringen import consultations, report
from regjeringen.__main__ import main, run_consultations

HEAD = "Høringsnavn;Url;Departement;Utsendt;Frist;Dager;Status"
BASE = "https://www.regjeringen.no/no/dokumenter/"


def _row(title, page, ministry, sent, deadline, days, status="Ferdigbehandlet", slug="horing"):
    return f"{title};{BASE}{slug}/id{page}/;{ministry};{sent};{deadline};{days};{status}"


ROWS = [
    _row("Seks uker", 1, "Finansdepartementet", "2025-01-06", "2025-02-17", 41),           # exactly 42 days
    _row("Under seks uker", 2, "Finansdepartementet", "2025-01-06", "2025-02-16", 40),      # 41 days
    _row("Tolv uker", 3, "Finansdepartementet", "2025-03-03", "2025-05-26", 84),            # exactly 84 days, Dager equal
    _row("Under tolv uker", 4, "Finansdepartementet", "2025-03-03", "2025-05-25", 82),      # 83 days
    _row("Frist før utsendt", 5, "Energidepartementet", "2009-01-22", "2009-01-16", ""),
    _row("Samme dag", 6, "Energidepartementet", "2010-05-05", "2010-05-05", 0),
    _row("Gammel og åpen", 7, "Digitaliserings- og forvaltningsdepartementet", "2012-06-01", "2012-09-03", 93, "Under behandling"),
    _row("På høring nå", 8, "Energidepartementet", "2026-11-02", "2027-02-01", 90, "På høring"),
    _row("Tittel; med semikolon".replace(";", ","), 9, "Energidepartementet", "2026-01-05", "2026-04-07", 91),
    _row("Samme tittel", 10, "Energidepartementet", "2024-01-08", "2024-04-08", 90, slug="samme"),
    _row("Samme tittel", 11, "Energidepartementet", "2024-01-08", "2024-04-08", 90, slug="samme"),
]
FILE = ("﻿" + "\r\n".join([HEAD, *ROWS]) + "\r\n").encode("utf-8")


def _run(tmp_path, body=FILE, at="2026-12-19T00:00:00Z"):
    asked = []

    def get(address):
        asked.append(address)
        return body

    manifest = run_consultations(tmp_path, get=get, retrieved_at=at)
    records = {r["page_id"]: r for r in map(json.loads, (tmp_path / "consultations.jsonl").read_text().splitlines())}
    return manifest, records, asked


def test_the_same_rows_in_another_order_give_another_file_checksum_and_the_same_rows_checksum(tmp_path):
    shuffled = ("\ufeff" + "\r\n".join([HEAD, *reversed(ROWS)]) + "\r\n").encode("utf-8")
    first, second = _run(tmp_path / "a")[0]["source"], _run(tmp_path / "b", shuffled)[0]["source"]
    assert first["sha256"] != second["sha256"] and first["rows_sorted_sha256"] == second["rows_sorted_sha256"]
    changed = FILE.replace(b"Seks uker", b"Sju uker")
    assert _run(tmp_path / "c", changed)[0]["source"]["rows_sorted_sha256"] != first["rows_sorted_sha256"]


def test_the_whole_index_is_one_request_to_an_address_without_parameters(tmp_path):
    manifest, _, asked = _run(tmp_path)
    assert asked == [consultations.URL] and "?" not in consultations.URL and manifest["source"]["requests"] == 1
    assert manifest["consultations"] == 11 and manifest["ok"]


def test_the_length_of_a_deadline_is_counted_from_the_dates_and_dager_is_kept_as_written(tmp_path):
    manifest, records, _ = _run(tmp_path)
    six = records["1"]
    assert six["days_between_dates"] == 42 and six["deadline_length_days"] == 42 and six["days_as_written"] == 41
    assert six["days_as_written_minus_days_between_dates"] == -1
    assert manifest["days_as_written_against_days_between_dates"] == {"equal": 2, "no_number_or_no_dates": 1, "one_less": 8}
    assert manifest["what_the_column_dager_would_give"]["under_42"] == 3  # with Dager, exactly six weeks would count as under


def test_exactly_six_weeks_is_not_under_six_weeks():
    records, _ = consultations.build(FILE, {})
    by_page = {r["page_id"]: r for r in records}
    assert by_page["1"]["under_six_weeks"] is False and by_page["2"]["under_six_weeks"] is True
    assert by_page["2"]["deadline_length_days"] == 41


def test_exactly_twelve_weeks_is_not_under_twelve_weeks():
    records, _ = consultations.build(FILE, {})
    by_page = {r["page_id"]: r for r in records}
    assert by_page["3"]["deadline_length_days"] == 84 and by_page["3"]["under_twelve_weeks"] is False
    assert by_page["4"]["deadline_length_days"] == 83 and by_page["4"]["under_twelve_weeks"] is True


def test_a_deadline_before_or_on_the_day_sent_gets_no_length_and_no_mark_and_is_counted(tmp_path):
    manifest, records, _ = _run(tmp_path)
    before, same = records["5"], records["6"]
    assert before["length_status"] == "deadline_before_sent" and before["days_between_dates"] == -6
    assert same["length_status"] == "deadline_on_the_day_sent" and same["days_between_dates"] == 0
    for record in (before, same):
        assert record["deadline_length_days"] is None and record["under_six_weeks"] is None and record["under_twelve_weeks"] is None
    assert manifest["by_length_status"] == {"deadline_before_sent": 1, "deadline_on_the_day_sent": 1, "ok": 9}
    assert manifest["deadline_lengths"]["with_a_deadline_length"] == 9 and manifest["deadline_lengths"]["under_six_weeks"] == 1
    assert manifest["exactly_six_weeks"] == 1 and manifest["exactly_twelve_weeks"] == 1


def test_the_page_id_is_the_key_and_the_title_and_slug_are_not(tmp_path):
    manifest, records, _ = _run(tmp_path)
    assert records["10"]["id"] == "regjeringen:consultation:10" and records["11"]["id"] == "regjeringen:consultation:11"
    assert records["10"]["title"] == records["11"]["title"] and manifest["failures"] == []
    twice = FILE + (_row("En annen tittel", 10, "Energidepartementet", "2024-01-08", "2024-04-08", 90, slug="annen") + "\r\n").encode()
    assert _run(tmp_path / "x", twice)[0]["failures"] == ["duplicate_ids"]


def test_the_ministry_is_named_as_the_source_names_it_today_and_the_status_as_it_writes_it(tmp_path):
    manifest, records, _ = _run(tmp_path)
    old = records["7"]
    assert old["ministry_as_named_today"] == "Digitaliserings- og forvaltningsdepartementet" and old["year_sent"] == 2012
    assert "ministry" not in old and "status" not in old and old["status_as_written"] == "Under behandling"
    assert manifest["by_status_as_written"] == {"Ferdigbehandlet": 9, "På høring": 1, "Under behandling": 1}
    assert manifest["not_finished_and_sent_three_or_more_years_ago"] == {"consultations": 1, "by_year_sent": {"2012": 1}}
    assert "not the ministry at the time" in manifest["notes"]["ministry"]


def test_no_output_calls_a_short_deadline_a_breach(tmp_path):
    manifest, _, _ = _run(tmp_path)
    everything = (json.dumps(manifest, ensure_ascii=False) + (tmp_path / "consultations.jsonl").read_text()
                  + (tmp_path / "consultations_summary.json").read_text()).lower()
    for word in ("breach", "violation", "too short", "brudd", "for kort", "illegal"):
        assert word not in everything
    assert "eea matters" in manifest["notes"]["marks"].lower()


def test_the_summary_counts_per_year_and_per_ministry_and_year(tmp_path):
    _run(tmp_path)
    summary = json.loads((tmp_path / "consultations_summary.json").read_text())
    assert summary["by_year_sent"]["2025"] == {"consultations": 4, "with_a_deadline_length": 4, "median_days": 62.5,
                                               "under_six_weeks": 1, "under_twelve_weeks": 3}
    assert summary["by_ministry_as_named_today_and_year_sent"]["Energidepartementet"]["2009"] == {
        "consultations": 1, "with_a_deadline_length": 0, "median_days": None, "under_six_weeks": 0, "under_twelve_weeks": 0}
    assert summary["all"]["consultations"] == 11 and set(summary["by_ministry_as_named_today"]) == {
        "Digitaliserings- og forvaltningsdepartementet", "Energidepartementet", "Finansdepartementet"}


def test_a_file_of_another_shape_stops_the_run_and_a_bad_row_fails_it(tmp_path, capsys, monkeypatch):
    with pytest.raises(report.SourceError):
        run_consultations(tmp_path / "a", get=lambda address: b"Navn;Url\r\nx;y\r\n")
    assert not (tmp_path / "a").exists()
    short = ("﻿" + "\r\n".join([HEAD, ROWS[0], "bare;tre;felt", _row("Annen vert", 12, "X", "2025-01-01", "2025-03-01", 58).replace("www.regjeringen.no", "example.org")]) + "\r\n").encode()
    manifest, records, _ = _run(tmp_path / "b", short)
    assert manifest["failures"] == ["rows_not_read"] and [p["problem"] for p in manifest["problems"]] == ["not_seven_fields", "no_page_id_in_the_address"]
    assert list(records) == ["1"]
    monkeypatch.setattr(report, "http_get", lambda address: None)
    monkeypatch.setattr("regjeringen.__main__.run_consultations", lambda out, retrieved_at=None: (_ for _ in ()).throw(report.SourceError("gone")))
    assert main(["consultations", "--out", str(tmp_path / "c")]) == 2 and "gone" in capsys.readouterr().err
