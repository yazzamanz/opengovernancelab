"""The money tied to a section in Lovlab: which posts of the state budget are shown, the arithmetic, the pairs an AI made, and what the page says of them."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import budgetties, modeltext
from ogl_publish.store import load

from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site" / "portal" / "src" / "lab_money.js").read_text("utf-8")
TIES = [d for d in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if d["kind"] == budgetties.KIND]
TIE = {"id": "budget-tie-t", "kind": budgetties.KIND, "written_on": "2026-12-26", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed", "document_id": "law:2001-01-01-1", "law_chapter": None, "section_number": None, "side": "spending", "budget_chapter": "0100", "chapter_title": "Tiltak", "posts": [{"post": 1, "title": "Drift"}], "why": "Begge gjelder tiltak."}


@pytest.fixture(scope="module")
def told() -> dict:
    if shutil.which("node") is None:
        pytest.skip("node is needed to run the page's own code")
    return json.loads(subprocess.run(["node", str(ROOT / "tests" / "portal_lab_money_run.js")], capture_output=True, text=True, check=True).stdout)


def test_the_pair_for_one_section_for_its_chapter_and_for_the_whole_law_are_found_and_no_other(told):
    assert [o[0] for o in told["one"]] == ["whole", "chapter", "one"] and [o[0] for o in told["chapter"]] == ["whole", "chapter"]
    assert [o[0] for o in told["other"]] == ["whole"]   # § 80-1 is not in chapter 8


def test_loans_are_not_in_the_sum_and_a_post_that_ends_next_year_is_still_shown(told):
    assert told["one"][0] == ["whole", "C0100", "Kapittel 100", 50, 50] and told["one"][1][3:] == [10, 0]
    assert told["one"][2][1:3] == ["Tilskudd", "Kapittel 200, post 1"]


def test_the_general_grant_is_shown_once_for_a_kommunes_service_and_only_the_laws_own_ministry(told):
    assert told["grants"] == [["Kapittel 571", 100]] and told["ministries"] == [["A-departementet", 400]]


def test_income_is_shared_out_of_income_and_petroleum_income_has_no_share(told):
    assert told["income"] == [["vat", "income", 200, 800], ["oil", "income", 300, None]] and told["spent"] == [1000]


def test_copied_text_keeps_the_marks_the_page_shows(told):
    pair, service, *rest = told["copied"]
    assert pair.endswith("w [Koblet av KI (Prøvemodell 1, 2026-12-26). Ikke validert.]") and service == "SFO, kommunenes regnskap 2025: 1.1 mill. kr netto. [Ikke validert]"
    assert len(rest) == 2 and not any("KI" in line for line in rest) and "plain = copied(found, lines, budget)" in JS


def test_the_arithmetic(told):
    assert told["share"] == ["5 %", "0,5 %", "under 0,01 %", "0 %"]
    assert told["change"] == [{"by": 10, "percent": 25}, {"by": 10, "percent": None}]
    assert round(told["tried"]["by"]) == 10 and told["tried"]["before"] == "10 %" and told["tried"]["after"] == "10,9 %"   # 110 of 1,010


def test_every_pair_in_the_file_names_its_model_is_unreviewed_and_is_for_a_law_of_its_own():
    ties = TIES
    assert [t["id"] for t in ties if budgetties.made_wrong(t)] == [] and len({t["id"] for t in ties}) == len(ties) >= 50
    assert all(t["why"].endswith(".") and len(t["budget_chapter"]) == 4 and not (t["law_chapter"] and t["section_number"]) for t in ties)
    assert not any(ch.isdigit() and " kr" in t["why"] for t in ties for ch in t["why"])   # no amount is written into the file: amounts are the budget's
    sfo = next(t for t in ties if t["section_number"] == "4-5")
    assert {t["side"] for t in ties} == {"spending", "income"}
    assert "betaler ikke de gratis timene" in sfo["why"] and sfo["posts"][0]["title"] == "Tilskudd til SFO i levekårsutsatte områder"


def built(folder: Path, *ties: dict, budget: list[dict] | None = None):
    build = make_build(folder)
    if budget is not None:
        build.tables[budgetties.BUDGET], build._rows[budgetties.BUDGET] = None, budget
    path = folder / "drafts.jsonl"
    path.write_text("\n".join(map(json.dumps, ties)), "utf-8")
    build.inputs.append(Input(name=modeltext.INPUT, path=str(path), source="drafts", licence="Apache-2.0", licence_verified=False, attribution="utkast"))
    build.input_sha256[modeltext.INPUT] = sha256_of(path)
    budgetties.run(build, {})
    return build


def test_a_law_the_build_does_not_have_is_left_out_and_noted_and_the_answers_are_the_same_from_both(tmp_path: Path):
    build = built(tmp_path, TIE, {**TIE, "id": "budget-tie-gone", "document_id": "law:1900-01-01-1"})
    assert build.notes["budget_ties"] == {"pairs": 1, "law_or_section_not_in_the_build": ["budget-tie-gone"], "the_budget_has_other_titles": []}
    served = load(build.write(tmp_path / "builds"), tmp_path / "served")
    body = get(Api(served), "/v1/budget-ties")
    export(served, tmp_path / "dist", ROOT / "site" / "portal")
    assert body["data"] == json.loads((tmp_path / "dist" / "data" / "budget_ties.json").read_text("utf-8"))
    assert body["data"][0]["posts"] == TIE["posts"] and body["data"][0]["review_status"] == "unreviewed" and body["statements"]["review_status"] == "unreviewed" and body["caveats_nb"]


def test_a_pair_without_its_mark_stops_the_build(tmp_path: Path):
    build = built(tmp_path, {**TIE, "review_status": "reviewed"})
    assert any(c["check"].startswith("budget ties") and not c["passed"] for c in build.checks)


def test_the_pairs_pass_the_guard_for_text_a_model_wrote(tmp_path: Path):
    build = built(tmp_path, TIE)
    modeltext.guard(build, {})
    assert [c["check"] for c in build.checks if not c["passed"]] == []


def test_a_pair_is_left_out_when_the_number_of_the_post_is_used_for_something_else():
    """Chapter 225 post 62 was free half days in SFO and is now a grant to SFO in some areas."""
    budget = {("0100", 1): ("Tiltak", "Drift"), ("0100", 2): ("Tiltak", "Annet")}
    assert not budgetties.titles_gone(TIE, budget) and budgetties.titles_gone({**TIE, "posts": [{"post": 1, "title": "Tilskudd"}]}, budget)
    assert not budgetties.titles_gone({**TIE, "posts": None}, budget) and budgetties.titles_gone({**TIE, "posts": None, "chapter_title": "Noe annet"}, budget)


def test_the_titles_are_read_from_the_newest_year_only(tmp_path: Path):
    row = {"chapter": "0100", "post": 1, "side": "spending", "chapter_title": "Tiltak", "amount": 5}
    build = built(tmp_path, TIE, budget=[{**row, "year": 2026, "post_title": "Drift"}, {**row, "year": 2027, "post_title": "Tilskudd"}])
    assert build.notes["budget_ties"]["the_budget_has_other_titles"] == [TIE["id"]] and build.rows("budget_tie") == []


def test_the_page_says_what_the_money_is_and_marks_the_pairs():
    assert "Utgiftene som ligger nærmest" in JS and "Inntektene som ligger nærmest" in JS and "Koblingen mellom paragrafen og budsjettet er laget av KI" in JS and "notReviewed()" in JS and "Det er ikke det paragrafen koster." in JS
    assert "Den vet ikke hva endringen din koster." in JS and "Endringen er ikke justert for priser" in JS and "innsparing" not in JS
    assert "Vi fikk ikke hentet statsbudsjettet akkurat nå" in JS and "fetch(" not in JS
