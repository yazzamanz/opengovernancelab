"""What is about to change in laws and regulations, by date, and what a model has written about it (issue #568)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ogl_publish.api import COMING_CHANGES_MISS, Api
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.store import load
from ogl_publish.steps import changetexts, comingchanges, duties, lawgraph, modeltext
from ogl_publish.steps.comingchanges import read_note

from test_publish import DUTY, LAW, REG, REG_DUTY, S1, S2, document_file, get, legal_article, pack, small_graph

ACT, LATER, REG_ACT = "law:2026-06-19-35", "law:2026-06-12-22", "forskrift:2026-12-17-2972"
NOTE = '<article class="changesToParent">{}</article>'


def said(text: str) -> list[tuple]:
    return [(a["act"], a["change"], a["coming"], a["times"]) for a in read_note(text)]


@pytest.mark.parametrize("text, found", [
    # one act, one day; the day of the decree that sets it in force is not a day the change applies from
    ("Endres ved lov 7 mai 2026 nr. 16 (i kraft 1 jan 2027 iflg. forskrift 25 juni 2026 nr. 1341).", [("law:2026-05-07-16", "change", True, [("in_force", "2027-01-01", None)])]),
    # two acts with a day each in one note
    ("Endres ved lover 20 juni 2025 nr. 39 (i kraft 1 jan 2027 iflg. res. 19 des 2025 nr. 2711), 12 juni 2026 nr. 22 (i kraft 1 juli 2028).",
     [("law:2025-06-20-39", "change", True, [("in_force", "2027-01-01", None)]), ("law:2026-06-12-22", "change", True, [("in_force", "2028-07-01", None)])]),
    # "with effect" is not "in force"
    ("Endret ved lov 19 des 2025 nr. 98 (i kraft 19 des 2025 med virkning fra 1 jan 2027).", [("law:2025-12-19-98", "change", False, [("in_force", "2025-12-19", None), ("effect", "2027-01-01", None)])]),
    ("Oppheves ved lov 20 juni 2025 nr. 81 (i kraft fra den tid Kongen bestemmer).", [("law:2025-06-20-81", "repeal", True, [("not_decided", None, "Kongen")])]),
    ("Tilføyes ved forskrift 18 des 2026 nr. 3016 (i kraft 1 jan 2027).", [("forskrift:2026-12-18-3016", "add", True, [("in_force", "2027-01-01", None)])]),
    ("Endret ved lov 19 juni 2020 nr. 77.", [("law:2020-06-19-77", "change", False, [])]),
])
def test_a_note_is_read_act_by_act(text, found):
    assert said(text) == found


def lovdata_file(dokid: str, title: str, body: str) -> str:
    return document_file(dokid, title, f'<dt class="refid">RefID</dt><dd class="refid">{dokid.split("/", 1)[1]}</dd>', body)


def noted(number: str, words: str, note: str) -> str:
    return legal_article(number, f"paragraf-{number}", words).replace("</article></article>", "</article>" + NOTE.format(note) + "</article>")


def build_of(tmp_path: Path, drafts: list[dict] | None = None, note1: str = "Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2027).") -> Build:
    law = lovdata_file("NL/lov/2001-01-01-1", "Lov om prøving",
                        noted("1", "Kommunen skal prøve.", note1)
                        + noted("2", "Tekst.", "Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2020). Tilføyes ved lov 12 juni 2026 nr. 22 (i kraft fra den tid Kongen bestemmer).")
                        + '<section class="attachment" id="vedlegg-1" data-name="vedlegg1"><h2>Vedlegg 1. Satser</h2>' + NOTE.format("Endres ved lov 12 juni 2026 nr. 22 (med virkning fra 1 juli 2028).") + "</section>")
    amending = lovdata_file("NL/lov/2026-06-19-35", "Lov om endringer i prøveloven",
                        '<article class="change" data-change-part="lov/2001-01-01-1/§1"><article class="defaultP">§ 1 skal lyde:</article><article class="legalP">Kommunen skal prøve hvert år.</article></article>')
    graph = small_graph()
    graph["nodes"] += [{"id": ACT, "type": "law", "title": "Lov om endringer i prøveloven", "eli": "https://lovdata.no/eli/lov/2026/06/19/35", "lov_id": "2026-06-19-35", "date_in_force": "2027-01-01"}]
    (tmp_path / "graph.json").write_text(json.dumps(graph), "utf-8")
    (tmp_path / "duties.jsonl").write_text(json.dumps({**DUTY, "id": "kommune_duty:2001-01-01-1:paragraf-1", "section": S1}) + "\n" + json.dumps(REG_DUTY) + "\n", "utf-8")
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(d) + "\n" for d in drafts or ()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": law, "nl/nl-20260619-035.xml": amending})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": lovdata_file("SF/forskrift/2002-02-02-2", "Forskrift om prøving av barnehager", legal_article("1", "paragraf-1", "Tekst."))})), **lovdata),
                   Input(name="kommune_duties", path=str(tmp_path / "duties.jsonl"), **lovdata),
                   Input(name="model_drafts", path=str(tmp_path / "drafts.jsonl"), source="drafts", licence="Apache-2.0", licence_verified=False, attribution="Utkast")])
    for step in (lawgraph.run, duties.run, comingchanges.run, changetexts.run):
        step(build, {})
    return build


def test_each_part_act_and_day_is_a_row_and_a_day_that_has_passed_is_none(tmp_path: Path):
    build = build_of(tmp_path)
    rows = {(r["section_id"] or r["part"], r["act_id"]): r for r in build.rows("coming_change")}
    first = rows[S1, ACT]
    assert (first["date"], first["timing"], first["change"], first["duty"]) == ("2027-01-01", "in_force", "change", "section")
    assert first["wording"] == [{"says": "§ 1 skal lyde:", "words": ["Kommunen skal prøve hvert år."]}] and first["wording_by"] == "mark"
    # § 2 will be changed by the same act on a day that has passed: no row, and the notes count it
    assert (S2, ACT) not in rows and build.notes["coming_changes"]["notes_that_say_will_change_with_a_date_that_has_passed"] == 1
    undated = rows[S2, LATER]
    assert (undated["date"], undated["timing"], undated["decided_by"], undated["act_in_build"], undated["wording"]) == (None, "not_decided", "Kongen", False, [])
    # a note on an annex only, and "with effect from" is not "in force from"
    annex = rows["Vedlegg 1. Satser", LATER]
    assert (annex["section_id"], annex["stands_under"], annex["timing"], annex["date"]) == (None, "chapter", "effect", "2028-07-01")
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    # the act itself is not listed when the notes name what it changes
    assert not [r for r in build.rows("coming_change") if r["document_id"] == ACT]


def test_the_new_words_of_a_regulation_are_read_from_the_line_that_opens_the_change(tmp_path: Path):
    from lxml import html
    main = html.fromstring('<main><article class="defaultP"><a href="forskrift/2002-02-02-2/§1">§ 1</a> første ledd skal lyde:</article><article class="legalP">Kommunen skal svare.</article>'
                           '<article class="defaultP">– – –</article><article class="defaultP"><a href="forskrift/2002-02-02-2/§3">§ 3</a> oppheves.</article></main>')
    assert comingchanges._by_headings(main) == [{"paths": ["forskrift/2002-02-02-2/§1"], "says": "§ 1 første ledd skal lyde:", "words": ["Kommunen skal svare."]},
                                                {"paths": ["forskrift/2002-02-02-2/§3"], "says": "§ 3 oppheves.", "words": []}]


def draft(tmp_path: Path, **more) -> dict:
    """A brief on the change of § 1, with the checksum the gate gives for the change as it stands."""
    bare = {"id": "change-brief-prove", "kind": "change_brief", "document_id": LAW, "act_id": ACT, "date": "2027-01-01", "title": "Prøving hvert år", "what": "Kommunen må prøve hvert år (§ 1).", "clarify": ["Hvem prøver?"],
            "choice": {"question": "Hvordan prøver kommunen?", "ways": [{"way": "Selv", "for": "Nær.", "against": "Dyrt."}, {"way": "Sammen", "for": "Billig.", "against": "Avtale trengs."}]},
            "written_on": "2026-12-24", "generated_by": {"model": "Prøvemodell", "version": "1"}, "review_status": "unreviewed", "rests_on": "0"}
    folder = tmp_path / "sum"
    folder.mkdir(exist_ok=True)
    (refused,) = build_of(folder, [bare]).notes["change_texts"]["refused"]
    assert refused["reasons"] == ["the_change_has_other_words_now"]
    return {**bare, "rests_on": refused["rests_on_now"], **more}


def refusals(build: Build) -> dict[str, list[str]]:
    return {r["id"]: r["reasons"] for r in build.notes["change_texts"]["refused"]}


def test_a_text_by_a_model_is_shown_only_while_the_words_it_rests_on_stand(tmp_path: Path):
    good = draft(tmp_path)
    (row,) = build_of(tmp_path, [good]).rows("change_text")
    assert row["review_status"] == "unreviewed" and row["mark"] == "Oppsummert av KI (Prøvemodell 1, 2026-12-24). Ikke validert." and row["generated_by"]["model"] == "Prøvemodell"
    # Lovdata moves the day: the change the text is about is no longer there
    moved = build_of(tmp_path, [good], note1="Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 feb 2027).")
    assert moved.rows("change_text") == [] and refusals(moved) == {good["id"]: ["change_not_in_build"]}
    # the same day and other words in the note
    other = build_of(tmp_path, [good], note1="Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2027 iflg. res. 1 des 2026 nr. 5).")
    assert refusals(other) == {good["id"]: ["the_change_has_other_words_now"]}


@pytest.mark.parametrize("more, reason", [
    ({"what": "Det koster 500 kroner."}, "number_not_in_the_change: 500"), ({"title": ""}, "a_text_is_missing"), ({"title": "x" * 91}, "a_text_is_too_long"),
    ({"choice": {"question": "Hva?", "ways": [{"way": "En", "for": "a", "against": "b"}]}}, "a_choice_with_one_way"),
])
def test_a_text_with_a_fault_is_left_out_whole(tmp_path: Path, more, reason):
    build = build_of(tmp_path, [draft(tmp_path, **more)])
    assert build.rows("change_text") == [] and refusals(build) == {"change-brief-prove": [reason]} and all(c["passed"] for c in build.checks)


def test_a_pattern_needs_two_briefs_that_are_shown(tmp_path: Path):
    good = draft(tmp_path)
    pattern = {**{k: good[k] for k in ("written_on", "generated_by", "review_status")}, "id": "change-pattern-x", "kind": "change_pattern", "title": "Samlet", "what": "To endringer.", "clarify": [], "choice": None,
               "briefs": [good["id"], "change-brief-gone"]}
    build = build_of(tmp_path, [good, pattern])
    assert [r["id"] for r in build.rows("change_text")] == [good["id"]] and refusals(build) == {"change-pattern-x": ["fewer_than_two_briefs_left"]}


def test_a_text_that_does_not_say_it_is_unreviewed_stops_the_build(tmp_path: Path):
    build = build_of(tmp_path, [draft(tmp_path, review_status="reviewed")])
    with pytest.raises(BuildFailed, match="change texts: every draft names its model"):
        build.write(tmp_path / "builds")


def test_the_api_and_the_files_give_the_changes_by_date_with_the_text_and_the_words(tmp_path: Path):
    database = load(build_of(tmp_path, [draft(tmp_path)]).write(tmp_path / "builds"), tmp_path / "served")
    api = Api(database)
    body = get(api, "/v1/coming-changes")
    assert [r["date"] for r in body["data"]] == ["2027-01-01", "2028-07-01", None] and body["page"]["on_kommune"] == body["page"]["dated_on_kommune"] == 1
    assert COMING_CHANGES_MISS in body["caveats"] and any("ikke har lagt inn note om ennå" in c for c in body["caveats_nb"])
    (mine,) = get(api, "/v1/coming-changes", "on=kommune")["data"]
    assert mine["document_id"] == LAW and mine["text"]["title"] == "Prøving hvert år" and mine["text"]["mark"].endswith("Ikke validert.") and mine["parts"][0]["words"] == 1 and "wording" not in mine["parts"][0]
    assert api.answer("GET", "/v1/coming-changes", "on=people")[0] == 400 and api.answer("GET", "/v1/coming-changes", "after=x")[0] == 400
    of_law = get(api, f"/v1/documents/{LAW}/coming-changes")["data"]
    assert of_law[0]["parts"][0]["wording"][0]["words"] == ["Kommunen skal prøve hvert år."] and get(api, f"/v1/documents/{REG}/coming-changes")["data"] == []


def test_the_drafts_of_the_repository_are_whole_and_marked():
    lines = [json.loads(line) for line in (Path(__file__).resolve().parents[1] / "core/publish/drafts/model_drafts.jsonl").read_text("utf-8").splitlines()]
    briefs, patterns = [[d for d in lines if d["kind"] == kind] for kind in (changetexts.BRIEF, changetexts.PATTERN)]
    assert briefs and {b for d in patterns for b in d["briefs"]} <= {d["id"] for d in briefs}
    for d in briefs + patterns:
        assert modeltext.marking_faults(d) == [] and changetexts.faults_of(d, " ".join(str(n) for n in range(3000))) == [], d["id"]
