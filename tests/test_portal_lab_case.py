"""A case in Lovlab: the lines a model wrote, what the build holds them to, and what the page says of them."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import OPEN_DOCUMENTS, SHORT_QUOTES, Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import labcases, modeltext
from ogl_publish.store import load

from test_publish import S1, get, make_build

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site" / "portal" / "src" / "lab_case.js").read_text("utf-8")
DRAFTS = [json.loads(line) for line in (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines() if '"lab_case' in line]
CASES, SECTIONS = ([d for d in DRAFTS if d["kind"] == kind] for kind in (labcases.KIND, labcases.SECTION_KIND))
PUBLISHED = {s["id"]: s for s in json.loads(labcases.FILE.read_text("utf-8"))["sources"]}
MARKS = {"written_on": "2026-12-27", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed"}
REPORT = {"id": "rapport", "publisher": "Et direktorat", "title": "En rapport", "language": "nb", "url": "https://example.org/rapport", "read_on": "2026-12-27", "until": None, "words": "Det var 42 søknader.", "reuse_basis": SHORT_QUOTES}


def claim(text: str, sections=(S1,), sources=()) -> dict:
    return {"text": text, "sections": list(sections), "sources": list(sources)}


CASE = {"id": "lab-case-x", "kind": labcases.KIND, **MARKS, "case": "x", "title": "En sak", "question": "Hva må endres?", "summary": [claim("Én paragraf kan endres.")], "decisions": [{"who": "Stortinget", "what": claim("Skal loven åpne for dette?")}],
        "notice": [claim("Mange søkte: 42.", (), ("rapport",))], "weighing": [{"title": "Sikkerhet", "floor": "Som i dag.", "compare": "Feil.", "sections": [S1], "sources": []}], "weighing_rule": "Gulvet først.",
        "ways": [{"title": n, "what": claim("Gjør det."), "pro": "Raskt.", "con": "Dyrt."} for n in ("En", "To")], "path": [{"when": "Nå", "what": claim("Begynn.")}], "missing": ["Pris."]}
CHANGED = {"id": "lab-case-x-1", "kind": labcases.SECTION_KIND, **MARKS, "case": "x", "group": "house", "role": "change", "section_id": S1, "protects": "Folk.", "effect": "Må åpnes.", "change": {"as": "ledd", "after": None, "words": "Nytt ledd."}, "pro": "Enkelt.", "con": "Makt flyttes."}


def built(folder: Path, case: dict | None = None, section: dict | None = None, report: dict | None = None):
    build = make_build(folder)
    words = next(s for s in build.rows("section") if s["id"] == S1)["text"].split("\n")[0][:40]
    lines = [{**CASE, **(case or {})}, {"quote": words, **CHANGED, **(section or {})}]
    for name, text in ((modeltext.INPUT, "\n".join(map(json.dumps, lines))), (labcases.SOURCES, json.dumps({"sources": [{**REPORT, **(report or {})}]}))):
        path = folder / name
        path.write_text(text, "utf-8")
        build.inputs.append(Input(name=name, path=str(path), source=labcases.SOURCE, licence=None, licence_verified=False, reuse_basis=SHORT_QUOTES, attribution=labcases.ATTRIBUTION))
        build.input_sha256[name] = sha256_of(path)
    labcases.run(build, {})
    modeltext.guard(build, {})
    return build


def test_the_answers_are_the_same_from_the_service_and_the_files(tmp_path: Path):
    build = built(tmp_path)
    assert build.notes["lab_cases"] == {"cases": 1, "sections": 1, "left_out": [], "reviewed": 0}
    served = load(build.write(tmp_path / "builds"), tmp_path / "served")
    body = get(Api(served), "/v1/lab-cases")
    export(served, tmp_path / "dist", ROOT / "site" / "portal")
    assert body["data"] == json.loads((tmp_path / "dist" / "data" / "lab_cases.json").read_text("utf-8")) and body["caveats_nb"]
    (case,) = body["data"]
    (law,) = case["laws"]
    assert case["quoted"] == [REPORT] and law["change"]["words"] == "Nytt ledd." and law["section_number"] and case["mark"] == law["mark"] == "Skrevet av KI (Prøvemodell 1, 27.12.2026). Ikke validert."


@pytest.mark.parametrize("section", [{"quote": "Dette står ikke i paragrafen."}, {"change": {"as": "line", "after": "x. står ikke der", "words": "y. ny"}}])
def test_a_proposal_that_no_longer_fits_the_law_is_left_out_whole(tmp_path: Path, section: dict):
    build = built(tmp_path, section=section)
    assert build.notes["lab_cases"]["cases"] == build.notes["lab_cases"]["sections"] == 0
    assert build.notes["lab_cases"]["left_out"] == [{"id": "lab-case-x-1", "reason": "words_not_there"}, {"id": "lab-case-x", "reason": "a_section_it_changes_is_left_out"}]


def test_a_section_it_does_not_change_goes_alone_and_takes_the_claims_that_rest_on_it(tmp_path: Path):
    build = built(tmp_path, section={"role": "keep", "change": None, "pro": None, "con": None, "quote": "Dette står ikke i paragrafen."})
    (case,) = build.rows("lab_case")
    assert case["summary"] == [] and [c["text"] for c in case["notice"]] == ["Mange søkte: 42."]


@pytest.mark.parametrize("case, section, report", [
    ({"review_status": "reviewed"}, {}, {}), ({"generated_by": None}, {}, {}), ({"summary": [claim("Uten grunnlag.", (), ())]}, {}, {}), ({"summary": [claim("Ukjent.", ("section:x",))]}, {}, {}),
    ({"notice": [claim("Ukjent.", (), ("y",))]}, {}, {}), ({"ways": CASE["ways"][:1]}, {}, {}), ({"notice": [claim("Mange søkte: 43.", (), ("rapport",))]}, {}, {}),
    ({}, {"con": None}, {}), ({}, {"change": None}, {}), ({}, {"group": "z"}, {}), ({}, {"case": "y"}, {}), ({}, {"effect": "Det gjelder 977 hus."}, {}), ({}, {}, {"url": "http://example.org"}), ({}, {}, {"words": ""}), ({}, {}, {"reuse_basis": OPEN_DOCUMENTS}), ({}, {}, {"reuse_basis": None})])
def test_what_is_not_marked_or_rests_on_nothing_stops_the_build(tmp_path: Path, case: dict, section: dict, report: dict):
    assert any(c["check"].startswith("lab cases") and not c["passed"] for c in built(tmp_path, case, section, report).checks)


def test_the_quotes_rest_on_the_right_to_quote_and_not_on_the_rule_for_norwegian_public_bodies():
    main = (ROOT / "core/publish/ogl_publish/__main__.py").read_text("utf-8")
    (line,) = [row for row in main.splitlines() if "labcases.SOURCES" in row]
    assert "reuse_basis=SHORT_QUOTES" in line and "licence_verified=False" in line
    open_ones = {s["publisher"] for s in PUBLISHED.values() if s["reuse_basis"] != SHORT_QUOTES}
    assert open_ones == labcases.NORWEGIAN_PUBLIC_BODIES == {s["publisher"] for s in PUBLISHED.values() if s["reuse_basis"] == OPEN_DOCUMENTS}
    assert all(s["url"].split("/")[2] in ("www.dibk.no", "www.regjeringen.no") and "Menon" not in s["publisher"] for s in PUBLISHED.values() if s["publisher"] in open_ones)
    assert "groundsOf(c)" in JS and "REUSE_GROUNDS[basis]" in JS


def test_every_case_in_the_drafts_is_well_made():
    assert CASES and [s["id"] for s in SECTIONS if labcases.section_made_wrong(s)] == []
    for case in CASES:
        own = {s["section_id"] for s in SECTIONS if s["case"] == case["case"]}
        assert labcases.made_wrong(case, own, set(PUBLISHED)) == [] and {s["case"] for s in SECTIONS} == {c["case"] for c in CASES}
        used = {s for c in (*labcases.claims_of(case), *case["weighing"]) for s in c["sources"]}
        assert used == set(PUBLISHED), "a source nobody names"


@pytest.fixture(scope="module")
def told() -> dict:
    if shutil.which("node") is None:
        pytest.skip("node is needed to run the page's own code")
    return json.loads(subprocess.run(["node", str(ROOT / "tests" / "portal_lab_case_run.js")], capture_output=True, text=True, check=True).stdout)


def test_the_new_words_are_set_into_the_section_as_it_stands(told):
    assert told["ledd"].endswith("Departementet kan gi forskrift.\nNytt.") and "b. to\nc. tre\nDepartementet" in told["line"] and told["gone"] is None


def test_the_page_says_whose_reading_it_is_and_when_a_date_is_past(told):
    assert told["summary"] == "KI har lest 4 paragrafer. Den foreslår å endre 1 av dem. Av de andre åpner 1 alt for dette, og 2 kan stå." and told["over"] == [False, True, False]
    assert "kiBlock(kind, c" in JS and JS.count('ifølge KI: "') == 2 and "forslag fra KI: " in JS and "Ingen jurist har lest forslagene." in JS and "KI har ikke rangert dem." in JS and "sourcesOf(c)" in JS and "Gulvet" not in JS and "fetch(" not in JS


def test_a_proposal_taken_into_the_lab_keeps_its_mark():
    field = (ROOT / "site/portal/src/lab_field.js").read_text("utf-8")
    assert "function bring(docs, idea)" in field and "by: { model: idea.model, on: idea.on, pro: idea.pro, con: idea.con" in field and "t.by.words === null" in field and "labField.bring(" in JS
