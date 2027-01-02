"""A draft that AI changed after it was written says so (issue #1491): the day is in the row and in the mark."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from ogl_ontology.services import build_basis as bases
from ogl_publish import buildbasis
from ogl_publish.decisionsheet import form_faults
from ogl_publish.modeltext import marking_faults
from ogl_publish.steps import labcases
from test_decision_sheet import build_with as build_sheets, sheet
from test_kommune_brief import with_briefs
from test_publish import BUILD_BASIS
from test_service_ideas import KIND, idea

DRAFTS = [json.loads(line) for line in (Path(__file__).resolve().parents[1] / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]
MADE = {"written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}}


@pytest.mark.parametrize("day", ["the day it was written", "2026-12-01", "i går", None])
def test_a_change_comes_after_the_text(day):
    for line, faults in ((idea(), marking_faults), (sheet(), lambda s: form_faults(s)[0][1].split(", "))):
        assert "edited_on" in faults({**line, "edited_on": line["written_on"] if day == "the day it was written" else day})


def test_the_mark_says_the_day_the_text_was_changed(tmp_path: Path):
    (row,) = with_briefs(tmp_path, idea(edited_on="2026-12-26")).rows(KIND)
    assert row["edited_on"] == "2026-12-26" and row["mark"] == "Forslag fra KI (Prøvemodell 1, 24.12.2026), endret av KI 26.12.2026. Ikke validert."
    assert labcases.mark({**MADE, "edited_on": "2026-12-26"}) == "Skrevet av KI (Prøvemodell 1, 24.12.2026), endret av KI 26.12.2026. Ikke validert."


def test_a_decision_sheet_says_it_too(tmp_path: Path):
    (row,) = build_sheets(tmp_path, sheet(edited_on="2026-12-26")).rows("decision_sheet")
    assert row["edited_on"] == "2026-12-26" and "endret av KI 26.12.2026. Ikke validert." in row["mark"]


def test_one_changed_line_marks_the_whole_build_basis():
    lines = copy.deepcopy(bases.basis_lines(BUILD_BASIS))
    lines[3]["edited_on"] = "2099-01-02"
    (basis,) = bases.bases_of(lines).values()
    assert basis["edited_on"] == "2099-01-02" and "endret av KI 2.1.2099" in buildbasis._wrote([basis])
    assert bases.bases_of(bases.basis_lines(basis)) == {basis["service_type"]: basis}
    lines[3]["edited_on"] = lines[3]["written_on"]
    with pytest.raises(ValueError, match="after the basis was written"):
        bases.bases_of(lines)


def test_every_row_reworded_for_rule_5_in_these_files_says_when():
    changed = {d["id"] for d in DRAFTS if d.get("edited_on") == "2027-01-02"}
    assert {"build-basis-plass-i-sykehjem-terms", "lab-case-ferdige-boenheter", "omsorg-2040-4032", "service-idea-klart-sprak", "topic-ask-helsestasjon-low"} <= changed
    assert {f"topic-way-skole-anew-{part}" for part in ("what", "for", "against")} <= changed
