"""The failure-mode catalogue and its batteries (core/ontology/lab/failure_batteries). No packs, no network.

The graphs here are hand-made with invented laws, as in tests/test_duties.py.
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "core/ontology/lab/failure_batteries"
FILES = ("catalogue.json", "citation_cases.json", "duty_constructions.json")

_spec = importlib.util.spec_from_file_location("run_failure_batteries", ROOT / "core/ontology/lab/run_failure_batteries.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def load(name: str) -> dict:
    return json.loads((HERE / name).read_text("utf-8"))


@pytest.mark.parametrize("name", FILES)
def test_every_file_is_marked_as_generated_and_unreviewed(name):
    data = load(name)
    made = data["generated_by"]
    assert made["agent"] and made["model"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", made["date"])
    assert data["review_status"] == "unreviewed" or (data["review_status"] == "reviewed" and data["reviewed_by"])


def test_catalogue_ids_are_unique_and_every_battery_points_at_modes_that_exist():
    catalogue = load("catalogue.json")
    modes = [m["id"] for m in catalogue["failure_modes"]]
    assert len(modes) == len(set(modes)) and all(re.fullmatch(r"F-\d{2}", m) for m in modes)
    in_batteries = [m for b in catalogue["batteries"] for m in b["failure_modes"]]
    assert sorted(in_batteries) == sorted(modes), "each failure mode sits in exactly one battery"
    assert all(b["parallel"] for b in catalogue["batteries"])


def test_every_failure_mode_has_a_source_with_an_address_a_test_and_an_oracle():
    for mode in load("catalogue.json")["failure_modes"]:
        assert mode["sources"], mode["id"]
        for source in mode["sources"]:
            assert source["url"].startswith("https://") and source["title"], mode["id"]
            assert source["kind"] in {"government", "independent", "press", "owner", "vendor"}, mode["id"]
        assert mode["test"] and mode["oracle"] and mode["how_checked"], mode["id"]
        assert set(mode["how_checked"]) <= {"pytest", "lab", "browser", "manual"}, mode["id"]


def test_every_existing_test_the_catalogue_names_exists():
    for mode in load("catalogue.json")["failure_modes"]:
        for ref in mode["existing_tests"]:
            path, _, name = ref.partition("::")
            assert (ROOT / path).exists(), f"{mode['id']}: {path}"
            if name:
                assert f"def {name}(" in (ROOT / path).read_text("utf-8"), f"{mode['id']}: {ref}"


def test_citation_cases_name_laws_in_the_pinned_list_of_current_laws_unless_they_say_otherwise():
    laws = json.loads((ROOT / "core/connectors/public_services/public_services/reference/no_current_laws.json").read_text("utf-8"))["laws"]
    cases = load("citation_cases.json")["cases"]
    assert len({c["id"] for c in cases}) == len(cases)
    for case in cases:
        expect = case["expect"]
        if expect["status"] == "resolved":
            assert expect["document"] in laws, case["id"]
        if expect["status"] == "not_in_current_laws":
            assert expect["document"] not in laws, case["id"]
        if expect["status"] == "ambiguous_name":
            assert expect["document"] is None and len(expect["candidates"]) > 1 and all(c in laws for c in expect["candidates"]), case["id"]


def test_every_citation_that_resolves_today_still_does():
    fixture = load("citation_cases.json")
    by_id = {c["id"]: c for c in fixture["cases"]}
    broken = [i for i in fixture["passes_today"] if not runner.citation_outcome(by_id[i])["passes"]]
    assert broken == []


def test_every_sentence_form_the_duty_reader_gets_right_today_it_still_does():
    fixture = load("duty_constructions.json")
    by_id = {c["id"]: c for c in fixture["cases"]}
    assert {c["kommune_duty"] for c in fixture["cases"]} == {"yes", "no"}
    broken = [i for i in fixture["right_today"] if not runner.construction_outcome(by_id[i])["right"]]
    assert broken == []


def test_the_duty_reader_misses_only_the_passive_that_names_nobody():
    record = runner.run_constructions()
    assert record["missed"] == ["passive"] and record["false_marks"] == []


def test_the_citation_run_counts_passes_and_lists_what_fails():
    record = runner.run_citations()
    fixture = load("citation_cases.json")
    assert record["cases"] == len(fixture["cases"]) and record["pass"] >= len(fixture["passes_today"])
    assert record["pass"] + len(record["failing"]) == record["cases"]
    assert record["review_status"] == "unreviewed"


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def law(id_, **fields):
    return node("law", f"law:{id_}", title=f"Lov {id_}", dokid=f"NL/lov/{id_}", **fields)


def section(law_id, n, text):
    sid = f"section:{law_id}:p{n}"
    return [node("section", sid, law_id=f"law:{law_id}", number=str(n), title=f"§ {n}", status="in_force"),
            node("paragraph", f"p:{law_id}:{n}", section_id=sid, ordinal=1, kind="ledd", text=text)]


GRAPH = [
    law("2001-01-01-1", valid_from="2001-07-01"),
    law("2025-06-20-81", valid_from=None, date_in_force_raw="Kongen bestemmer"),
    law("2030-01-01-1", valid_from="2030-01-01"),
    *section("2001-01-01-1", 1, "Kommunen skal sørge for et tilbud."),
    *section("2001-01-01-1", 2, "Skoleeier skal ha et forsvarlig system."),
    *section("2001-01-01-1", 3, "Det skal utarbeides en plan for tilbudet i kommunen."),
    *section("2001-01-01-1", 4, "Kommunen kan gi forskrift om gebyr."),
    *section("2001-01-01-1", 5, "Forordning (EU) 2016/679 gjelder som lov, jf. EØS-avtalen."),
    *section("2001-01-01-1", 6, "Kommunestyret skal selv vedta planen."),
    *section("2025-06-20-81", 1, "Kommunen skal gi veiledning."),
    *section("2030-01-01-1", 1, "Loven gjelder fra 2030."),
]


def test_not_in_force_lists_laws_without_a_past_in_force_date_and_their_duty_candidates():
    record = runner.run_not_in_force(GRAPH, "2026-12-21")
    rows = {r["law"]: r for r in record["laws"]}
    assert set(rows) == {"law:2025-06-20-81", "law:2030-01-01-1"}
    assert rows["law:2025-06-20-81"]["duty_candidates"] == 1 and rows["law:2025-06-20-81"]["why"].startswith("no single")
    assert rows["law:2030-01-01-1"]["why"] == "in force later"
    assert record["of_them_with_duty_candidates"] == 1 and record["duty_candidates_in_them"] == 1


def test_duty_misses_sorts_unmarked_sections_by_the_form_that_hid_them():
    record = runner.run_duty_misses(GRAPH)
    forms = record["unmarked_by_form"]
    assert forms["kommune_body_as_subject"] == 1 and forms["passive_duty"] == 1 and forms["power_kan"] == 1
    # p1 names the kommune, p6 its council: both are marked, so neither is a miss
    assert not {"section:2001-01-01-1:p1", "section:2001-01-01-1:p6"} & {s for ids in record["sample_to_read_by_hand"].values() for s in ids}
    assert record["review_status"] == "unreviewed"


def test_eea_refs_finds_sections_that_name_eea_law():
    record = runner.run_eea_refs(GRAPH)
    assert record["sections_naming_eea_law"] == 1 and record["sample_to_open_on_the_portal"] == ["section:2001-01-01-1:p5"]


def test_the_command_writes_one_file_per_battery(tmp_path):
    graph = tmp_path / "graph.json"
    graph.write_text(json.dumps({"nodes": GRAPH, "edges": []}), "utf-8")
    assert runner.main(["citations", "--out", str(tmp_path)]) == 0
    assert runner.main(["constructions", "--out", str(tmp_path)]) == 0
    assert runner.main(["not-in-force", str(graph), "--as-of", "2026-12-21", "--out", str(tmp_path)]) == 0
    assert runner.main(["duty-misses", str(graph), "--out", str(tmp_path)]) == 0
    assert runner.main(["eea-refs", str(graph), "--out", str(tmp_path)]) == 0
    written = sorted(p.name for p in tmp_path.glob("failure_battery_*.json"))
    assert written == ["failure_battery_citations.json", "failure_battery_constructions.json", "failure_battery_duty_misses.json",
                       "failure_battery_eea_refs.json", "failure_battery_not_in_force.json"]
