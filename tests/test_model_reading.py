"""The count of how well AI models read law gives the figures the lab note states."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "core/ontology/lab"))
from run_model_reading_test import WORD_RULES, count, load, share  # noqa: E402


def test_every_row_has_an_answer_from_every_model_and_is_unreviewed():
    duties, matches = load()
    models = set(duties["generated_by"]["models"])
    assert duties["review_status"] == matches["review_status"] == "unreviewed"
    assert len({r["section"] for r in duties["sections"]}) == 500 and len(matches["points"]) == 60
    assert all(set(r["answers"]) == models for r in duties["sections"] + matches["points"])


def test_where_all_models_agree_the_key_is_their_answer():
    for row in load()[0]["sections"]:
        said = set(row["answers"].values())
        assert (row["settled_by"] == "all_agree") == (len(said) == 1)
        assert row["key"] in said


def test_the_figures_are_those_of_the_note():
    result = count(*load())
    found = {reader: figures["duties_found"]["n"] for reader, figures in result["all"].items()}
    assert found == {"claude-fable-5-2": 178, "claude-opus-5-6": 176, "claude-sonnet-5-6": 174, "claude-haiku-5-5": 163, WORD_RULES: 94}
    assert [figures["wrong"] for figures in result["all"].values()] == [5, 7, 15, 31, 92]
    assert [figures["wrong"] for figures in result["without_borderline"].values()] == [0, 0, 1, 6, 54]
    assert [v["n"] for v in result["matching_first_answer"].values()] == [45, 46, 48, 48]
    assert result["all_models_agree_against_the_checklist"] == 9
    assert result["settled_after_disagreement"] == {"named": 39, "all": 45}


def test_the_spot_check_is_recorded_on_agreed_rows_only():
    duties, _ = load()
    checked = [r for r in duties["sections"] if "spot_check" in r]
    assert all(r["settled_by"] == "all_agree" for r in checked) and duties["spot_check"]["by"]
    assert count(*load())["spot_check"] == {"holds": 42, "arguable": 1}
    ruled = [r for r in duties["sections"] if r["group"].endswith("_marked") and r["settled_by"] == "all_agree" and r["key"] == "no"]
    assert len(ruled) == 6 and all("spot_check" in r for r in ruled)


def test_every_checklist_basis_is_among_the_candidates():
    matches = load()[1]
    assert len(matches["candidate_sections"]) == 200
    assert all(set(p["key"]) <= set(matches["candidate_sections"]) for p in matches["points"])


def test_a_share_of_nothing_has_no_figure():
    assert share(0, 0)["share"] is None
