"""The duty reader on regulations, and the count of its hits and misses (issue #122). Invented text, but for the ids of the committed draw."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from ogl_ontology.duties import candidates
from ogl_ontology.duties.regulations import METHOD, METHOD_VERSION, changes_other_rules, regulation_candidates

LAB = Path(__file__).parents[1] / "core/ontology/lab"
sys.path.insert(0, str(LAB))
import run_duty_regulation_test as runner  # noqa: E402


def node(type_, id_, **fields):
    return {"type": type_, "id": id_, **fields}


def regulation(number, title, texts, folder="SF"):
    """A regulation with one section per text. A text may be (anchor, number, status, words)."""
    id_ = f"forskrift:2001-01-01-{number}"
    nodes = [node("forskrift", id_, title=title, dokid=f"{folder}/forskrift/2001-01-01-{number}")]
    for anchor, section_number, status, words in texts:
        section = f"section:2001-01-01-{number}:{anchor}"
        nodes += [node("section", section, law_id=id_, number=section_number, title=f"§ {section_number}", status=status),
                  node("paragraph", f"p:{number}:{anchor}", section_id=section, ordinal=1, kind="ledd", text=words)]
    return nodes


DUTY = "Kommunen skal føre register."
GRAPH = [
    *regulation(1, "Forskrift om oppdiktede tjenester", [("p1", "1", "in_force", DUTY), ("p2", "2", "repealed", DUTY), ("p3", "3", "in_force", "Kommunen kan føre register."),
                                                        ("vedlegg-1-p1", "1", "in_force", "Kommunestyret skal vedta planen.")]),
    *regulation(2, "Forskrift om endring i forskrift om oppdiktede tjenester", [("p1", "1", "in_force", DUTY)]),
    *regulation(3, "Delegering av myndighet", [("p1", "1", "in_force", DUTY)], folder="DEL"),
    *regulation(4, "Instruks til kommunene", [("p1", "1", "in_force", DUTY)], folder="INS"),
    *regulation(5, "Forskrift uten paragrafer", []),
    node("law", "law:2002-02-02-2", title="Lov om noe", dokid="NL/lov/2002-02-02-2"),
    node("section", "section:2002-02-02-2:p1", law_id="law:2002-02-02-2", number="1", title="§ 1", status="in_force"),
    node("paragraph", "p:law", section_id="section:2002-02-02-2:p1", ordinal=1, kind="ledd", text=DUTY),
]


def test_regulations_in_force_are_read_and_nothing_else():
    found = regulation_candidates(GRAPH)
    assert [r["section"] for r in found["records"]] == ["section:2001-01-01-1:p1", "section:2001-01-01-1:vedlegg-1-p1"]   # both are § 1: one row each, by anchor
    assert {(r["method"], r["method_version"], r["review_status"]) for r in found["records"]} == {(METHOD, METHOD_VERSION, "unreviewed")}
    report = found["report"]
    assert report["regulations_read"] == 2 and report["regulations_left_out"] == {"amendment_regulation": 1, "folder_del": 1, "folder_ins": 1}
    assert report["sections_read"] == 3 and report["sections_not_in_force_left_out"] == 1 and report["candidate_sections"] == 2


def test_the_reader_of_laws_is_as_it_was():
    assert [r["section"] for r in candidates(GRAPH)["records"]] == ["section:2002-02-02-2:p1"]


@pytest.mark.parametrize(("title", "kind"), [
    ("Forskrift om endring i forskrift om fosterhjem", "amendment_regulation"),
    ("Forskrift om endring av forskrift om noe", "amendment_regulation"),
    ("Forskrift om endring av juridisk kjønn for norske statsborgere bosatt i utlandet", None),
    ("Forskrift om oppheving av forskrift om noe", "repeal_regulation"),
    ("Forskrift om ikraftsetting av lov om noe", "entry_into_force_regulation"),
    ("Forskrift om overgangsregler til barnehageloven", None),
])
def test_a_regulation_that_only_changes_other_rules_is_told_by_its_title(title, kind):
    assert changes_other_rules(title) == kind


def test_the_command_writes_laws_and_regulations_in_one_file_with_a_report_each(tmp_path: Path):
    from ogl_ontology.duties.__main__ import main
    (tmp_path / "graph.json").write_text(json.dumps({"meta": {}, "nodes": GRAPH, "edges": []}), "utf-8")
    assert main([str(tmp_path / "graph.json"), "--out", str(tmp_path)]) == 0
    rows = [json.loads(line) for line in (tmp_path / "kommune_duty_sections.jsonl").read_text("utf-8").splitlines()]
    assert [r["method"] for r in rows] == ["subject_beside_duty_verb", METHOD, METHOD]
    assert json.loads((tmp_path / "kommune_duty_sections_report.json").read_text("utf-8"))["candidate_sections"] == 1
    assert json.loads((tmp_path / "kommune_duty_regulation_sections_report.json").read_text("utf-8"))["candidate_sections"] == 2


def test_the_draw_takes_no_section_for_the_word_kommunikasjon():
    extra = regulation(6, "Forskrift om nett", [("p1", "1", "in_force", "Elektronisk kommunikasjon er tillatt."), ("p2", "2", "in_force", "Kommunen kan gi tilskudd.")])
    drawn = runner.draw(regulation_candidates(GRAPH + extra))
    assert set(drawn["unmarked"]) == {"section:2001-01-01-1:p3", "section:2001-01-01-6:p2"}
    assert drawn["_pool"] == {"marked": 2, "unmarked_naming_a_kommune_or_its_body": 2}


def test_shares_multiplied_up():
    sample = {"marked": ["a", "b"], "unmarked": ["c", "d", "e", "f"], "_pool": {"marked": 10, "unmarked_naming_a_kommune_or_its_body": 20}}
    labels = {s: {"duty": "yes" if s in "abc" else "no", "kind": "other" if s in "abc" else None} for s in "abcdef"}
    counted = runner.count(sample, labels)["over_all_sections"]
    assert counted["marked_with_a_duty"] == 10 and counted["unmarked_with_a_duty"] == 5 and counted["share_of_duty_sections_the_reader_marks"] == 0.667
