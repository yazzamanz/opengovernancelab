"""Menon 2022's indicators beside the sections they measure and the KOSTRA tables with their figures (issue #233).

The figures and the law text here are made up for the test. No network.
"""

from __future__ import annotations

import importlib.util
import json
from itertools import product
from pathlib import Path

import pytest

from ogl_publish.steps.kostraindicators import TIES_FILE
from ssb_pxweb import indicators
from ssb_pxweb.__main__ import INDICATORS_FILE, run_duty_indicators
from test_ssb_service_users import FakeSsb

ROOT = Path(__file__).parents[1]
_spec = importlib.util.spec_from_file_location("run_duty_indicators", ROOT / "core/ontology/lab/run_duty_indicators.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)

KOSTRA = runner.load("menon2022_kostra.json")
INDICATORS = runner.load("menon2022_indicators.json")
MEASURES = KOSTRA["measures"]


def test_the_draft_is_marked_and_says_who_chose_each_table():
    assert KOSTRA["review_status"] == "unreviewed" and KOSTRA["reviewed_by"] is None and KOSTRA["generated_by"]["model"]
    assert KOSTRA["licence"]["verified"] is False
    rows = {r["id"]: r for r in INDICATORS["indicators"]}
    for m in MEASURES:
        source = rows[m["indicator"]]
        assert source["refs"], m["indicator"]  # an indicator with no section has nothing to be tied to
        assert m["table_from"] in ("report", "project")
        named = " ".join([source["data_source"], source["where_in_report"]])
        assert (m["table"] in named) == (m["table_from"] == "report"), m["indicator"]
        for number in (m["table_in_report"] or "").split(", "):
            assert number in named, m["indicator"]
        assert m["note"] and bool(m["rule"]) == bool(m["question"]) == bool(m["contents"])
        assert m["rule"] is None or m["rule"]["kind"] in runner.RULES


def test_the_connector_fetches_the_cells_the_two_drafts_use_and_no_others():
    used = {(m["table"], c, tuple(sorted(m["dimensions"].items()))) for m in MEASURES for c in m["contents"].values()}
    ties = json.loads(TIES_FILE.read_text("utf-8"))["ties"]   # the build's own list (tests/test_kostra_indicators.py)
    used |= {(t["table"], t["contents"], tuple(sorted(t["dimensions"].items()))) for t in ties}
    fetched = {(table, c, tuple(sorted(zip(spec["select"], codes)))) for table, spec in indicators.TABLES.items()
               for c in spec["contents"] for codes in product(*spec["select"].values())}
    assert used == fetched


@pytest.mark.parametrize("rule, cells, expected", [
    ({"kind": "yes_no"}, {"figure": 1}, "yes"),
    ({"kind": "yes_no"}, {"figure": 0}, "no"),
    ({"kind": "yes_no"}, {"figure": 2}, "cannot_tell"),
    ({"kind": "yes_no"}, {"figure": None}, "no_figure"),
    ({"kind": "above_zero"}, {"figure": 0.1}, "yes"),
    ({"kind": "above_zero"}, {"figure": 0}, "no"),
    ({"kind": "above_zero"}, {"figure": None}, "no_figure"),
    ({"kind": "all_of"}, {"figure": 3, "whole": 3}, "yes"),
    ({"kind": "all_of"}, {"figure": 2, "whole": 3}, "no"),
    ({"kind": "all_of"}, {"figure": 4, "whole": 3}, "cannot_tell"),
    ({"kind": "all_of"}, {"figure": 0, "whole": 0}, "not_applicable"),
    ({"kind": "all_of"}, {"figure": None, "whole": 0}, "not_applicable"),
    ({"kind": "all_of"}, {"figure": 0, "whole": None}, "no_figure"),
    ({"kind": "at_most", "limit": 21}, {"figure": 21, "cases": 4}, "yes"),
    ({"kind": "at_most", "limit": 21}, {"figure": 22, "cases": 4}, "no"),
    ({"kind": "at_most", "limit": 21}, {"figure": 0, "cases": 0}, "not_applicable"),
    ({"kind": "at_most", "limit": 21}, {"figure": None, "cases": None}, "no_figure"),
    ({"kind": "year_after", "year": 2023}, {"figure": 2024}, "yes"),
    ({"kind": "year_after", "year": 2023}, {"figure": 2023}, "cannot_tell"),
    ({"kind": "year_after", "year": 2023}, {"figure": 2019}, "no"),
    ({"kind": "year_after", "year": 2023}, {"figure": 0}, "cannot_tell"),
])
def test_one_kommune_under_each_rule(rule, cells, expected):
    assert runner.answer(rule, cells) == expected


HOL = "law:2011-06-24-30"
SECTION = "section:2011-06-24-30:p32"
NODES = [
    {"type": "law", "id": HOL, "title": "Helse- og omsorgstjenesteloven", "dokid": "NL/lov/2011-06-24-30", "eli": None},
    {"type": "section", "id": SECTION, "law_id": HOL, "number": "3-2", "title": "§ 3-2", "status": "in_force"},
    {"type": "paragraph", "id": "p:1", "section_id": SECTION, "ordinal": 1, "kind": "ledd", "text": "Kommunen skal tilby helsetjenester."},
]
ROW = {"requirement": "r", "as_written": "hol", "where_in_report": "p. 1", "data_source": "KOSTRA"}
ROWS = {"generated_by": {}, "review_status": "unreviewed", "reviewed_by": None, "indicators": [
    {**ROW, "id": "A", "refs": ["https://lovdata.no/dokument/NL/lov/2011-06-24-30/§3-2"]},
    {**ROW, "id": "B", "refs": ["https://lovdata.no/dokument/NL/lov/1992-07-17-100/§4-5"]},
    {**ROW, "id": "C", "refs": []},
]}
TABLES = {**KOSTRA, "measures": [{"indicator": "A", "table": "1", "table_from": "report", "table_in_report": "1", "contents": {"figure": "X"},
                                  "dimensions": {}, "rule": {"kind": "yes_no"}, "question": "Q?", "note": "n"}]}


def figure(region, value, mark=None, contents="X", year="2025"):
    return {"table": "ssb:table:1", "table_updated": "2026-06-15", "contents_code": contents, "dimensions": {}, "region_code": region,
            "region_name": f"Kommune {region}", "years": {year: value}, "status": {year: mark} if mark else {}}


FIGURES = [figure("0301", 1), figure("3101", 0), figure("3103", None, ":"), figure("3105", None, ".."), figure("3105", 5, contents="Y")]


def test_the_record_ties_the_indicator_to_the_section_and_counts_kommuner():
    record = runner.check(NODES, [], ROWS, TABLES, FIGURES, {"2011-06-24-30": None})
    a, b = record["rows"]
    assert a["sections"][0]["section"] == SECTION and a["sections"][0]["duty_reader_marks"] is True
    assert a["section_from"] == "report" and a["review_status"] == "unreviewed" and record["review_status"] == "unreviewed"
    assert b["sections"][0]["graph_status"] == "document_not_in_graph" and b["measures"] == []
    count = a["measures"][0]["count"]
    assert {k: count[k] for k in runner.ANSWERS} == {"yes": 1, "no": 1, "cannot_tell": 0, "not_applicable": 0, "no_figure": 2}
    assert count["kommuner"] == 4 and count["year"] == "2025" and count["ssb_marks"] == {"..": 1, ":": 1}
    assert record["summary"]["without_a_section"] == ["C"] and record["summary"]["with_a_section"] == 2
    assert record["summary"]["sections_not_in_the_graph"] == ["law:1992-07-17-100 § 4-5"]
    assert "Kommune 0301" not in json.dumps(record)  # no kommune by name
    assert "| A | hol | Q? | 1, 2025 | 1 | 1 | 0 | 0 | 2 |" in runner.table(record)


@pytest.mark.parametrize("figures", [[], [figure("0301", 1), figure("3101", 1, year="2024")]])
def test_figures_that_are_not_whole_stop_the_run(figures):
    with pytest.raises(ValueError, match="not whole"):
        runner.count(TABLES["measures"][0], figures)


def test_the_command_reads_what_the_connector_writes(tmp_path):
    manifest = run_duty_indicators(tmp_path, "2026-01-01", "2026-12-22T12:00:00Z", FakeSsb())
    assert manifest["ok"] and set(manifest["tables"]) == set(indicators.TABLES)
    graph = tmp_path / "graph.json"
    graph.write_text(json.dumps({"nodes": NODES, "edges": []}), "utf-8")
    assert runner.main([str(graph), "--figures", str(tmp_path / INDICATORS_FILE), "--out", str(tmp_path / "out")]) == 0
    record = json.loads((tmp_path / "out/duty_indicators.json").read_text("utf-8"))
    assert record["summary"]["indicators"] == 40 and record["summary"]["with_a_section"] == 37
    counted = [m["count"] for r in record["rows"] for m in r["measures"] if m["count"]]
    assert len(counted) == sum(bool(m["rule"]) for m in MEASURES) and all(c["kommuner"] == 2 for c in counted)
