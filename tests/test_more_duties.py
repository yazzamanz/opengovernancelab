"""Kommune duties the first reader does not mark: the further word rules, the finds of a language model, their table and their routes
(issues #327, #375). No packs, no network.

The sentences in ``READ`` and ``NOT_READ`` are in the forms current law uses, shortened. The law in the graph is invented.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from test_portal_reader import NODE, run_reader
from test_publish import AI_DRAFT, REASONS, make_build, small_graph
from test_rundskriv_comments_portal import find, render, text

from ogl_ontology.duties import levels_named
from ogl_ontology.duties.otherwords import METHOD_VERSION, other_statements
from ogl_publish import api as api_module
from ogl_publish.api import Api
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.export import export
from ogl_publish.steps import modeltext, moreduties
from ogl_publish.store import load

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "core/ontology/lab"))
from run_duty_other_words_test import KEY, READERS, count, found_by_ai  # noqa: E402

LAW = "law:2001-01-01-1"
S1, S2, S3, S4, S5 = (f"section:2001-01-01-1:paragraf-{n}" for n in (1, 2, 3, 4, 5))
PROGRAM = "et program som leter etter bestemte ord"
READ = [
    ("Kommunen tildeler plass i barnehage.", "present"),
    ("Fylkeskommunen avgjør klage over vedtaket.", "present"),
    ("Kommunen er ansvarlig for drift av anlegget.", "responsible"),
    ("Kommunen kan ikke kreve gebyr for behandlingen.", "ban"),
]
NOT_READ = ["Kommunen kan kreve gebyr for behandlingen.", "Departementet gir kommunen fullmakt til å føre tilsyn.", "Eieren skal melde fra til kommunen.", "Loven gjelder også for kommunen."]
FIND = {"id": "duty-1", "kind": "duty_find", "section_id": S4, "quote": "er det kommunen som stiller til rådighet", "borderline": False, "written_on": "2026-12-22",
        "generated_by": {"model": "Claude Opus", "version": "5.6"}, "confirmed_by": {"model": "Claude Fable", "version": "5.2"}, "review_status": "unreviewed"}


@pytest.mark.parametrize("sentence, form", READ)
def test_forms_the_first_reader_does_not_know_are_read(sentence: str, form: str):
    assert [s["form"] for s in other_statements(sentence, LAW)] == [form]


@pytest.mark.parametrize("sentence", NOT_READ)
def test_a_choice_or_somebody_elses_duty_is_not_read(sentence: str):
    assert list(other_statements(sentence, LAW)) == []


def test_the_levels_words_name():
    assert levels_named("fylkeskommunen og kommunen") == ["fylkeskommune", "kommune"] and levels_named("Fylkesvalgstyret skal") == ["fylkeskommune"]
    assert levels_named("Valgstyret skal") == ["kommune"] and levels_named("elektronisk kommunikasjon") == [] and levels_named("Distriktsvalgstyret skal") == []
    # Sametinget's rules on elections, § 69: one board counts for a whole constituency and is not a kommune's (QA on PR #653).
    assert levels_named("fordeler opptellingsvalgstyret disse til kandidatene på listen") == [] and levels_named("Riksvalgstyret skal") == [] and levels_named("Samevalgstyret skal") == ["kommune"]


# --- the table and its gate ---------------------------------------------------------------------------------------

def graph() -> dict:
    made = small_graph()
    next(n for n in made["nodes"] if n["id"] == LAW)["dokid"] = "NL/lov/2001-01-01-1"
    for number, (section, words) in enumerate({S3: "Kommunen tildeler plass i lokalet.", S4: "Lokale til retten er det kommunen som stiller til rådighet.", S5: "Kommunen er ansvarlig for drift av lokalet."}.items(), 3):
        made["nodes"] += [{"id": section, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": str(number), "title": "Lokale", "status": "in_force"},
                          {"id": f"paragraph:{section}:1", "type": "paragraph", "section_id": section, "ordinal": 1, "text": words}]
    return made


def build_with(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *lines: dict, made: dict | None = None) -> Build:
    """The small build, with the lines in a second file of drafts, as in the live build. The first has the texts the service types name."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    real = moreduties.run

    def run(build: Build, options: dict) -> None:
        for name, rows in zip(modeltext.input_names(2), ([AI_DRAFT, *REASONS], lines)):
            path = tmp_path / f"{name}.jsonl"
            path.write_text("".join(json.dumps(line) + "\n" for line in rows), "utf-8")
            build.inputs.append(Input(name=name, path=str(path), source="drafts", licence="Apache-2.0", licence_verified=False, attribution="drafts"))
            build.input_sha256[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        modeltext.run(build, options)
        real(build, options)
        modeltext.guard(build, options)

    monkeypatch.setattr(moreduties, "run", run)
    return make_build(tmp_path, made or graph())


def rows_of(build: Build) -> dict[str, dict]:
    return {r["section_id"]: r for r in build.rows("more_duty") if r["document_id"] == LAW}


def failed(build: Build) -> list[str]:
    return [c["check"] for c in build.checks if not c["passed"]]


def test_a_find_by_a_model_is_marked_and_kept_apart_from_what_the_rules_found(tmp_path: Path, monkeypatch):
    build = build_with(tmp_path, monkeypatch, FIND, {**FIND, "id": "duty-2", "section_id": S5, "quote": "Kommunen er ansvarlig for drift"})
    rows = rows_of(build)
    assert {s: r["found_by"] for s, r in rows.items()} == {S3: ["words"], S4: ["model"], S5: ["words", "model"]}
    assert rows[S4]["mark"] == "Funnet av KI: Claude Opus 5.6, 22.12.2026. Claude Fable 5.2 leste paragrafen for seg og er enig. Ikke validert av et menneske."
    assert rows[S4]["method"] is None and rows[S4]["statements"] == [] and rows[S4]["levels"] == "kommune"
    assert rows[S3]["generated_by"] is None and rows[S3]["mark"] is None and all(r["review_status"] == "unreviewed" for r in rows.values())
    assert not failed(build) and [r["id"] for r in build.rows("model_text")] == [AI_DRAFT["id"], *(r["id"] for r in REASONS)] and build.notes["more_duties"]["laws"]["found_by"] == {"model": 1, "words": 1, "words+model": 1}
    assert not {r["section_id"] for r in build.rows("duty_candidate")} & set(rows)
    # Each table names the file its own rows are from, and not the other.
    assert [s for s in build.tables["more_duty"].sources if s.startswith("model_drafts")] == ["model_drafts_2"]
    assert build.tables["model_text"].sources == ("model_drafts", "law_graph")


@pytest.mark.parametrize("change, why", [
    ({"quote": "skal kommunen stille lokale"}, "the words are not in the section as it stands now"),
    ({"section_id": "section:1999-01-01-9:paragraf-1"}, "the section is not in this build, or is repealed"),
])
def test_a_find_whose_words_are_not_in_the_section_now_is_left_out_and_counted(tmp_path: Path, monkeypatch, change: dict, why: str):
    build = build_with(tmp_path, monkeypatch, {**FIND, **change})
    assert S4 not in rows_of(build) and not failed(build) and build.notes["more_duties"]["lines_left_out"] == {why: 1}


def test_words_the_first_list_has_in_a_chapter_inside_or_around_are_not_found_again():
    """A chapter of a regulation holds the text of the chapters inside it (issue #1264, QA on PR #1277: ten such rows in the release)."""
    outer, inner, deeper, beside = (f"section:2021-05-28-1666:{tail}" for tail in ("kapittel-6", "kapittel-6-kapittel-1", "kapittel-6-kapittel-1-kapittel-2", "kapittel-7"))
    sections = {outer: {"text": "Kapittel 6. Planlegging i strandsonen skal ta hensyn til naturmangfold. Kommunen skal kartlegge."},
                inner: {"text": "Planlegging i strandsonen skal ta  hensyn til naturmangfold."}, deeper: {"text": "Kommunen skal kartlegge."}, beside: {"text": "Kommunen skal kartlegge."}}
    held = lambda section, words, first: moreduties.held_by_the_first_list(section, words, first, moreduties.first_inside(first), sections)  # noqa: E731
    assert held(inner, ["Planlegging i strandsonen skal ta hensyn til naturmangfold."], {outer}) == outer      # the first list has the chapter around it
    assert held(outer, ["Kommunen skal kartlegge."], {deeper}) == deeper                                    # ... or a chapter inside it, at any depth
    assert held(inner, ["Planlegging i strandsonen", "Kommunen skal kartlegge."], {outer}) == outer
    assert held(inner, ["Planlegging i strandsonen", "Noe annet."], {outer}) is None                           # not all its words: it stays
    assert held(beside, ["Kommunen skal kartlegge."], {outer}) is None                                        # a chapter beside it is not around it
    assert held(inner, ["Planlegging i strandsonen"], {beside}) is None and held(inner, [], {outer}) is None


def test_a_find_in_a_chapter_inside_a_section_of_the_first_list_is_left_out_by_the_build(tmp_path: Path, monkeypatch):
    """The step itself, not only its rule: turn the drop off and this fails (QA on PR #1277)."""
    inner, words = f"{S2}-kapittel-1", "Kommunen skal holde lokale til prøvingen."
    made = graph()
    made["nodes"] += [{"id": f"paragraph:{S2}:1", "type": "paragraph", "section_id": S2, "ordinal": 1, "text": "Kommunen og fylkeskommunen skal sørge for prøving. " + words},
                      {"id": inner, "type": "section", "law_id": LAW, "chapter_id": "chapter:2001-01-01-1:kapittel-1", "number": "2a", "title": "Lokale", "status": "in_force"},
                      {"id": f"paragraph:{inner}:1", "type": "paragraph", "section_id": inner, "ordinal": 1, "text": words}]
    build = build_with(tmp_path, monkeypatch, {**FIND, "section_id": inner, "quote": words}, made=made)
    assert S2 in {r["section_id"] for r in build.rows("duty_candidate")} and not failed(build)
    assert inner in {r["id"] for r in build.rows("section")} and inner not in rows_of(build)
    notes = build.notes["more_duties"]
    assert notes["lines_left_out"] == {"the same words are on the first list, in a chapter inside or around it": 1} and notes["on_the_first_list_inside_or_around"] == 1


def test_a_find_on_a_section_of_the_first_list_is_left_out_so_the_two_lists_can_be_added(tmp_path: Path, monkeypatch):
    """/tvilling/ adds the two lists by document (issue #1264). That counts no section twice only while no section is on both."""
    made, words = graph(), "Kommunen og fylkeskommunen skal sørge for prøving."
    made["nodes"].append({"id": f"paragraph:{S2}:1", "type": "paragraph", "section_id": S2, "ordinal": 1, "text": words})
    build = build_with(tmp_path, monkeypatch, {**FIND, "section_id": S2, "quote": words}, made=made)
    assert S2 in {r["section_id"] for r in build.rows("duty_candidate")}
    assert S2 not in rows_of(build) and not failed(build) and build.notes["more_duties"]["lines_left_out"] == {"the first reader marks the section": 1}
    assert not {r["section_id"] for r in build.rows("more_duty")} & {r["section_id"] for r in build.rows("duty_candidate")}


@pytest.mark.parametrize("change", [{"review_status": "approved"}, {"generated_by": {"model": "Claude Opus"}}, {"confirmed_by": None}, {"confirmed_by": FIND["generated_by"]},
                                    {"written_on": None}, {"borderline": None}, {"quote": " "}, {"levels": ["kommune"]}])
def test_a_find_that_is_not_marked_as_it_must_be_stops_the_build(tmp_path: Path, monkeypatch, change: dict):
    build = build_with(tmp_path, monkeypatch, {**FIND, **change})
    assert "more duties: every line by a model is made and marked as it must be" in failed(build)
    with pytest.raises(BuildFailed):
        build.write(tmp_path / "builds")


def test_the_same_section_twice_from_a_model_stops_the_build(tmp_path: Path, monkeypatch):
    assert "more duties: no section is found by a model twice" in failed(build_with(tmp_path, monkeypatch, FIND, {**FIND, "id": "duty-2"}))


def test_rules_that_were_not_measured_stop_the_build(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(moreduties, "MEASURED_VERSION", METHOD_VERSION + 1)
    assert "more duties: the rows are from the version of the rules that was measured" in failed(build_with(tmp_path, monkeypatch))


@pytest.mark.parametrize("own_check, stopped", [(None, True), (False, True), (True, False)])
def test_the_table_may_carry_a_models_finds_only_while_its_own_check_passes(tmp_path: Path, own_check, stopped: bool):
    build = Build([])
    build.tables["more_duty"], build._rows["more_duty"] = moreduties.MORE_DUTY, []
    if own_check is not None:
        build.check(moreduties.MARKING, own_check)
    modeltext.guard(build, {})
    assert any(name.startswith("model text: no table but") for name in failed(build)) is stopped


ELECTIONS = {  # valgloven § 11-4; the other texts are shortened from the regulation on elections to Sametinget §§ 66, 67 and 85, and valgforskriften § 11-1
    "11-4": ("Distriktsvalgstyret skal fordele valgdistriktets direktevalgte mandater", "Distriktsvalgstyret skal fordele valgdistriktets direktevalgte mandater mellom listene."),
    "66": ("Opptellingsvalgstyret avgjør", "Dersom opptellingsvalgstyret finner feil i samevalgstyrets opptelling, skal feilene rettes. Opptellingsvalgstyret avgjør om stemmesedler skal godkjennes."),
    "67": ("Samevalgstyret skal føre protokoll", "Samevalgstyret skal føre protokoll. Opptellingsvalgstyret skal føre protokoll."),
    "85": ("plikter å gi de oppgaver", "Samevalgstyrene, opptellingsvalgstyrene og Sametinget plikter å gi de oppgaver som departementet krever."),
    "11-1": ("skal stemmesedlene sorteres", "Når distriktsvalgstyret og fylkesvalgstyret teller, skal stemmesedlene sorteres i separate bunker."),
}


@pytest.mark.parametrize("number, levels, board", [
    ("11-4", None, ""), ("66", None, ""), ("67", "kommune", "opptellingsvalgstyret"), ("85", "kommune", "opptellingsvalgstyret"), ("11-1", "fylkeskommune", "distriktsvalgstyret")])
def test_a_duty_of_an_election_board_that_is_not_the_kommunes_is_no_kommune_duty(tmp_path: Path, monkeypatch, number: str, levels: str | None, board: str):
    """The code decides over the models (issue #632): alone, the board's duty is left out; beside the kommune's own body, the row is borderline and names the board."""
    quote, words = ELECTIONS[number]
    made = graph()
    next(n for n in made["nodes"] if n["id"] == f"paragraph:{S4}:1")["text"] = words
    monkeypatch.setitem(globals(), "graph", lambda: made)
    build = build_with(tmp_path, monkeypatch, {**FIND, "quote": quote})
    row, left = rows_of(build).get(S4), build.notes["more_duties"]["lines_left_out"]
    assert not failed(build)
    if levels is None:
        assert row is None and left == {"the duty falls on an election board that is not the kommune's": 1}
    else:
        assert (row["levels"], row["borderline"], row["other_boards"], left) == (levels, True, [board], {})


def test_the_same_words_in_a_chapter_and_in_one_inside_it_are_counted_once():
    outer, inner, other = "section:x:kapittel-2", "section:x:kapittel-2-kapittel-3", "section:x:kapittel-2-kapittel-4"
    sections = {outer: {"text": "SFO skal gi omsorg.\nSFO skal gi lek."}, inner: {"text": "SFO skal gi omsorg."}, other: {"text": "SFO skal gi lek."}}
    find = lambda *ids: {s: {"quote": sections[s]["text"].split("\n")[0]} for s in ids}  # noqa: E731
    assert moreduties._said_again_inside(find(outer, inner, other), sections) == {outer}
    assert moreduties._said_again_inside(find(outer, other), sections) == set()  # the outer chapter's words are in no other find


# --- the routes and the page --------------------------------------------------------------------------------------

@pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the page's reader")
def test_the_routes_and_the_static_reader_give_the_same_and_say_who_found_it(tmp_path: Path, monkeypatch):
    database = load(build_with(tmp_path, monkeypatch, FIND).write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    export(database, tmp_path / "dist", ROOT / "site/portal")
    asked = [("/more-duties", {"limit": 200}), ("/more-duties", {"kind": "forskrift"}), (f"/documents/{LAW}/more-duties", {"limit": 2}), (f"/documents/{LAW}/more-duties", {"limit": 2, "after": "2"}),
             (f"/sections/{S4}/more-duties", {}), (f"/sections/{S1}/more-duties", {})]
    ministry = "/ministries/Kunnskapsdepartementet"
    answers, _ = run_reader(tmp_path / "dist", [*asked, (ministry, {})])
    bodies = []
    for (route, params), answer in zip(asked, answers):
        status, theirs = api.answer("GET", "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert status == 200 and answer["ok"], (route, answer, theirs)
        assert all(answer["body"].get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements")), (route, params)
        assert answer["body"].get("page") == theirs.get("page") or "sections" in route, (route, params)
        assert api_module.MORE_DUTIES_MEASURED in theirs["caveats"] and "Ingen rad er validert" in theirs["caveats_nb"][0] and theirs["statements"]["review_status"] == "unreviewed"
        bodies.append(theirs)
    assert {k: bodies[0]["page"][k] for k in ("found", "laws", "found_by_words", "found_by_a_model", "borderline")} == {"found": 3, "laws": 1, "found_by_words": 2, "found_by_a_model": 1, "borderline": 0}
    assert [r["section_id"] for b in bodies[2:4] for r in b["data"]] == [S3, S4, S5]
    assert bodies[4]["data"][0]["generated_by"] == FIND["generated_by"] and bodies[5]["data"] == []
    # issue #1017: each document of a ministry has its own count of the second list, apart from the first, also in the static export
    theirs = api.answer("GET", "/v1" + ministry, "")[1]
    assert answers[-1]["body"]["data"] == theirs["data"] and answers[-1]["body"]["caveats"] == theirs["caveats"]
    mine = {d["id"]: (d["duty_candidates"], d["more_duties"]) for d in theirs["data"]["documents"]}
    assert mine[LAW][0] and mine[LAW][1] == {"found": 3, "found_by_words": 2, "found_by_a_model": 1}
    assert all(more == {"found": 0, "found_by_words": 0, "found_by_a_model": 0} for key, (_, more) in mine.items() if key != LAW)
    assert api.answer("GET", "/v1/more-duties", "kind=stat")[0] == 400


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_the_page_says_in_words_that_ai_found_it_beside_the_row(tmp_path: Path, monkeypatch):
    build = build_with(tmp_path, monkeypatch, {**FIND, "borderline": True})
    api = Api(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    by_model, by_words = (json.loads(json.dumps(api.answer("GET", f"/v1/sections/{s}/more-duties", "")[1]["data"][0])) for s in (S4, S3))
    one, other = (render("moreDutyItem", {"__args": [r]}) for r in (by_model, by_words))
    assert "Funnet av KI" in text(one) and "Claude Opus 5.6, 22.12.2026" in text(one) and "«er det kommunen som stiller til rådighet»" in text(one) and "grensetilfelle" in text(one)
    assert "KI" not in text(other) and "Funnet av et program som leter etter bestemte ord" in text(other)
    table = render("moreDutyTable", {"__args": [[by_model, by_words], "Prøveloven"]})
    rows = [text(r) for r in find(table, "tr")][1:]
    assert len(rows) == 2 and all("Ikke validert" in r for r in rows) and ["Funnet av KI" in r for r in rows] == [True, False]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
@pytest.mark.parametrize("lines, ai, program", [((), False, True), ((FIND,), True, True)])
def test_the_page_names_ai_as_the_finder_only_where_ai_found_something(tmp_path: Path, monkeypatch, lines: tuple, ai: bool, program: bool):
    """The live build has no drafts today, and then every row is from the word rules: nothing on the page may say that AI found it (QA on PR #481)."""
    api = Api(load(build_with(tmp_path, monkeypatch, *lines).write(tmp_path / "builds"), tmp_path / "served"))
    ask = lambda path: json.loads(json.dumps(api.answer("GET", "/v1" + path, "")[1]))  # noqa: E731
    laws, document = ask("/more-duties"), ask(f"/documents/{LAW}/more-duties")
    found = "I tillegg har " + ("KI og " if ai else "") + "et program som leter etter bestemte ord, funnet " + ("3 paragrafer" if ai else "2 paragrafer")
    assert render("(rows => el('p', {}, moreFound(rows)))", {"__args": [document["data"]]})["children"][0].startswith(found)
    shown = [render("moreLead", {"__args": [laws["page"], {"total": "laws", "plural": "lover"}]}), render("moreSection", {"__args": [document, "Prøveloven"]})]
    for part in map(json.dumps, shown):
        said = json.loads(json.dumps(part)).encode().decode("unicode_escape")
        assert ("KI har funnet" in said or "funnet av KI" in said or "Funnet av KI" in said) is ai and (PROGRAM in said) is program and "ordregl" not in said
    assert (api_module.MORE_DUTIES_BY_AI in laws["caveats"]) is (api_module.MORE_DUTIES_BY_AI in document["caveats"]) is ai


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_a_document_where_only_ai_found_sections_does_not_name_the_program(tmp_path: Path, monkeypatch):
    api = Api(load(build_with(tmp_path, monkeypatch, FIND).write(tmp_path / "builds"), tmp_path / "served"))
    body = json.loads(json.dumps(api.answer("GET", f"/v1/sections/{S4}/more-duties", "")[1]))
    said = render("(rows => el('p', {}, moreFound(rows)))", {"__args": [body["data"]]})["children"][0]
    assert said.startswith("I tillegg har KI funnet 1 paragraf,") and PROGRAM not in said


# --- the drafts and the counts in the repository -------------------------------------------------------------------

def test_the_finds_in_the_repository_are_marked_and_are_those_both_models_call_a_duty():
    lines = [json.loads(line) for line in (ROOT / "core/publish/drafts/duty_finds.jsonl").read_text("utf-8").splitlines()]
    assert len({x["id"] for x in lines}) == len({x["section_id"] for x in lines}) == len(lines) and not [x["id"] for x in lines if moreduties.line_faults(x)]
    answers = json.loads((ROOT / "core/ontology/lab/duty_other_words_test/ai_reading.json").read_text("utf-8"))
    both = found_by_ai({s: row for s, row in answers["sections"].items() if s not in answers["check_of_no"]})
    unnamed = json.loads((ROOT / "core/ontology/lab/duty_unnamed_test/ai_reading.json").read_text("utf-8"))["sections"]  # issue #606
    also = {s for s, (opus, _, fable, _) in unnamed.items() if opus == fable == "yes"}
    assert len(also) == 687 and len(unnamed) == 6842 and not also & both and not set(unnamed) & set(answers["sections"])
    # what the third reading took off the list, or moved to the section the words stand in today
    corrected = json.loads((ROOT / "core/ontology/lab/duty_third_reading/corrections.json").read_text("utf-8"))
    removed, moved = set(corrected["removed"]), corrected["moved"]
    assert all(corrected["removed"].values()) and removed | set(moved) <= both | also and not (removed | set(moved)) & {x["section_id"] for x in lines}
    both, also = ({moved.get(s, s) for s in found - removed} for found in (both, also))
    was = {new: old for old, new in moved.items()}
    assert {x["section_id"]: x["borderline"] for x in lines if x["section_id"] in also} == {s: unnamed[was.get(s, s)][1] or unnamed[was.get(s, s)][3] for s in also}
    # one section is left out: the words the model gave are its heading and not in its text
    assert both - {x["section_id"] for x in lines} == {"section:1995-09-20-4146:kapittel-4-kapittel-5-kapittel-3"} and {x["section_id"] for x in lines} <= both | also


def test_what_the_api_says_was_measured_is_what_the_labels_say():
    if not KEY.exists():
        pytest.skip("the key of the shared sample comes with PR #476")
    folder = ROOT / "core/ontology/lab/duty_other_words_test"
    read = lambda name: json.loads((folder / name).read_text("utf-8"))  # noqa: E731
    found = count(read("sample.json"), {n: read(f) for n, f in READERS.items()}, json.loads(KEY.read_text("utf-8")), read("ai_reading.json")["sections"])["found"]
    said, by_ai, whole = api_module.MORE_DUTIES_MEASURED, api_module.MORE_DUTIES_BY_AI, lambda share: int(share * 100 + 0.5)
    laws, regulations = found["laws"]["all"], found["regulations"]["all"]
    first, further = ([whole(kind[way]["found"]) for kind in (laws, regulations)] for way in ("first_rules", "first_and_further_rules"))
    assert f"{first[0]} per cent in laws and {first[1]} per cent in regulations" in said and f"rules {further[0]} and {further[1]}." in said
    # A key made by the same kind of model does not measure how often the finds are right (QA on PR #481), so no such figure is said.
    assert "per cent" not in by_ai and "is not measured" in by_ai and "right by the same key" not in said


def test_the_page_says_what_a_mark_means_and_not_what_a_column_is_called():
    said = " ".join(api_module.NORWEGIAN[c] for c in (api_module.MORE_DUTIES_ARE, api_module.MORE_DUTIES_BY_AI, api_module.MORE_DUTIES_MEASURED))
    assert "«Funnet av KI» betyr" in said and "er ikke målt" in said and not [w for w in ("found_by", "written_on", "«words»", "«model»", "97", "99 prosent") if w in said]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
@pytest.mark.parametrize("ai, program, borderline, said", [
    (3, 0, 0, "De er funnet av KI. Ingen er validert av en person."),
    (0, 3, 0, "enn programmet bak den første listen. Ingen er validert av en person."),
    (2, 1, 1, "har funnet 1. Noen kan være funnet av begge. 1 er et grensetilfelle. Ingen er validert av en person."),
])
def test_the_lead_counts_only_what_is_there(ai: int, program: int, borderline: int, said: str):
    page = {"found": 3, "laws": 1, "found_by_a_model": ai, "found_by_words": program, "borderline": borderline}
    lead = text(render("moreLead", {"__args": [page, {"total": "laws", "plural": "lover"}]}))
    assert lead.endswith(said) and " 0 " not in lead and ("KI" in lead) is bool(ai)


def test_a_space_lovdata_puts_before_a_mark_does_not_hide_the_words_and_a_missing_label_does():
    now = "Kommunen skal etter § 13-7 , jf. § 2 ,\na. føre tilsyn."
    assert moreduties._spaces("skal etter § 13-7, jf. § 2, a. føre tilsyn") in moreduties._spaces(now)
    assert moreduties._spaces("jf. § 2, føre tilsyn") not in moreduties._spaces(now)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_a_section_that_names_no_kommune_says_so_beside_the_row():
    row = {"levels": "", "found_by": ["model"], "statements": [], "quote": "Skolen skal ha ei leiing", "borderline": False, "only_a_ban": False, "mark": "Funnet av KI"}
    assert "paragrafen nevner verken kommunen eller fylkeskommunen; KI mener at en av dem har plikten" in text(render("moreDutyItem", {"__args": [row]}))
    assert "gjelder kommune" in text(render("moreDutyItem", {"__args": [{**row, "levels": "kommune"}]}))
    assert "har plikten grensetilfelle" in text(render("moreDutyItem", {"__args": [{**row, "borderline": True}]}))
    also = {**row, "levels": "kommune", "borderline": True, "other_boards": ["distriktsvalgstyret"]}
    assert "gjelder kommune grensetilfelle nevner også distriktsvalgstyret, som ikke hører til kommunen" in text(render("moreDutyItem", {"__args": [also]}))
