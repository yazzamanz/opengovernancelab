"""The requirements outside reports name, and the runner that checks the graph against them (issues #232, #214, #216).

The fixture tests need nothing but the files in core/ontology/lab/report_requirements. The runner is tested on a
hand-made graph with invented law text.
"""

from __future__ import annotations

import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from ogl_ontology.ids import resolve_legal_ref

ROOT = Path(__file__).parents[1]
HERE = ROOT / "core/ontology/lab/report_requirements"
_spec = importlib.util.spec_from_file_location("run_report_requirements", ROOT / "core/ontology/lab/run_report_requirements.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def load(name):
    return json.loads((HERE / name).read_text("utf-8"))


INDICATORS = load("menon2022_indicators.json")
MENON2026 = load("menon2026_candidates.json")
COUNTS = load("external_counts.json")
REQUIREMENTS = load("requirements.json")
LOVDATA = re.compile(r"^https://lovdata\.no/dokument/(NL/lov|SF/forskrift)/\d{4}-\d{2}-\d{2}(-\d+)?(/§[0-9A-Za-z-]+)?$")


# --- the Menon 2022 indicators ----------------------------------------------------------------------------

def test_forty_indicators_with_unique_ids():
    ids = [row["id"] for row in INDICATORS["indicators"]]
    assert ids == [f"M22-{n:02d}" for n in range(1, 41)]


def test_area_counts_match_table_7_1():
    """Table 7.1 has 41 entries in 11 areas: one indicator (M22-03) stands in two areas."""
    counted = Counter(row["area"] for row in INDICATORS["indicators"])
    shared = INDICATORS["shared_indicator"]
    counted[shared["also_in_area"]] += 1
    assert dict(counted) == INDICATORS["area_counts_in_table_7_1"]
    assert sum(counted.values()) == 41 and len(counted) == 11


def test_every_indicator_is_traceable():
    for row in INDICATORS["indicators"]:
        assert row["requirement"] and row["as_written"] and row["where_in_report"], row["id"]
        assert row["data_source"] and isinstance(row["variables"], list), row["id"]
        assert row["ref_kind"] in {"section", "guideline", "expectation", "unstated"}, row["id"]


def test_rows_outside_law_have_no_section():
    for row in INDICATORS["indicators"]:
        if row["ref_kind"] == "section":
            assert row["refs"], row["id"]
        else:
            assert row["refs"] == [], row["id"]


def test_every_reference_parses():
    for row in INDICATORS["indicators"] + MENON2026["candidates"]:
        for ref in row["refs"]:
            assert LOVDATA.match(ref), (row["id"], ref)
            resolved = resolve_legal_ref(ref)
            assert resolved["status"] in {"resolved", "regulation_unverified", "not_in_current_laws"}, (row["id"], ref)
            assert resolved["law_graph_id"], (row["id"], ref)


@pytest.mark.parametrize("ref", ["https://lovdata.no/dokument/NL/lov/1992-07-17-100/§4-5"])
def test_replaced_laws_are_flagged(ref):
    assert resolve_legal_ref(ref)["status"] == "not_in_current_laws"


def test_laws_in_force_resolve():
    """The current laws the indicators cite most are in the current-laws list."""
    for ref in ("https://lovdata.no/dokument/NL/lov/2011-06-24-30/§3-2",   # helse- og omsorgstjenesteloven
                "https://lovdata.no/dokument/NL/lov/2008-06-27-71/§25-1",  # plan- og bygningsloven
                "https://lovdata.no/dokument/NL/lov/1967-02-10/§28"):      # forvaltningsloven
        assert resolve_legal_ref(ref)["status"] == "resolved", ref


# --- the Menon 2026 candidates and the outside counts -------------------------------------------------------

def test_thirteen_candidates_ranked():
    candidates = MENON2026["candidates"]
    assert [c["id"] for c in candidates] == [f"M26-K{n:02d}" for n in range(1, 14)]
    assert [c["rank"] for c in candidates] == list(range(1, 14))
    assert all(c["where_in_report"] and c["as_written"] and c["change_by"] for c in candidates)


def test_external_counts_are_well_formed():
    counts = COUNTS["counts"]
    assert [c["id"] for c in counts] == [f"C-{n:02d}" for n in range(1, len(counts) + 1)]
    for c in counts:
        assert isinstance(c["value"], int) and c["value"] > 0, c["id"]
        assert c["qualifier"] in {"at least", "over", "about", "exactly"}, c["id"]
        assert c["source"] and c["left_out"], c["id"]


# --- the AI mark (AGENTS.md rule 4) ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", runner.FIXTURES)
def test_every_fixture_is_marked_as_generated_and_unreviewed(name):
    data = load(name)
    assert data.get("generated_by"), name
    assert data["generated_by"].get("agent") and data["generated_by"].get("model") and data["generated_by"].get("date"), name
    assert data.get("review_status") in {"unreviewed", "reviewed"}, name
    if data["review_status"] != "unreviewed":
        assert data.get("reviewed_by"), f"{name} says it is reviewed but names no reviewer"


def test_record_is_unreviewed_while_any_fixture_is():
    fixtures = {name: load(name) for name in runner.FIXTURES}
    assert runner.marks(fixtures)["review_status"] == "unreviewed"
    checked = {name: {**data, "review_status": "reviewed", "reviewed_by": "a person"} for name, data in fixtures.items()}
    assert runner.marks(checked)["review_status"] == "reviewed"
    checked[runner.FIXTURES[0]] = {**checked[runner.FIXTURES[0]], "reviewed_by": None}
    assert runner.marks(checked)["review_status"] == "unreviewed"


# --- the requirement catalogue ----------------------------------------------------------------------------

def test_requirements_catalogue():
    rows = REQUIREMENTS["requirements"]
    assert [r["id"] for r in rows] == [f"R-{n:02d}" for n in range(1, len(rows) + 1)]
    for r in rows:
        assert r["need"] and r["acceptance"] and r["sources"] and r["issues"], r["id"]
        assert r["checked_by"] in REQUIREMENTS["how_checked"], r["id"]
        for source in r["sources"]:
            assert source["report"] and source["where"], r["id"]


def test_automated_requirements_name_tests_that_exist():
    """A requirement said to be checked by pytest must name a test function that is in this file."""
    here = Path(__file__).read_text("utf-8")
    for r in REQUIREMENTS["requirements"]:
        for test in r["tests"]:
            if test.startswith("tests/test_report_requirements.py::"):
                name = test.split("::")[1]
                assert f"def {name}(" in here, (r["id"], name)


# --- the runner, on a hand-made graph -------------------------------------------------------------------------

HOL, PBL, REG = "law:2011-06-24-30", "law:2008-06-27-71", "forskrift:2017-12-15-2105"
LAWS = {"2011-06-24-30": None, "2008-06-27-71": None}


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def edge(source, target):
    return {"id": f"edge:{source}:{target}", "type": "HENVISER_TIL", "from": source, "to": target}


NODES = [
    node("law", HOL, title="Helse- og omsorgstjenesteloven", dokid="NL/lov/2011-06-24-30", eli=None),
    node("law", PBL, title="Plan- og bygningsloven", dokid="NL/lov/2008-06-27-71", eli=None),
    node("forskrift", REG, title="Forskrift om konsekvensutredninger", dokid="SF/forskrift/2017-12-15-2105", eli=None),
    node("section", f"section:2011-06-24-30:p32", law_id=HOL, number="3-2", title="§ 3-2", status="in_force"),
    node("section", f"section:2008-06-27-71:p251", law_id=PBL, number="25-1", title="§ 25-1", status="in_force"),
    node("section", f"section:2017-12-15-2105:p4", law_id=REG, number="4", title="§ 4", status="in_force"),
    node("paragraph", "p:hol:1", section_id="section:2011-06-24-30:p32", ordinal=1, kind="ledd", text="Kommunen skal tilby helsetjenester."),
    node("paragraph", "p:pbl:1", section_id="section:2008-06-27-71:p251", ordinal=1, kind="ledd", text="Tilsyn gjennomføres av bygningsmyndigheten."),
]
EDGES = [edge(REG, "section:2008-06-27-71:p251"), edge("section:2011-06-24-30:p32", "section:2008-06-27-71:p251")]
FIXTURE_ROWS = {"indicators": [
    {"id": "A", "as_written": "hol § 3-2", "ref_kind": "section", "refs": ["https://lovdata.no/dokument/NL/lov/2011-06-24-30/§3-2"]},
    {"id": "B", "as_written": "pbl § 25-1", "ref_kind": "section", "refs": ["https://lovdata.no/dokument/NL/lov/2008-06-27-71/§25-1"]},
    {"id": "C", "as_written": "FOA § 4", "ref_kind": "section", "refs": ["https://lovdata.no/dokument/SF/forskrift/2017-12-15-2105/§4"]},
    {"id": "D", "as_written": "veileder", "ref_kind": "guideline", "refs": []},
    {"id": "E", "as_written": "bvl § 4-5", "ref_kind": "section", "refs": ["https://lovdata.no/dokument/NL/lov/1992-07-17-100/§4-5"]},
    {"id": "F", "as_written": "hol § 9-9", "ref_kind": "section", "refs": ["https://lovdata.no/dokument/NL/lov/2011-06-24-30/§9-9"]},
]}


def test_runner_on_a_hand_made_graph():
    result = runner.check(NODES, EDGES, FIXTURE_ROWS, {"candidates": []}, COUNTS, LAWS)
    rows = {row["id"]: row for row in result["menon2022_indicators"]["rows"]}
    assert rows["A"]["status"] == "all_found" and rows["A"]["refs"][0]["duty_candidate"] is True
    assert rows["B"]["refs"][0]["duty_candidate"] is False          # a duty, but not in words the reader knows
    assert rows["B"]["refs"][0]["referring_laws"] == 1 and rows["B"]["refs"][0]["referring_regulations"] == 1
    assert rows["C"]["status"] == "all_found" and rows["C"]["refs"][0]["duty_candidate"] is None  # a regulation
    assert rows["D"]["status"] == "no_section_stated"
    assert rows["E"]["refs"][0]["graph_status"] == "document_not_in_graph"
    assert rows["F"]["refs"][0]["graph_status"] == "section_not_found_in_graph"
    summary = result["menon2022_indicators"]["summary"]
    assert summary["rows_by_status"] == {"all_found": 3, "no_section_stated": 1, "not_all_found": 2}
    assert summary["sections_found"] == 3 and summary["sections_found_in_laws"] == 2
    assert summary["sections_the_duty_reader_marks"] == 1 and summary["share_marked"] == 0.5
    assert summary["law_sections_not_marked"] == ["section:2008-06-27-71:p251"]
    assert result["counts_side_by_side"]["ours"]["candidate_sections"] == 1
    assert [c["id"] for c in result["counts_side_by_side"]["others"]] == [c["id"] for c in COUNTS["counts"]]


def test_runner_command_writes_the_record(tmp_path):
    graph = tmp_path / "graph.json"
    graph.write_text(json.dumps({"nodes": NODES, "edges": EDGES}), "utf-8")
    assert runner.main([str(graph), "--out", str(tmp_path / "out")]) == 0
    record = json.loads((tmp_path / "out/report_requirements.json").read_text("utf-8"))
    assert record["type"] == "report_requirements_check" and record["review_status"] == "unreviewed"
    assert set(record["fixtures"]) == set(runner.FIXTURES)
    assert all(m["generated_by"] and m["review_status"] == "unreviewed" for m in record["fixtures"].values())
    assert record["menon2022_indicators"]["summary"]["rows"] == 40
    assert record["menon2026_candidates"]["summary"]["rows"] == 13
