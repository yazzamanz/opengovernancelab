"""The program around the legal check agent: the quote gate, the settling of disputes, and the committed runs (agent_spec.md)."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AGENT = ROOT / "core/agents/legal_check_agent"
sys.path.insert(0, str(AGENT))
import legal_check as lc  # noqa: E402

RUNS = sorted(p for p in (AGENT / "runs").iterdir() if p.is_dir())


def refers(**changes):
    item = {"id": "R001", "key": "s|d|p", "task": "refers", "number": "6", "law": "Helseregisterloven", "text": "Behandlingen følger helseregisterloven §§ 5 til 8 og loven § 6.", "earlier": {"count": "yes", "graph": True}}
    return {**item, **changes}


def duty(**changes):
    item = {"id": "D001", "key": "section:x:y", "task": "duty", "heading": "§ 4. Ansvar", "text": "Kommunen skal sørge for tilbudet. Staten kan gi tilskudd.", "earlier": {"group": "marked_1", "builder": "yes", "qa": "yes"}}
    return {**item, **changes}


@pytest.mark.parametrize(("item", "answer", "why"), [
    (duty(), {"answer": "yes", "quote": "Kommunen skal sørge for tilbudet"}, None),
    (duty(), {"answer": "yes", "quote": "Kommunen  skal\nsørge for"}, None),
    (duty(), {"answer": "yes", "quote": "Kommunen må sørge for tilbudet"}, "does not stand"),
    (duty(), {"answer": "yes", "quote": None}, "no quote"),
    (duty(), {"answer": "no", "quote": "Staten kan gi", "reason": "because"}, "needs a reason"),
    (duty(), {"answer": "no", "quote": None, "reason": "power_only"}, "no quote"),
    (duty(), {"answer": "no", "quote": None, "reason": "no_kommune"}, None),
    (duty(), {"answer": "probably"}, "not one of"),
    (duty(text=""), {"answer": "yes", "quote": "Kommunen skal"}, "has no text"),
    (duty(text=""), {"answer": "cannot_judge", "quote": None}, None),
    (refers(), {"answer": "yes", "quote": "loven § 6"}, None),
    (refers(), {"answer": "yes", "quote": "helseregisterloven §§ 5 til 8"}, None),
    (refers(text="den ankeinstans som går frem av §§ 6-8."), {"answer": "yes", "quote": "går frem av §§ 6-8."}, None),
    (refers(number="9", text="den ankeinstans som går frem av §§ 6-8."), {"answer": "yes", "quote": "går frem av §§ 6-8."}, "section number"),
    (refers(number="6-7", text="jf. §§ 6-8 og 6-9"), {"answer": "yes", "quote": "jf. §§ 6-8 og 6-9"}, "section number"),
    (refers(number="9"), {"answer": "yes", "quote": "helseregisterloven §§ 5 til 8"}, "section number"),
    (refers(number="6"), {"answer": "yes", "quote": "Behandlingen følger helseregisterloven"}, "section number"),
])
def test_the_gate_takes_only_answers_with_the_words_of_the_text(item, answer, why):
    found = lc.check_answer(item, answer)
    assert found is None if why is None else why in found


@pytest.mark.parametrize(("answer", "why"), [
    ({"answer": "sections", "numbers": ["8-16"], "same_law": "yes", "quote": "§ 8-16"}, None),
    ({"answer": "sections", "numbers": ["8-17"], "same_law": "yes", "quote": "§ 8-16"}, "not in the reference"),
    ({"answer": "sections", "numbers": [], "same_law": "yes", "quote": "§ 8-16"}, "numbers must"),
    ({"answer": "document", "numbers": ["8-16"], "same_law": "yes", "quote": "§ 8-16"}, "numbers must"),
    ({"answer": "sections", "numbers": ["8-16"], "same_law": None, "quote": "§ 8-16"}, "same_law"),
])
def test_the_gate_on_stated_bases(answer, why):
    item = {"task": "states", "text": "§ 8-16, 1-ledd", "act_in_the_pack": "Skatteloven"}
    found = lc.check_answer(item, answer)
    assert found is None if why is None else why in found


def test_the_gate_names_missing_doubled_and_unknown_answers():
    yes = {"answer": "yes", "quote": "Kommunen skal sørge"}
    good, bad = lc.gate([duty(), duty(id="D002"), duty(id="D003")], [dict(yes, id="D001"), dict(yes, id="D002"), dict(yes, id="D002"), dict(yes, id="X")])
    assert [g["id"] for g in good] == ["D001"]
    assert sorted((b["id"], b["why"]) for b in bad) == [("D002", "answered more than once"), ("D002", "answered more than once"), ("D003", "not answered"), ("X", "no such item")]


def test_two_of_three_settle_and_no_majority_stays_open():
    yes, no, unsure = {"answer": "yes"}, {"answer": "no"}, {"answer": "unsure"}
    items = [duty(id="D001"), duty(id="D002"), duty(id="D003"), duty(id="D004", right="yes")]
    settled = lc.settle(items, {"D001": yes, "D002": yes, "D003": no}, {"D001": yes, "D002": no, "D003": no}, {"D002": unsure, "D003": yes})
    assert [(s["answer"], s["disputed"], s["differs_from_earlier"]) for s in settled] == [("yes", False, False), ("open", True, True), ("no", True, True)]


def test_a_verdict_is_uncertain_before_it_is_anything_else():
    assert lc.verdict(0.70, 0.70, 0.55, 0.80) == "too_uncertain"
    assert lc.verdict(0.91, 0.90, 0.82, 0.95) == "holds"
    assert lc.verdict(0.91, 0.84, 0.80, 0.92) == "differs"
    assert lc.verdict(0.70, 0.60, 0.52, 0.68) == "differs"


def test_a_sheet_shows_nothing_from_the_key():
    text = lc.shown(refers(place="Forskrift, § 7", law_id="law:2014-06-20-43", same_law=False, right="no", earlier={"count": "SECRET", "graph": "SECRET"})) + lc.shown(duty(law="Loven", right="SECRET", earlier={"group": "SECRET"}))
    assert "SECRET" not in text and "s|d|p" not in text and "section:x:y" not in text


def test_the_pack_is_read_with_sections_apart_from_the_rest_and_without_notes():
    raw = """<html><body><dd class="title">Lov om noe</dd><dd class="dateInForce">Kongen bestemmer</dd><dd class="basedOn"><a href="lov/2000-01-01-1/§2">x</a></dd>
    <main><p>Vedtatt i dag.</p><article class="legalArticle" data-name="§1 a" id="p1"><h4 class="legalArticleHeader">§ 1 a. Mål</h4><article class="legalP">Kommunen skal<sup class="footnotereference">1</sup> gi hjelp.</article>
    <article class="changesToParent">Endret ved lov.</article></article></main></body></html>""".encode()
    read = lc.read_document(raw)
    assert read["sections"] == {"p1": {"number": "1a", "heading": "§ 1 a. Mål", "text": "Kommunen skal gi hjelp."}}
    assert (read["outside"], read["basis"], read["in_force"]) == ("Vedtatt i dag.", "lov/2000-01-01-1/§2", "Kongen bestemmer")


@pytest.mark.parametrize("run", RUNS, ids=lambda p: p.name)
def test_nothing_in_a_run_passes_as_a_lawyers_work(run):
    files = [p for p in run.glob("*.json") if p.name not in ("key.json", "claims.json")]
    assert files
    for path in files:
        data = json.loads(path.read_text("utf-8"))
        assert data["review_status"] == "unreviewed" and data["counts_as_legal_review"] is False, path.name
        assert data.get("generated_by") or data.get("checked_by"), path.name


@pytest.mark.parametrize("run", RUNS, ids=lambda p: p.name)
def test_a_run_counts_to_the_committed_result(run, tmp_path):
    for path in run.glob("*.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    lc.report(tmp_path)
    for name in ("result.json", "for_a_lawyer.json"):
        assert (tmp_path / name).read_text("utf-8") == (run / name).read_text("utf-8"), name
