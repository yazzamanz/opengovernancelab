"""A reader's METHOD_VERSION change must come with a new labelled count (issue #259, F-03). No packs, no network."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from ogl_ontology import duties
from ogl_ontology.duties import rights

ROOT = Path(__file__).parents[1]
LAB = ROOT / "core/ontology/lab"
DUTY, RIGHT = "subject_beside_duty_verb", "words_of_a_right"

_spec = importlib.util.spec_from_file_location("labelled_counts", LAB / "labelled_counts.py")
counts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(counts)


@pytest.fixture
def lab(tmp_path: Path) -> Path:
    for name in ("duty_pattern_test", "right_pattern_test"):
        shutil.copytree(LAB / name, tmp_path / name)
    return tmp_path


def read(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")


def relabel(folder: Path) -> None:
    """Stand-in for a new reading: one answer in each reader's file is another than before."""
    for name in counts.LABELS.values():
        labels = read(folder / name)
        section = read(folder / "sample.json")["unmarked"][0]
        labels[section] = {"duty": "yes", "kind": "other"} if labels[section]["duty"] == "no" else {"duty": "no", "kind": None}
        write(folder / name, labels)


# --- the hard check -------------------------------------------------------------------------------------------

def test_every_reader_has_a_labelled_count_made_for_its_version():
    """Fails when a METHOD_VERSION changes and no count on new labels comes with it. See core/ontology/lab/labelled_counts.py."""
    assert counts.problems() == []


def test_the_readers_are_found_in_the_code_and_the_first_counts_are_kept():
    found = counts.declared_readers()
    assert found[duties.METHOD] == duties.METHOD_VERSION and found[rights.METHOD] == rights.METHOD_VERSION
    first = {m: read(LAB / f / "counts.json")["counts"][0] for m, f in ((DUTY, "duty_pattern_test"), (RIGHT, "right_pattern_test"))}
    assert {e["method_version"] for e in first.values()} == {1}   # kept, so that old labels cannot stand in for new ones
    assert first[RIGHT]["rests_on"] == {DUTY: 1}


def test_what_the_api_says_was_measured_is_the_newest_count():
    from ogl_publish import api
    from ogl_publish.steps import duties as step
    newest = read(LAB / "duty_pattern_test/counts.json")["counts"][-1]
    builder, qa = newest["figures"]["builder"], newest["figures"]["qa"]
    assert (step.MEASURED_METHOD, step.MEASURED_VERSION) == (DUTY, newest["method_version"])
    assert api.SUGGESTED["method"] == f"{DUTY}, version {newest['method_version']}"
    low, high = sorted(f["marked"]["yes"] for f in (builder, qa))
    assert f"of {qa['marked']['drawn']} marked sections, {low} and {high} put a duty" in api.DUTIES_MEASURED
    low, high = sorted(f["unmarked"]["yes"] for f in (builder, qa))
    assert f"Of {qa['unmarked']['drawn']} drawn sections" in api.DUTIES_MEASURED and f"{low} and {high} put a duty on one all the same" in api.DUTIES_MEASURED


# --- that the check fails when it should ----------------------------------------------------------------------

def test_a_new_version_without_a_new_count_fails(lab: Path):
    assert counts.problems({DUTY: 1, RIGHT: 1}, lab) == []
    (only,) = counts.problems({DUTY: 1, RIGHT: 2}, lab)
    assert "is version 2 and the newest labelled count is for version 1" in only


def test_a_new_duty_reader_also_asks_for_a_new_count_of_the_rights_reader_that_uses_it(lab: Path):
    wrong = counts.problems({DUTY: 2, RIGHT: 1}, lab)
    assert len(wrong) == 2 and any(w.startswith(RIGHT) and "uses it" in w for w in wrong)


def test_old_labels_do_not_pass_as_a_count_for_a_new_version(lab: Path):
    folder = lab / "duty_pattern_test"
    before = (folder / "counts.json").read_bytes()
    wrong = counts.record(folder, DUTY, 2, {}, "2026-12-21")
    assert len(wrong) == 2 and all("those of an earlier version" in w for w in wrong)
    assert (folder / "counts.json").read_bytes() == before                  # nothing is written
    data = read(folder / "counts.json")                                     # nor when the entry is written by hand
    write(folder / "counts.json", {**data, "counts": [*data["counts"], {**data["counts"][0], "method_version": 2}]})
    assert any("those of an earlier version" in w for w in counts.problems({DUTY: 2, RIGHT: 1}, lab))
    labels = read(folder / "labels.json")                                   # nor when the file is only laid out anew
    write(folder / "labels.json", dict(reversed(labels.items())))
    assert any("the qa labels" in w for w in counts.record(folder, DUTY, 2, {}, "2026-12-21"))


def test_new_labels_for_a_new_version_pass_and_the_old_count_is_kept(lab: Path):
    folder = lab / "duty_pattern_test"
    relabel(folder)
    assert counts.record(folder, DUTY, 2, {}, "2026-12-21") == []
    assert [e["method_version"] for e in read(folder / "counts.json")["counts"]] == [1, 2]
    assert [w for w in counts.problems({DUTY: 2, RIGHT: 1}, lab) if w.startswith(DUTY)] == []


def test_labels_or_figures_changed_after_the_count_fail(lab: Path):
    folder = lab / "duty_pattern_test"
    data = read(folder / "counts.json")
    data["counts"][0]["figures"]["qa"]["marked"]["yes"] = 80
    write(folder / "counts.json", data)
    (only,) = counts.problems({DUTY: 1, RIGHT: 1}, lab)
    assert "(figures)" in only
    shutil.copy(LAB / "duty_pattern_test/counts.json", folder / "counts.json")
    relabel(folder)
    assert "labels" in counts.problems({DUTY: 1, RIGHT: 1}, lab)[0]


def test_a_section_without_a_label_fails(lab: Path):
    folder = lab / "right_pattern_test"
    labels = read(folder / "labels.json")
    del labels[read(folder / "sample.json")["neither"][0]]
    write(folder / "labels.json", labels)
    assert counts.record(folder, RIGHT, 1, {DUTY: 1}, "2026-12-19") == [f"{RIGHT}: a drawn section has no label"]


def test_a_reader_with_a_version_and_no_count_fails(tmp_path: Path, lab: Path):
    code = tmp_path / "code"
    code.mkdir()
    (code / "reader.py").write_text('METHOD = "words_of_a_power"\nMETHOD_VERSION = 1\n', "utf-8")
    (code / "user.py").write_text("from reader import METHOD_VERSION\nprint(METHOD_VERSION)\n", "utf-8")
    found = counts.declared_readers(code)
    assert found == {"words_of_a_power": 1}
    assert counts.problems({DUTY: 1, RIGHT: 1, **found}, lab) == ["words_of_a_power: the reader states a METHOD_VERSION and has no counts.json"]
    (code / "twin.py").write_text('METHOD = "words_of_a_power"\nMETHOD_VERSION = 2\n', "utf-8")
    with pytest.raises(ValueError, match="two modules"):
        counts.declared_readers(code)
