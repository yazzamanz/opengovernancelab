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


def relabel(folder: Path, version: int, of: int | None = None) -> None:
    """Stand-in for a new reading, written as ``version``'s files: one answer in each reader's file is another than in ``of``'s."""
    old, new = counts.files_of(of or version), counts.files_of(version)
    sample = read(folder / old.sample)
    write(folder / new.sample, sample)
    section = sample["unmarked" if "unmarked" in sample else "unmarked_2"][0]
    for reader in counts.READERS:
        labels = read(folder / old.labels[reader])
        labels[section] = {"duty": "yes", "kind": "other"} if labels[section]["duty"] == "no" else {"duty": "no", "kind": None}
        write(folder / new.labels[reader], labels)


# --- the hard check -------------------------------------------------------------------------------------------

def test_every_reader_has_a_labelled_count_made_for_its_version():
    """Fails when a METHOD_VERSION changes and no count on new labels comes with it. See core/ontology/lab/labelled_counts.py."""
    assert counts.problems() == []


def test_the_readers_are_found_in_the_code_and_the_first_counts_are_kept():
    found = counts.declared_readers()
    assert found[duties.METHOD] == duties.METHOD_VERSION and found[rights.METHOD] == rights.METHOD_VERSION
    first = {m: read(LAB / f / "counts.json")["counts"][0] for m, f in ((DUTY, "duty_pattern_test"), (RIGHT, "right_pattern_test"))}
    assert {e["method_version"] for e in first.values()} == {1}   # kept, so that old labels cannot stand in for new ones
    assert first[RIGHT]["rests_on"] == {}   # it keeps version 1's rule of the duty reader (issue #254)


def test_what_the_api_says_of_regulations_is_their_own_newest_count():
    from ogl_ontology.duties import regulations
    from ogl_publish import api
    from ogl_publish.steps import duties as step
    newest = counts.counts_in(LAB / "duty_regulation_test/counts.json")[-1]
    assert step.MEASURED["forskrift"] == (regulations.METHOD, newest["method_version"]) and newest["rests_on"] == {DUTY: duties.METHOD_VERSION}
    assert api.SUGGESTED_IN_REGULATIONS["method"] == f"{regulations.METHOD}, version {newest['method_version']}"
    marked, unmarked = ([newest["figures"][reader][group]["yes"] for reader in counts.READERS] for group in ("marked", "unmarked"))
    assert all(f["drawn"] == 80 for groups in newest["figures"].values() for f in groups.values())
    for text, joined in ((api.DUTIES_MEASURED_IN_REGULATIONS, " and "), (api.NORWEGIAN[api.DUTIES_MEASURED_IN_REGULATIONS], " og ")):
        assert joined.join(map(str, marked)) in text and joined.join(map(str, unmarked)) in text


def test_what_the_api_says_of_the_kinds_of_duty_is_their_newest_count():
    from ogl_ontology.duties import kinds, regulations
    from ogl_publish import api
    from ogl_publish.steps import duties as step
    newest = read(LAB / "duty_kind_test/counts.json")["counts"][-1]
    assert step.KINDS_MEASURED_VERSION == kinds.METHOD_VERSION == newest["method_version"]
    assert newest["rests_on"] == {DUTY: duties.METHOD_VERSION, regulations.METHOD: regulations.METHOD_VERSION}
    builder, second = (newest["figures"][reader] for reader in counts.READERS)
    assert api.DUTY_KINDS_TESTED == {k: (builder[k]["yes"], second[k]["yes"], builder[k]["drawn"]) for k in (*kinds.KINDS, kinds.UNKNOWN)}
    pool = {k: newest["pool"][k] for k in kinds.KINDS}
    for figures in (builder, second):   # each kind weighs as many sentences as the rules gave it
        assert 0.65 < sum(pool[k] * figures[k]["yes"] / figures[k]["drawn"] for k in pool) / sum(pool.values()) < 0.75


def test_a_label_of_another_kind_than_the_rules_gave_is_not_counted_as_right():
    question = counts.QUESTIONS["kind_of_duty_by_words"]
    assert question.holds("plan", {"kind": "plan"}) and not question.holds("plan", {"kind": "task"})


def test_the_outside_counts_the_api_names_are_those_typed_from_the_reports():
    from ogl_publish import api
    outside = {c["id"]: c["value"] for c in read(LAB / "report_requirements/external_counts.json")["counts"]}
    assert (outside["C-01"], outside["C-02"], outside["C-03"], outside["C-04"]) == (420, 564, 450, 550)
    named = [c for rows in api.DUTY_OUTSIDE_COUNTS.values() for c in rows]
    assert {c["id"]: c["value"] for c in named} == {k: outside[k] for k in ("C-01", "C-02", "C-03", "C-04")} and all(c["unit"] == "tasks" for c in named)
    assert all("420" in t and "564" in t and "450" in t and "550" in t for t in (api.DUTIES_COMPARED, api.NORWEGIAN[api.DUTIES_COMPARED]))


def test_what_the_api_says_was_measured_is_the_newest_count():
    from ogl_publish import api
    from ogl_publish.steps import duties as step
    newest = counts.counts_in(LAB / "duty_pattern_test/counts.json")[-1]
    builder, second = (newest["figures"][reader] for reader in counts.READERS)
    assert (step.MEASURED_METHOD, step.MEASURED_VERSION) == (DUTY, newest["method_version"])
    assert api.SUGGESTED["method"] == f"{DUTY}, version {newest['method_version']}"
    said = api.DUTIES_MEASURED
    low, high = sorted(f["newly_marked"]["yes"] for f in (builder, second))
    assert f"all the {newest['pool']['newly_marked']} that only the second version marks, where {low} and {high} do" in said
    low, high = sorted(f["unmarked_2"]["yes"] for f in (builder, second))
    assert f"Of {second['unmarked_2']['drawn']} drawn sections" in said and f"{low} and {high} put a duty on one all the same" in said
    first = counts.counts_in(LAB / "duty_pattern_test/counts.json")[0]
    assert f"{first['figures']['second_reader']['marked']['drawn']} sections drawn from the {first['pool']['marked']} the first version" in said


# --- the name of whoever read second (issue #234) ------------------------------------------------------------

def test_a_count_does_not_call_the_second_reader_qa(lab: Path):
    folder = lab / "duty_pattern_test"
    relabel(folder, 3, of=2)
    assert counts.record(folder, DUTY, 3, {}, "2026-12-22") == []
    for entry in read(folder / "counts.json")["counts"]:
        assert set(entry["labels"]) == set(entry["figures"]) == {"builder", "second_reader"}
    # Every count file of the lab: only the two that QA read may say so. The others were read by another AI session.
    named = {path.parent.name for path in LAB.glob("*/counts.json") if '"qa"' in path.read_text("utf-8")}
    assert named == {"duty_pattern_test", "right_pattern_test"}


def test_an_older_file_that_says_qa_is_read_as_it_stands(lab: Path):
    path = lab / "duty_pattern_test/counts.json"
    data = read(path)
    for entry in data["counts"]:
        for part in ("labels", "figures"):
            entry[part] = {"qa" if reader == "second_reader" else reader: value for reader, value in entry[part].items()}
    write(path, data)
    before = path.read_bytes()
    assert counts.problems({DUTY: 2, RIGHT: 1}, lab) == [] and path.read_bytes() == before
    assert [set(e["figures"]) for e in counts.counts_in(path)] == [{"builder", "second_reader"}] * 2
    data["counts"][0]["figures"]["second_reader"] = data["counts"][0]["figures"]["qa"]
    write(path, data)
    with pytest.raises(ValueError, match="both its old and its new name"):
        counts.counts_in(path)


# --- that the check fails when it should ----------------------------------------------------------------------

def test_a_new_version_without_a_new_count_fails(lab: Path):
    assert counts.problems({DUTY: 2, RIGHT: 1}, lab) == []
    (only,) = counts.problems({DUTY: 2, RIGHT: 2}, lab)
    assert "is version 2 and the newest labelled count is for version 1" in only


def test_a_new_duty_reader_asks_for_its_own_count_and_not_for_the_rights_readers(lab: Path):
    (only,) = counts.problems({DUTY: 3, RIGHT: 1}, lab)
    assert only.startswith(DUTY) and "newest labelled count is for version 2" in only


def test_a_reader_that_does_rest_on_anothers_version_needs_a_new_count(lab: Path):
    path = lab / "right_pattern_test/counts.json"
    data = read(path)
    data["counts"][0]["rests_on"] = {DUTY: 1}
    write(path, data)
    (only,) = counts.problems({DUTY: 2, RIGHT: 1}, lab)
    assert only.startswith(RIGHT) and "uses it" in only


def test_old_labels_do_not_pass_as_a_count_for_a_new_version(lab: Path):
    folder = lab / "duty_pattern_test"
    before = (folder / "counts.json").read_bytes()
    (none,) = counts.record(folder, DUTY, 3, {}, "2026-12-22")
    assert "version 3 has no sample_3.json" in none
    old, new = counts.files_of(2), counts.files_of(3)
    shutil.copy(folder / old.sample, folder / new.sample)
    for reader in counts.READERS:                                           # the same answers, laid out anew
        write(folder / new.labels[reader], dict(reversed(read(folder / old.labels[reader]).items())))
    wrong = counts.record(folder, DUTY, 3, {}, "2026-12-22")
    assert len(wrong) == 2 and all("those of an earlier version" in w for w in wrong)
    assert (folder / "counts.json").read_bytes() == before                  # nothing is written
    data = read(folder / "counts.json")                                     # nor does an entry written by hand pass
    write(folder / "counts.json", {**data, "counts": [*data["counts"], {**data["counts"][-1], "method_version": 3}]})
    assert any("those of an earlier version" in w for w in counts.problems({DUTY: 3, RIGHT: 1}, lab))


def test_new_labels_for_a_new_version_pass_and_the_old_counts_are_kept(lab: Path):
    folder = lab / "duty_pattern_test"
    relabel(folder, 3, of=2)
    assert counts.record(folder, DUTY, 3, {}, "2026-12-22") == []
    assert [e["method_version"] for e in read(folder / "counts.json")["counts"]] == [1, 2, 3]
    assert counts.problems({DUTY: 3, RIGHT: 1}, lab) == []


@pytest.mark.parametrize("version", [1, 2])
def test_labels_or_figures_changed_after_the_count_fail_for_every_version(lab: Path, version: int):
    folder = lab / "duty_pattern_test"
    data = read(folder / "counts.json")
    group = next(iter(data["counts"][version - 1]["figures"]["qa"].values()))
    group["yes"] -= 1
    write(folder / "counts.json", data)
    (only,) = counts.problems({DUTY: 2, RIGHT: 1}, lab)
    assert f"version {version} say (figures)" in only
    shutil.copy(LAB / "duty_pattern_test/counts.json", folder / "counts.json")
    relabel(folder, version)
    (only,) = counts.problems({DUTY: 2, RIGHT: 1}, lab)
    assert f"version {version} say" in only and "labels" in only


def test_a_section_without_a_label_fails(lab: Path):
    folder = lab / "right_pattern_test"
    labels = read(folder / "labels.json")
    del labels[read(folder / "sample.json")["neither"][0]]
    write(folder / "labels.json", labels)
    assert counts.record(folder, RIGHT, 1, {}, "2026-12-19") == [f"{RIGHT}: a drawn section of version 1 has no label"]


def test_a_reader_with_a_version_and_no_count_fails(tmp_path: Path, lab: Path):
    code = tmp_path / "code"
    code.mkdir()
    (code / "reader.py").write_text('METHOD = "words_of_a_power"\nMETHOD_VERSION = 1\n', "utf-8")
    (code / "user.py").write_text("from reader import METHOD_VERSION\nprint(METHOD_VERSION)\n", "utf-8")
    found = counts.declared_readers(code)
    assert found == {"words_of_a_power": 1}
    assert counts.problems({DUTY: 2, RIGHT: 1, **found}, lab) == ["words_of_a_power: the reader states a METHOD_VERSION and has no counts.json"]
    (code / "twin.py").write_text('METHOD = "words_of_a_power"\nMETHOD_VERSION = 2\n', "utf-8")
    with pytest.raises(ValueError, match="two modules"):
        counts.declared_readers(code)
