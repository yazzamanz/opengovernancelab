"""SSB's list of tables and the variables of named tables (issue #15). No network; invented tables."""

from __future__ import annotations

import json

import pytest

from public_services.http import SourceError
from ssb_pxweb import catalogue
from ssb_pxweb.__main__ import TABLES_FILE, TABLES_MANIFEST, VARIABLES_FILE, run_tables


def row(number, label, subject="Befolkning"):
    return {"id": number, "label": f"{number}: {label}", "updated": "2026-06-12T06:00:00Z", "firstPeriod": "2026", "lastPeriod": "2050",
            "timeUnit": "Annual", "category": "public", "subjectCode": "be", "variableNames": ["region", "alder", "år"],
            "paths": [[{"id": "be", "label": subject, "sortCode": "1"}, {"id": "be01", "label": "Framskrivinger", "sortCode": "2"}]]}


ROWS = [row("14746", "Framskrevet folkemengde"), row("07459", "Befolkning"), row("12367", "Kommuneregnskap", "Offentlig sektor")]
METADATA = {"14746": {"label": "14746: Framskrevet folkemengde", "updated": "2026-06-12T06:00:00Z", "id": ["Region", "Alder", "ContentsCode", "Tid"],
                      "role": {"geo": ["Region"], "time": ["Tid"], "metric": ["ContentsCode"]},
                      "dimension": {"Region": {"label": "region", "category": {"index": {"0301": 0, "3101": 1}, "label": {"0301": "Oslo", "3101": "Halden"}}},
                                    "Alder": {"label": "alder", "category": {"index": ["000", "001", "002"], "label": {"000": "0 år"}}},
                                    "ContentsCode": {"label": "statistikkvariabel", "category": {"index": {"MMMM": 0}, "label": {"MMMM": "Hovedalternativet"}}},
                                    "Tid": {"label": "år", "category": {"index": {"2026": 0, "2027": 1}, "label": {}}}}}}


def fake(rows=ROWS, stated=None, page_size=2):
    def get(url):
        if "/metadata" in url:
            table = url.split("/tables/")[1].split("/")[0]
            return METADATA.get(table, {"label": "99999: en annen tabell"})
        page = int(url.split("pageNumber=")[1])
        part = rows[(page - 1) * page_size: page * page_size]
        return {"tables": part, "page": {"pageNumber": page, "totalElements": len(rows) if stated is None else stated, "totalPages": -(-len(rows) // page_size)}}
    return get


def test_every_page_is_read_and_a_table_keeps_its_paths():
    records, facts = catalogue.tables(fake())
    assert [r["table"] for r in records] == ["07459", "12367", "14746"] and facts == {"tables_stated_by_the_source": 3, "pages_read": 2, "rows_without_an_id": 0}
    first = records[-1]
    assert first["id"] == "ssb:table:14746" and first["type"] == "ssb_table" and first["link"] == "https://www.ssb.no/statbank/table/14746"
    assert first["paths"] == [[{"id": "be", "label": "Befolkning"}, {"id": "be01", "label": "Framskrivinger"}]]
    assert first["variable_names"] == ["region", "alder", "år"] and first["last_period"] == "2050"


def test_variables_of_a_named_table_keep_their_codes_in_order():
    found = catalogue.variables("14746", fake())
    assert [(v["variable"], v["values"], v["role"]) for v in found] == [("Region", 2, "geo"), ("Alder", 3, None), ("ContentsCode", 1, "metric"), ("Tid", 2, "time")]
    assert found[0]["id"] == "ssb:table:14746:Region" and found[0]["value_codes"] == ["0301", "3101"] and found[0]["value_labels"]["0301"] == "Oslo"
    assert found[1]["value_labels"] == {"000": "0 år", "001": None, "002": None}
    with pytest.raises(SourceError):
        catalogue.variables("07459", fake())                       # the answer is for another table


def test_run_writes_both_files_and_checks_the_count(tmp_path):
    manifest = run_tables(tmp_path, ["14746"], "2026-12-19T12:00:00Z", fake())
    assert manifest["ok"] and manifest["tables"] == 3 and manifest["tables_stated_by_the_source"] == 3
    assert manifest["tables_with_variables_read"] == {"14746": {"Region": 2, "Alder": 3, "ContentsCode": 1, "Tid": 2}}
    assert manifest["tables_by_top_subject"] == {"Befolkning": 2, "Offentlig sektor": 1} and manifest["licence"]["verified"] is False
    assert len((tmp_path / TABLES_FILE).read_text("utf-8").splitlines()) == 3
    variables = [json.loads(line) for line in (tmp_path / VARIABLES_FILE).read_text("utf-8").splitlines()]
    assert len(variables) == 4 and variables[0]["provenance"]["source"] == "ssb"
    assert json.loads((tmp_path / TABLES_MANIFEST).read_text("utf-8"))["outputs"][TABLES_FILE]["records"] == 3


def test_a_count_that_differs_from_what_ssb_states_fails(tmp_path):
    manifest = run_tables(tmp_path, [], "2026-12-19T12:00:00Z", fake(stated=4))
    assert manifest["ok"] is False and manifest["failures"] == ["count_differs_from_what_the_source_states"]


def test_an_answer_that_is_not_a_list_of_tables_is_a_source_error():
    with pytest.raises(SourceError):
        catalogue.tables(lambda url: {"error": "x"})
