"""The page before the meeting (issue #585): one matter for the one who is to vote on it. The questions are what the sheet itself says is
missing, the words are the sheet's, and what a member can do stands with the law's own sentence. The words here are made up for the test."""

from __future__ import annotations

import json
from pathlib import Path

from ogl_publish.api import MEETING_STEPS, NORWEGIAN, Api
from ogl_publish.export import export
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_portal_decision import SHEET, TOLD, said, sheet
from test_portal_reader import NODE, run_reader
from test_publish import get
from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
NAMED = "model text: every draft on a meeting is for before, during or after it, is an answer, and quotes the law in every claim"
MARKED = {"generated_by": {"model": "Prøvemodell", "version": "1"}, "written_on": "2026-12-24", "review_status": "unreviewed", "mark": "Svar fra KI (Prøvemodell 1, 2026-12-24). Ikke validert."}
SECTION = {"section_id": "section:x", "section_number": "11-3", "section_title": "Innkalling", "document_id": "law:x", "document_title": "Lov om prøving", "document_short_title": "Prøveloven", "quote": "Saken skal prøves."}
STEPS = [{"id": when, "steps": [{"text": "Gjør " + when + ".", "sections": [SECTION]}], **MARKED} for when in MEETING_STEPS]


def drafts() -> list[dict]:
    return [r for r in map(json.loads, (ROOT / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()) if r["id"].startswith("meeting-step-")]


def on_small_build() -> list[dict]:
    """The repository's drafts, resting on a section of the small build and a sentence that stands there."""
    return [{**r, "claims": [{**c, "citations": [{"citation": "Prøveloven § 1", "quote": QUOTE}]} for c in r["claims"]]} for r in drafts()]


QUOTE = "Loven skal sikre prøving."


def drawn(s: dict, name: str = "Prøveby"):
    return render("meetingSheet", {"__args": [s, name]})


def failed(build) -> set[str]:
    return {c["check"] for c in build.checks if not c["passed"]}


# --- the page ---------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_questions_are_what_the_sheet_says_is_missing_and_no_more_than_five():
    many = [{"unknown": f"Ukjent {n}.", "would_change": f"Endrer {n}."} for n in "abcdefg"]
    block = drawn(sheet(unknowns=many))
    [asked] = [o for o in find(block, "ol") if "meet-ask" in o["attrs"].get("class", "")]
    questions = [li for li in asked["children"] if li["tag"] == "li"]
    assert [text(q) for q in questions[:4]] == [f"Ukjent {n}.Kan endre: Endrer {n}." for n in "abcd"] and len(questions) == 5
    assert "Hva det betyr for ansatte: ikke vurdert for noen av valgene." in text(questions[4]) and "Hva det koster: ikke vurdert for «Del»." in text(questions[4])


@needs_node
def test_with_nothing_left_out_of_the_table_there_is_no_question_about_it():
    s = sheet()
    for o in (s["as_today"], *s["options"]):
        o["points"] = {k: v or said("Vurdert") for k, v in o["points"].items()}
    assert "ikke vurdert her" not in text(drawn(s)).lower()


@needs_node
def test_the_member_reads_the_same_words_and_the_same_source_numbers_as_on_the_decision_page():
    page, decision = text(drawn(sheet())), text(render("decisionSheet", {"__args": [sheet(), "2026-12-23"]}))
    for words in ("Prøveby har 30 prøver. [1]", "Kommunestyret. [2]", "Hvor mange som slutter.", "Kommunen skal prøve."):
        assert words in page and words in decision, words
    assert [text(li) for o in find(drawn(sheet()), "ol") if "meet-courses" in o["attrs"].get("class", "") for li in find(o, "li")] == ["Som i dag", "Flytt", "Del"]


@needs_node
def test_what_binds_what_is_open_and_what_the_kommune_has_said_stand_apart():
    law = SHEET["facts"][1]
    may = {**law, "id": "kan", "statement": "Kommunen kan velge farge.", "sections": [{**law["sections"][0], "role": "may"}]}
    own = {**TOLD, "id": "egen", "statement": "Kommunen vil spare.", "publisher": "Prøveby kommune", "passages": []}
    other = {**own, "id": "nabo", "statement": "Naboen vil bygge.", "publisher": "Naboby kommune"}
    words = text(drawn(sheet(facts=[*SHEET["facts"], may, own, other]), "Prøveby - Prøve"))
    open_, told, bound = words.index("Her kan kommunen velge"), words.index("Dette har kommunen sagt eller vedtatt"), words.index("Dette krever loven (1)")
    assert open_ < words.index("Kommunen kan velge farge.") < told < words.index("Kommunen vil spare.") < bound < words.index("Kommunen skal prøve.")
    assert "Det binder dere ikke alltid." in words and "Naboen vil bygge." not in words
    assert "Dette har kommunen sagt eller vedtatt" not in text(drawn(sheet()))


@needs_node
def test_an_unmarked_sheet_or_step_is_not_drawn():
    assert render("(s => el('p', {}, meetingSheet(s, '')))", {"__args": [sheet(review_status="reviewed")]})["children"] == []
    assert render("(s => el('p', {}, meetingSteps(s)))", {"__args": [[{**s, "generated_by": None} for s in STEPS]]})["children"] == []


@needs_node
def test_each_step_stands_under_its_time_with_the_laws_own_sentence():
    words = text(render("meetingSteps", {"__args": [STEPS]}))
    assert words.index("Før møtet") < words.index("Gjør before.") < words.index("I møtet") < words.index("Gjør during.") < words.index("Etter møtet") < words.index("Gjør after.")
    assert words.count("Står i loven: «Saken skal prøves.»") == 3 and "Kommunen kan ha egne regler i tillegg." in words and "Svar fra KI" in words and "Ikke validert" in words


@needs_node
def test_the_note_has_the_questions_the_steps_and_every_source():
    for page in (text(drawn(sheet())), text(render("(s => el('p', {}, meetingNote(s, 'Prøveby', [])))", {"__args": [sheet()]}))):   # QA's review of #630: AI's sentence is never called a fact
        assert "Fakta" not in page and "Gjengitt av KI" in page and "Kommunestyret. [2]" in page
    note = text(render("(s => el('p', {}, meetingNote(s, 'Prøveby', " + json.dumps(STEPS) + ")))", {"__args": [sheet()]}))
    for words in ("[Forslag fra KI] " + SHEET["question"], "[Gjengitt av KI] Kommunestyret. [2]", "Dette gjelder deg som sitter i kommunestyret.", "[Analyse fra KI] Hvor mange som slutter. Kan endre: Om det går.", "Hva det koster: ikke vurdert for «Del».", "[Gjengitt av KI] Kommunen skal prøve. [2]", "[Forslag fra KI] Valgene: Som i dag; Flytt; Del.", "[Svar fra KI] Gjør during. (kommuneloven § 11-3)", "[1] SSB, Tabell 1. https://www.ssb.no/statbank/table/1", "[2] Lovdata, Prøveloven § 1. https://lovdata.no/x"):
        assert words in note, words


def test_the_page_can_be_found_and_what_is_folded_opens_on_paper():
    share, decision, front = ((SRC / part).read_text("utf-8") for part in ("share.js", "decision.js", "front.js"))
    assert 'name === "formotet" ? meetingView(args[0])' in share and share.count('formotet: "kommune"') == 2
    assert decision.count('"Før møtet")') == 2 and 'folkevalgt: { letter: "F"' in front
    assert 'querySelectorAll("details.opens-in-print:not([open])")' in share and "afterprint" in share


# --- what a member can do, from the draft to the file ---------------------------------------------------------------------


def test_the_repository_has_a_text_for_each_time_and_every_claim_quotes_the_local_government_act():
    rows = drafts()
    assert [r["id"] for r in rows] == ["meeting-step-" + when for when in MEETING_STEPS]
    assert all(r["review_status"] == "unreviewed" and c["citations"] and all(x["quote"] and x["citation"].startswith("LOV-2018-06-22-83 § ") for x in c["citations"]) for r in rows for c in r["claims"])


def test_a_demand_that_takes_a_vote_is_not_put_before_the_meeting():
    """Votes are taken in meetings (kommuneloven § 11-2), so the demand for documents belongs there."""
    at = {r["id"]: json.dumps(r["claims"]) for r in drafts()}
    assert "11-13" in at["meeting-step-during"] and "11-13" not in at["meeting-step-before"]


def test_the_route_and_the_file_give_the_same(tmp_path: Path):
    build = with_briefs(tmp_path, *on_small_build())
    assert NAMED not in failed(build)
    database = load(build.write(tmp_path / "builds"), tmp_path / "served")
    export(database, tmp_path / "dist")
    body = get(Api(database), "/v1/meeting-steps")
    assert [r["id"] for r in body["data"]] == list(MEETING_STEPS) and all(c in NORWEGIAN for c in body["caveats"])
    assert all(r["mark"].endswith("Ikke validert.") and s["sections"] and all(x["quote"] == QUOTE and x["section_number"] for x in s["sections"]) for r in body["data"] for s in r["steps"])
    assert json.loads((tmp_path / "dist/data/meeting_steps.json").read_text("utf-8")) == body["data"]
    assert json.loads((tmp_path / "dist/data/build.json").read_text("utf-8"))["has_meeting_steps"] is True
    if NODE is not None:
        (answer,), _ = run_reader(tmp_path / "dist", [("/meeting-steps", {})])
        assert answer["ok"] and all(answer["body"][k] == body[k] for k in ("data", "build", "caveats", "caveats_nb", "provenance", "statements"))


def test_a_quote_the_law_does_not_have_leaves_that_time_out_and_a_wrong_name_or_a_claim_without_a_quote_stops_the_build(tmp_path: Path):
    rows = on_small_build()
    rows[0]["claims"][0]["citations"][0]["quote"] = "Dette står ikke der."
    database = load(with_briefs(tmp_path / "quote", *rows).write(tmp_path / "builds"), tmp_path / "served")
    assert [r["id"] for r in get(Api(database), "/v1/meeting-steps")["data"]] == ["during", "after"]
    rows = on_small_build()
    assert NAMED in failed(with_briefs(tmp_path / "name", *rows, {**rows[0], "id": "meeting-step-later"}))
    del rows[1]["claims"][0]["citations"][0]["quote"]
    assert NAMED in failed(with_briefs(tmp_path / "none", *rows))


def test_a_build_without_them_says_so(tmp_path: Path):
    database = load(with_briefs(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    status, _ = Api(database).answer("GET", "/v1/meeting-steps", "")
    export(database, tmp_path / "dist")
    assert status == 404 and not (tmp_path / "dist/data/meeting_steps.json").exists()


@needs_node
def test_a_source_several_facts_come_from_is_named_once_with_all_their_numbers():
    twice = sheet(facts=[*SHEET["facts"], {**SHEET["facts"][0], "id": "tall2", "statement": "Prøver i morgen: 40."}])
    note = text(render("(s => el('p', {}, meetingNote(s, 'Prøveby', [])))", {"__args": [twice]}))
    assert "[1] [3] SSB, Tabell 1. https" in note and note.count("SSB, Tabell 1") == 1 and "[1] [3] SSB, Tabell 1" in text(drawn(twice))
