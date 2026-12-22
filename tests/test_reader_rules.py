"""A reader's rules cannot change while its METHOD_VERSION stays (issue #289, F-03). No packs, no network."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "core/ontology/lab"))
import labelled_counts  # noqa: E402
import reader_rules  # noqa: E402

DUTIES = "ontology/ogl_ontology/duties/__init__.py"
RIGHTS = "ontology/ogl_ontology/duties/rights.py"
REGULATIONS = "ontology/ogl_ontology/duties/regulations.py"
PARSER = "agents/law_graph_agent/law_graph_agent/parser.py"
EU = "publish/ogl_publish/steps/euacts.py"
DATES = "ontology/ogl_ontology/lawchain/consultation_dates.py"
IN_REGULATIONS = "subject_beside_duty_verb_in_regulations"
DUTY, RIGHT, HJEMMEL, EU_RULE, DATE_METHOD = (
    "subject_beside_duty_verb", "words_of_a_right", "hjemmel_i_in_text", "eu_act_by_place_of_link", "consultation_by_date")
REPORTING = "reporting_words_in_a_kommune_duty"
DUTY_KIND = "kind_of_duty_by_words"
SUPERVISION = "state_body_beside_supervision_or_sanction"


@pytest.fixture
def core(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the packages the readers are in, with rules recorded from the copy itself, so that a test can change it."""
    copy = tmp_path / "core"
    for package in ("ontology/ogl_ontology", "agents/law_graph_agent/law_graph_agent", "publish/ogl_publish"):
        shutil.copytree(ROOT / "core" / package, copy / package, ignore=lambda folder, names: [
            n for n in names if not n.endswith(".py") and not (Path(folder) / n).is_dir()])
    monkeypatch.setattr(reader_rules, "CORE", copy)
    pins = json.loads(reader_rules.PINS.read_text("utf-8"))
    for method, (version, path) in labelled_counts.stated_readers(copy).items():
        entry = pins["readers"][method]
        entry["versions"] = [{"method_version": version, "rules": reader_rules.checksum(path, entry["rules_start_at"])}]
    (tmp_path / "pins.json").write_text(json.dumps(pins), "utf-8")
    return copy


def change(core: Path, file: str, old: str, new: str) -> None:
    text = (core / file).read_text("utf-8")
    assert text.count(old) == 1, f"{old!r} stands {text.count(old)} times in {file}"
    (core / file).write_text(text.replace(old, new), "utf-8")


def problems(core: Path) -> list[str]:
    return reader_rules.problems(labelled_counts.stated_readers(core), core.parent / "pins.json")


def record(core: Path, method: str, same_answers: str | None = None) -> str | None:
    return reader_rules.record(method, same_answers, labelled_counts.stated_readers(core), core.parent / "pins.json")


# --- the hard check -------------------------------------------------------------------------------------------

def test_no_reader_has_other_rules_than_those_recorded_for_its_version():
    """Fails when a reader's rules change and its METHOD_VERSION does not. See core/ontology/lab/reader_rules.py."""
    assert reader_rules.problems() == []


def test_the_readers_that_had_no_version_have_one():
    assert set(labelled_counts.declared_readers()) >= {DUTY, RIGHT, HJEMMEL, EU_RULE, DATE_METHOD}


def test_what_the_api_says_of_the_eu_rule_names_the_version_measured_and_the_one_in_use():
    from ogl_publish import api
    from ogl_publish.steps import euacts
    in_use = euacts.METHOD_VERSION
    assert "(version 1). Of 100" in api.EU_MEASURED and f"that is version {in_use}, the one used here, and it has not been measured" in api.EU_MEASURED
    norwegian = next(text for name, text in vars(api).items() if isinstance(text, dict) and api.EU_MEASURED in text for text in [text[api.EU_MEASURED]])
    assert "(versjon 1)" in norwegian and f"det er versjon {in_use}, som brukes her, og den er ikke målt" in norwegian


# --- that the check fails when it should ----------------------------------------------------------------------

@pytest.mark.parametrize("file, old, new, readers", [
    (DUTIES, "har\\s+(?:ansvar|ansvaret|plikt)", "har\\s+(?:ansvar|plikt)", {DUTY, RIGHT, IN_REGULATIONS}),   # the other two use the duty reader
    (REGULATIONS, '!= "sf"', '== "stv"', {IN_REGULATIONS}),
    (RIGHTS, "MIN_DUTY_SECTIONS_IN_LAW = 3", "MIN_DUTY_SECTIONS_IN_LAW = 2", {RIGHT}),
    ("ontology/ogl_ontology/lawgraph/__init__.py", 'def collection_of(', 'def collection_of(extra=None, *, ', {DUTY, RIGHT, IN_REGULATIONS, SUPERVISION}),  # a rule in another module
    (PARSER, 'r"|overføring\\s+av\\s+"', 'r"|flytting\\s+av\\s+"', {HJEMMEL}),                          # a pattern
    (PARSER, "a_label[:48] in body", "a_label[:12] in body", {HJEMMEL}),                                 # inside the long function
    (PARSER, "if require_concrete and not concrete:", "if not concrete:", {HJEMMEL}),                   # a local function it uses
    (EU, r"\bmed\s+endring(?:er|ar)?\b", r"\bmed\s+endringer\b", {EU_RULE}),
    (EU, 'begin = layout.text.rfind("EØS-avtal"', 'begin = layout.text.find("EØS-avtal"', {EU_RULE}),
    (DATES, "SENT_SLACK_WITH_DEADLINE = 10", "SENT_SLACK_WITH_DEADLINE = 12", {DATE_METHOD}),
    ("ontology/ogl_ontology/supervision/__init__.py", "(?:finans|forbruker|forbrukar)tilsynet", "(?:finans|forbruker)tilsynet", {SUPERVISION}),
    ("ontology/ogl_ontology/reporting/__init__.py", "|matrikkelføre|innregistrere)", "|matrikkelføre)", {REPORTING}),
    ("ontology/ogl_ontology/duties/kinds.py", "samarbeide samordne", "samordne", {DUTY_KIND}),
])
def test_changed_rules_under_the_same_version_fail(core: Path, file: str, old: str, new: str, readers: set[str]):
    assert problems(core) == []
    change(core, file, old, new)
    wrong = problems(core)
    assert {w.split(":")[0] for w in wrong} == readers and all("the rules have changed" in w for w in wrong)


@pytest.mark.parametrize("file, old, new", [
    (DATES, "SENT_SLACK = 1\n", "# One day either way.\nSENT_SLACK = 1\n"),                              # a comment
    (DATES, '"""Every page the statements', '"""Each page the statements'),                             # a docstring
    (DATES, "def _days(a: str, b: str) -> int:", "def _days(a, b):"),                                    # type hints
    (PARSER, "if key in seen_opphever:", "if key.strip() in seen_opphever:"),                           # another reader in the same function
    (EU, "links_in_files = 0", "links_in_files = 0 + 0"),                                               # the build step around the rule
])
def test_what_is_not_a_rule_can_change(core: Path, file: str, old: str, new: str):
    change(core, file, old, new)
    assert problems(core) == []


def test_a_raised_version_passes_when_its_rules_are_recorded_and_the_old_ones_are_kept(core: Path):
    change(core, DATES, "STEM = 6", "STEM = 7")
    assert "Raise METHOD_VERSION" in record(core, DATE_METHOD)                                           # nothing is written over
    assert len(problems(core)) == 1
    change(core, DATES, "METHOD_VERSION = 1", "METHOD_VERSION = 2")
    assert "newest recorded rules are those of version 1" in problems(core)[0]
    assert record(core, DATE_METHOD) is None and problems(core) == []
    versions = json.loads((core.parent / "pins.json").read_text("utf-8"))["readers"][DATE_METHOD]["versions"]
    assert [v["method_version"] for v in versions] == [1, 2] and versions[0]["rules"] != versions[1]["rules"]
    change(core, DATES, "METHOD_VERSION = 2", "METHOD_VERSION = 1")
    assert "the reader says 1" in record(core, DATE_METHOD) and len(problems(core)) == 1


def test_a_rewrite_with_the_same_answers_is_recorded_only_with_a_word_on_how_it_was_checked(core: Path):
    text = (core / DATES).read_text("utf-8")
    (core / DATES).write_text(text.replace("_by_title", "_chosen_by_title"), "utf-8")
    assert len(problems(core)) == 1
    assert record(core, DATE_METHOD, "  ") is not None and len(problems(core)) == 1
    assert record(core, DATE_METHOD, "the same pages for all 70 propositions") is None and problems(core) == []
    assert "already recorded" in record(core, DATE_METHOD, "again")


def test_a_reader_whose_rules_are_not_recorded_fails(core: Path):
    (core / "ontology/ogl_ontology/powers.py").write_text('METHOD = "words_of_a_power"\nMETHOD_VERSION = 1\n', "utf-8")
    assert problems(core) == ["words_of_a_power: the reader has a version and its rules are not recorded in pins.json"]


def test_a_start_that_is_not_in_the_module_is_an_error_and_not_an_empty_checksum(core: Path):
    for start in ("no_such_rule", "_extract_structure_refs:no_such_name", "no_such_function:text_list"):
        with pytest.raises(ValueError, match="no_such"):
            reader_rules.checksum(core / PARSER, [start])


def test_a_module_can_state_more_than_one_reader(tmp_path: Path):
    (tmp_path / "two.py").write_text('METHOD = "a"\nMETHOD_VERSION = 1\nOTHER_METHOD = "b"\nOTHER_METHOD_VERSION = 4\n', "utf-8")
    assert labelled_counts.declared_readers(tmp_path) == {"a": 1, "b": 4}


def test_a_reader_without_a_count_is_named_with_the_reason_and_only_while_it_has_none(tmp_path: Path):
    readers = labelled_counts.declared_readers()
    assert set(labelled_counts.NO_COUNT) <= set(readers) and all(labelled_counts.NO_COUNT.values())
    folder = tmp_path / "hjemmel_test"
    shutil.copytree(ROOT / "core/ontology/lab/duty_pattern_test", folder)
    data = json.loads((folder / "counts.json").read_text("utf-8"))
    (folder / "counts.json").write_text(json.dumps({**data, "method": DATE_METHOD, "counts": []}), "utf-8")
    assert f"{DATE_METHOD}: counts.json is there, so its line in NO_COUNT must go" in labelled_counts.problems({DATE_METHOD: 1}, tmp_path)
