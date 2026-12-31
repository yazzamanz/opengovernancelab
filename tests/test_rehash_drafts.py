"""``scripts/rehash_drafts.py`` records a draft's hash anew only when nothing but spaces before a mark went out of the words (issue #1530)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from ogl_publish.decisionsheet import sections_fingerprint
from ogl_publish.english import mark_of
from ogl_publish.modeltext import fingerprint
from ogl_publish.steps.changetexts import basis_of, checksum

_SPEC = importlib.util.spec_from_file_location("rehash_drafts", Path(__file__).resolve().parents[1] / "scripts/rehash_drafts.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)

SPACED, CLOSED = "Kommunen skal følge loven , jf. § 5 .", "Kommunen skal følge loven, jf. § 5."
OTHER_SPACED, OTHER = "Kommunen skal varsle .", "Kommunen kan varsle."   # more than a space differs


@pytest.mark.parametrize("old,new,yes", [(SPACED, CLOSED, True), (CLOSED, CLOSED, True), (CLOSED, SPACED, False), (OTHER_SPACED, OTHER, False),
                                         ("a b", "ab", False), ("§ 5 a", "§ 5a", False), ("a .", "a. b", False)])
def test_the_rule(old, new, yes):
    assert script.only_spaces_out(old, new) is yes


def build(folder: Path, first: str, second: str) -> Path:
    section = {"document_id": "law:2000-01-01-1", "title": "§", "status": "in_force"}
    tables = {
        "document": [{"id": "law:2000-01-01-1", "kind": "law", "lov_id": "2000-01-01-1", "title": "Prøvelov", "short_title": None}],
        "section": [{**section, "id": "one", "number": "1", "ordinal": 1, "text": first}, {**section, "id": "two", "number": "2", "ordinal": 2, "text": second}],
        "coming_change": [{"id": f"c-{n}", "document_id": "law:2000-01-01-1", "act_id": n, "date": None, "part": None, "change": "x", "timing": None, "note": None,
                           "wording": None, "section_id": n, "stands_under": "section"} for n in ("one", "two")],
    }
    (folder / "tables").mkdir(parents=True)
    for name, rows in tables.items():
        (folder / "tables" / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf-8")
    return folder


def brief(change: str, text: str) -> dict:
    row = {"id": change, "part": None, "change": "x", "timing": None, "note": None, "wording": None, "section_id": change, "stands_under": "section", "document_id": "law:2000-01-01-1"}
    return {"id": f"brief-{change}", "kind": "change_brief", "document_id": "law:2000-01-01-1", "act_id": change, "date": None,
            "rests_on": checksum(basis_of([row], {change: f"§\n{text}"}, {})), "review_status": "unreviewed"}


def test_a_hash_is_recorded_anew_only_for_words_that_lost_nothing_but_spaces(tmp_path):
    old, new = build(tmp_path / "old", SPACED, OTHER_SPACED), build(tmp_path / "new", CLOSED, OTHER)
    proposal = {"id": "p", "kind": "proposal", "claims": [{"text": "Loven , sier modellen .", "citations": [{"text_version": fingerprint(t)} for t in (SPACED, OTHER_SPACED)]}]}
    english = [{"kind": "law_in_english", "id": f"law-en-{mark_of('§', t)}", "about": "law", "norwegian": mark_of("§", t), "text": "In English ."} for t in (SPACED, OTHER_SPACED)]
    lines = {"model_drafts.jsonl": [json.dumps(r, ensure_ascii=False) for r in (proposal, brief("one", SPACED), brief("two", OTHER_SPACED))],
             "laws_in_english.jsonl": [json.dumps(r, ensure_ascii=False) for r in english]}
    out, counts = script.recorded(script.Words(old), script.Words(new), lines)
    assert dict(+counts) == {"text_version": 1, "rests_on": 1, "english_law": 1}
    said = json.loads(out["model_drafts.jsonl"][0])["claims"][0]
    assert [c["text_version"] for c in said["citations"]] == [fingerprint(CLOSED), fingerprint(OTHER_SPACED)]
    assert said["text"] == "Loven , sier modellen ."   # no words a model wrote are touched
    assert json.loads(out["model_drafts.jsonl"][1])["rests_on"] == brief("one", CLOSED)["rests_on"]
    assert out["model_drafts.jsonl"][2] == lines["model_drafts.jsonl"][2]
    first, second = map(json.loads, out["laws_in_english.jsonl"])
    assert (first["norwegian"], first["id"], first["text"]) == (mark_of("§", CLOSED), f"law-en-{mark_of('§', CLOSED)}", "In English .")
    assert second == english[1]
    assert script.recorded(script.Words(old), script.Words(new), out)[0] == out   # running it again changes nothing


def test_a_sheet_is_left_alone_when_one_of_its_sections_has_other_words(tmp_path):
    old, new = script.Words(build(tmp_path / "old", SPACED, OTHER_SPACED)), script.Words(build(tmp_path / "new", CLOSED, OTHER))
    lines = {}
    for name, numbers, ids in (("kept", ["1"], ["one"]), ("left", ["1", "2"], ["one", "two"])):
        sheet = {"id": name, "kind": "decision_sheet", "as_today": {}, "options": [], "facts": {}, "sections_sha256": sections_fingerprint({k: old.sections[k] for k in ids})}
        lines[name] = (sheet, numbers)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(script, "cited_sections", lambda sheet, sources: ({k: sources.sections[k] for k in (["one"] if sheet["id"] == "kept" else ["one", "two"])}, []))
        out, counts = script.recorded(old, new, {"model_drafts.jsonl": [json.dumps(s) for s, _ in lines.values()]})
    kept, left = map(json.loads, out["model_drafts.jsonl"])
    assert counts["sections_sha256"] == 1 and kept["sections_sha256"] == sections_fingerprint({"one": new.sections["one"]})
    assert left == lines["left"][0]
