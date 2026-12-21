"""The hand reading of passive duties and the rules tested against it (core/ontology/lab/passive_duty_test, issue #254).

No packs, no network: the sentences here are constructed, and the fixtures are checked for shape only.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
HERE = ROOT / "core/ontology/lab/passive_duty_test"
sys.path.insert(0, str(ROOT / "core/ontology/lab"))
_spec = importlib.util.spec_from_file_location("run_passive_duty_test", ROOT / "core/ontology/lab/run_passive_duty_test.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)

PBL = "law:2008-06-27-71"
KL = "law:2018-06-22-83"


def load(name: str) -> dict:
    return json.loads((HERE / name).read_text("utf-8"))


def fires(text: str, law: str = "law:2000-01-01-1", chapter: str = "") -> list[str]:
    return runner.rule_hits(text, law, chapter, runner.authority_map())


@pytest.mark.parametrize("name", ["labels.json", "authority_map.json"])
def test_files_are_marked_as_generated_and_unreviewed(name):
    data = load(name)
    made = data["generated_by"]
    assert made["agent"] and made["model"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", made["date"])
    assert data["review_status"] == "unreviewed" or (data["review_status"] == "reviewed" and data["reviewed_by"])


def test_every_drawn_section_has_one_label_of_the_allowed_kind():
    sample, labels = load("sample.json"), load("labels.json")["labels"]
    drawn = [s for group in (sample["sample"], sample["holdout"]) for ids in group.values() for s in ids]
    assert len(drawn) == len(set(drawn)) == len(labels) == 250
    assert set(drawn) == set(labels)
    assert {len(ids) for ids in sample["sample"].values()} == set(runner.STRATA.values())
    for label in labels.values():
        assert label["passive_duty"] in {"yes", "no", "unclear"}
        assert label["bearer"] in {"kommune", "kbody", "fylke", "state", "court", "private", "mixed", "none", "unclear"}
        assert label["note"]


def test_a_passive_with_the_kommune_as_agent_fires():
    assert "R1_kommune_agent" in fires("Dersom ingen sørger for gravferd, skal denne besørges av kommunen hvor avdøde hadde bopel.")
    assert "R1_kommune_agent" in fires("Planen skal behandles av kommunestyret selv.")


def test_a_power_or_another_agent_never_fires():
    assert fires("Kommunen kan bestemme at det skal nedlegges bygge- og deleforbud.", PBL, "Reguleringsplan") == []
    assert fires("Vedtak etter første ledd skal treffes av barneverns- og helsenemnda.", KL) == []
    assert fires("Departementet skal sørge for at søknaden skal behandles raskt.", KL) == []


def test_the_kommune_named_as_the_one_heard_does_not_fire():
    assert fires("Før en søknad avgjøres, skal det normalt innhentes uttalelse fra vedkommende fylkeskommune og kommunestyre.") == []


def test_chapters_where_the_kommune_is_the_authority_fire_without_a_kommune_word():
    assert fires("Før det treffes slikt vedtak, skal saken forelegges berørte myndigheter.", PBL, "Reguleringsplan") == ["R5_authority_map"]
    assert fires("Før det treffes slikt vedtak, skal saken forelegges berørte myndigheter.", PBL, "Ansvar i byggesaker") == []


def test_the_chapter_rule_does_not_read_kommunikasjon_as_kommune():
    assert "R3_kommune_chapter" not in fires("Opplysningene skal slettes straks.", chapter="Sikkerhet og kommunikasjonsvern")


def test_a_word_that_only_looks_passive_is_left_out():
    assert runner.passive_sentences("Fleirtalet skal bu fast i kommunen.") == []


def test_every_authority_row_names_its_basis():
    for row in load("authority_map.json")["chapters"]:
        assert row["law"].startswith("law:") and row["chapter"] and row["basis"]
