"""The check of the duty lists against a delegation register gives counts only (issue #594)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "core" / "ontology" / "lab"
sys.path.insert(0, str(LAB))

import run_delegation_register_check as check  # noqa: E402


def _section(title: str, note: str, shown: bool = True) -> dict:
    return {"title": title, "note": f"<p>{note}</p>", "showForMunicipality": shown, "children": []}


def test_a_section_is_counted_once_by_where_it_stands():
    law = {"title": "Lov", "url": "https://lovdata.no/lov/2001-01-01-1", "children": [{"title": "Kapittel 1", "children": [
        _section("§ 1-1 Navn", "Gir en plikt."), _section("§ 1-2 a Navn", "Gir en plikt."), _section("§ 1-3 Navn", "Gir en plikt."),
        _section("§ 1-4 Navn", "Gir en plikt."), _section("§ 1-5 Navn", "Gir myndighet."), _section("§ 1-6 Navn", "Gir en plikt.", shown=False)]}]}
    sections = {("2001-01-01-1", n): [f"s{n}"] for n in ("1-1", "1-2a", "1-3", "1-5")}
    assert check.compare([law], sections, {"s1-1", "s1-5"}, {"s1-2a"}) == {
        "laws: duty": {"never_read": 1, "not_in_build": 1, "on_a_list": 1, "read_and_left_out": 1}, "laws: power": {"on_a_list": 1}}


def test_the_stored_result_adds_up_and_holds_counts_only():
    result = json.loads((LAB / "delegation_register_test" / "result.json").read_text("utf-8"))
    assert result["review_status"] == "unreviewed" and "section:" not in json.dumps(result)
    for kind in ("laws", "regulations"):
        c = result[kind]
        assert c["notes_say_duty"] == c["on_a_list"] + c["read_and_left_out"]["sections"] + c["never_read"]["sections"] + c["not_in_build"]
        for group in (c["read_and_left_out"], c["never_read"]):
            assert group["sections"] == group["duty"] + group["borderline_duty"] + group["no_duty"]


def test_what_the_api_says_is_what_the_counts_say():
    from ogl_publish import api

    counts = json.loads((LAB / "delegation_register_test" / "result.json").read_text("utf-8"))
    share = {}
    for kind in ("laws", "regulations"):
        c = counts[kind]
        missed = sum(c[g][d] for g in ("read_and_left_out", "never_read") for d in ("duty", "borderline_duty"))
        share[kind] = int(100 * c["on_a_list"] / (c["on_a_list"] + missed) + 0.5)
    laws = counts["laws"]
    whole = laws["on_a_list"] + sum(laws[g][d] for g in ("read_and_left_out", "never_read") for d in ("duty", "borderline_duty"))
    after = int(100 * (laws["on_a_list"] + counts["real_misses_in_laws_found_in_the_first_batch_of_issue_606"]) / whole + 0.5)
    said = api.MORE_DUTIES_MEASURED
    assert f"had about {share['laws']} per cent" in said and f"about {share['regulations']} per cent in the six" in said and f"became about {after} per cent" in said
    norwegian = api.NORWEGIAN[said]
    assert f"omtrent {share['laws']} prosent" in norwegian and f"omtrent {share['regulations']} prosent i de seks" in norwegian and f"ble andelen i lov omtrent {after} prosent" in norwegian
