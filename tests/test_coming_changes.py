"""What is about to change in laws and regulations, by date, and what a model has written about it (issue #568)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from ogl_publish.api import COMING_CHANGES_MISS, Api
from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.store import load
from ogl_publish.steps import changetexts, comingchanges, duties, lawgraph, modeltext
from ogl_publish.steps.changedsections import day_of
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


# Issue #1070: only a date that follows "i kraft" or "ikr." is the day a change comes into force. The notes are Lovdata's, word for word,
# from the pack of 28 Dec 2026: under a section of tvangsfullbyrdelsesloven and under chapter I of lov 13 desember 2013 nr. 110.
HISTORIC = ("Overskriften tilføyd ved lov 11 jan 2013 nr. 3 (ikr. 1 juni 2013 iflg. res. 24 mai 2013 nr. 533), endret ved lov 25 april 2025 nr. 12 (i kraft 1 jan 2026 iflg. res. 10 juni 2025 nr. 967, "
            "med unntak i saker om utlegg, se ikrafttredelsesvedtaket bokstav a, se tidligere historisk versjon datert 20. juni 2025 for loven slik den lød før endringene).")
DEATHS = ("Endret ved lov 21 des 2020 nr. 170 (ikr. 1 jan 2021. Ved ikrafttredelsen gjelder skatteloven § 9-7 for fastsettelse av inngangsverdi mv. (skattemessig kontinuitet) "
          "for formuesobjekt ervervet ved arv etter dødsfall før 1. januar 2014, når arvingen overtar rådigheten over arven fra og med 1. januar 2021).")


@pytest.mark.parametrize("note, act, day", [(HISTORIC, "law:2025-04-25-12", "2026-01-01"), (DEATHS, "law:2020-12-21-170", "2021-01-01")])
def test_a_later_date_in_the_parenthesis_is_no_start_day(note, act, day):
    assert [a["times"] for a in read_note(note) if a["act"] == act] == [[("in_force", day, None)]]
    assert day_of([note], act, day, "2026-12-28") == (day, "note", [])


@pytest.mark.parametrize("words, days", [   # the other ways the pack writes a start day, word for word
    ("ikr. for den offentlige helsetjenesten fra 1 jan 2003 iflg. res. 20 des 2002 nr. 1623", ["2003-01-01"]),
    ("i kraft straks og 1 juli 2006", ["2006-07-01"]),
    ("ikr. hhv. 1 apr 1996 og 1 juli 1996", ["1996-04-01", "1996-07-01"]),
    ("i kraft for krav forfalt tidligst 1 mars 2002", ["2002-03-01"]),
    ("i kraft straks, men 1 jan 2025 for statsforvalteren", ["2025-01-01"]),
    ("i kraft straks men 1 jan 2025 for statsforvalteren", ["2025-01-01"]),
])
def test_a_start_day_is_read_after_the_words_that_say_so(words, days):
    (act,) = read_note(f"Endret ved lov 15 juni 2001 nr. 53 ({words}).")
    assert act["times"] == [("in_force", day, None) for day in days]


def test_power_that_is_delivered_is_not_the_word_for_in_force():
    """Forskrift 21 des 2022 nr. 2457, word for word: "kraft som leveres" is electric power, and the day is one the change has effect from."""
    note = ("Tilføyd ved forskrift 21 des 2022 nr. 2457 (med virkning fra og med inntektsåret 2023 og med virkning for kontrakter mellom kraftprodusent og strømleverandør "
            "inngått i 2022, 2023 og 2024 og for kraft som leveres fra og med 1 jan 2023).")
    (act,) = read_note(note)
    assert act["times"] == [("effect", "2023-01-01", None)]


def lovdata_file(dokid: str, title: str, body: str, field: str = "") -> str:
    misc = f'<dt class="miscInformation">Annet om dokumentet</dt><dd class="miscInformation">{field}</dd>' if field else ""
    return document_file(dokid, title, f'{misc}<dt class="refid">RefID</dt><dd class="refid">{dokid.split("/", 1)[1]}</dd>', body)


def noted(number: str, words: str, note: str) -> str:
    return legal_article(number, f"paragraf-{number}", words).replace("</article></article>", "</article>" + NOTE.format(note) + "</article>")


def build_of(tmp_path: Path, drafts: list[dict] | None = None, note1: str = "Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2027).",
             law_field: str = "", reg_field: str = "", more_regs: dict[str, str] | None = None) -> Build:
    law = lovdata_file("NL/lov/2001-01-01-1", "Lov om prøving", field=law_field, body=
                        noted("1", "Kommunen skal prøve.", note1)
                        + noted("2", "Tekst.", "Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2020). Tilføyes ved lov 12 juni 2026 nr. 22 (i kraft fra den tid Kongen bestemmer).")
                        + '<section class="attachment" id="vedlegg-1" data-name="vedlegg1"><h2>Vedlegg 1. Satser</h2>' + NOTE.format("Endres ved lov 12 juni 2026 nr. 22 (med virkning fra 1 juli 2028).") + "</section>")
    # The act's opening and its line on the title are written as Lovdata writes lov 19 juni 2026 nr. 48 (konkursloven's new title, issue #1217).
    amending = lovdata_file("NL/lov/2026-06-19-35", "Lov om endringer i prøveloven",
                        '<article class="document-change" data-document="lov/2001-01-01-1"><article class="defaultP">I <a href="lov/2001-01-01-1">lov 1. januar 2001 nr. 1 om prøving</a> gjøres følgende endringer:</article>'
                        '<article class="defaultP" margin-top="true">Lovens tittel skal lyde:</article><article class="defaultP"><strong>Lov om prøving og kontroll (prøveloven)</strong></article>'
                        '<article class="change" data-change-part="lov/2001-01-01-1/§1"><article class="defaultP">§ 1 skal lyde:</article><article class="legalP">Kommunen skal prøve hvert år.</article></article></article>')
    graph = small_graph()
    graph["nodes"] += [{"id": ACT, "type": "law", "title": "Lov om endringer i prøveloven", "eli": "https://lovdata.no/eli/lov/2026/06/19/35", "lov_id": "2026-06-19-35", "date_in_force": "2027-01-01"}]
    (tmp_path / "graph.json").write_text(json.dumps(graph), "utf-8")
    (tmp_path / "duties.jsonl").write_text(json.dumps({**DUTY, "id": "kommune_duty:2001-01-01-1:paragraf-1", "section": S1}) + "\n" + json.dumps(REG_DUTY) + "\n", "utf-8")
    (tmp_path / "drafts.jsonl").write_text("".join(json.dumps(d) + "\n" for d in drafts or ()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(tmp_path / "graph.json"), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp_path / "laws.tar.bz2", {"nl/nl-20010101-001.xml": law, "nl/nl-20260619-035.xml": amending})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp_path / "regs.tar.bz2", {"sf/sf-20020202-0002.xml": lovdata_file("SF/forskrift/2002-02-02-2", "Forskrift om prøving av barnehager", legal_article("1", "paragraf-1", "Tekst."), reg_field),
                                                                                       **(more_regs or {})})), **lovdata),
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


# Issue #1217. The header's words, as Lovdata writes them in the pack of 29 Dec 2026: konkursloven (lov 8 juni 1984 nr. 58) has the sentence of its own,
# forskrift 28 des 1993 nr. 1257 names the title in the act's bracket, and forskrift 20 juni 2025 nr. 1152 does not name it, while the act's own text gives a new title.
LAW_TITLE = ('Se ikrafttredelseslov 8 juni 1984 nr. 60. Lovens tittel endres ved lov <a href="lov/2026-06-19-35">19 juni 2026 nr. 35</a> '
             '(i kraft 1 jan 2027 iflg. <a href="forskrift/2026-11-13-2341">res. 13 nov 2026 nr. 2341</a>).')
REG_TITLE = ('<strong>Endret</strong> ved forskrifter <a href="forskrift/1996-12-19-1321">19 des 1996 nr. 1321</a> (bl.a. tittel), <a href="forskrift/2023-11-03-1776">3 nov 2023 nr. 1776</a>.<br /> '
             '<strong>Endres</strong> ved forskrift <a href="forskrift/2026-12-18-3087">18 des 2026 nr. 3087</a> (i kraft 1 jan 2027, bl.a. tittel).')
REG_UNSAID = '<strong>Endres</strong> ved forskrift <a href="forskrift/2026-12-15-2865">15 des 2026 nr. 2865</a> (i kraft 1 jan 2027).'
REG_ACT_2865 = lovdata_file("SF/forskrift/2026-12-15-2865", "Forskrift om endring i forskrift om prøving av barnehager",
                            '<article class="defaultP">I <a href="forskrift/2002-02-02-2">forskrift 2. februar 2002 nr. 2 om prøving av barnehager</a> gjøres følgende endringer:</article>'
                            '<article class="defaultP" margin-top="true">Forskriftens tittel skal lyde:</article><article class="defaultP"><i>Forskrift om prøving av barnehager og skoler</i></article>'
                            '<article class="defaultP" margin-top="true">Forskriftens korttittel skal lyde:</article><article class="defaultP"><i>Prøveforskriften</i></article>')


def titles(build: Build) -> list[tuple]:
    return [(r["document_id"], r["act_id"], r["part"], r["section_id"], r["change"], r["timing"], r["date"], r["note"]) for r in build.rows("coming_change") if r["stands_under"] == "title"]


def test_a_law_whose_header_says_its_title_will_change_has_a_row_with_the_new_title(tmp_path: Path):
    build = build_of(tmp_path, law_field=LAW_TITLE)
    assert titles(build) == [(LAW, ACT, "Tittelen", None, "change", "in_force", "2027-01-01",
                              "Lovens tittel endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2027 iflg. res. 13 nov 2026 nr. 2341)")]
    (row,) = [r for r in build.rows("coming_change") if r["stands_under"] == "title"]
    assert (row["wording"], row["wording_by"], row["duty"]) == ([{"says": "Lovens tittel skal lyde:", "words": ["Lov om prøving og kontroll (prøveloven)"]}], "heading", None)
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]
    assert build.notes["coming_changes"]["title"] == {"rows": 1, "with_the_new_title": 1}


def test_a_regulation_whose_header_names_the_title_in_the_bracket_has_a_row_and_a_change_that_has_come_has_none(tmp_path: Path):
    build = build_of(tmp_path, reg_field=REG_TITLE)
    assert titles(build) == [(REG, "forskrift:2026-12-18-3087", "Tittelen", None, "change", "in_force", "2027-01-01", "Endres ved forskrift 18 des 2026 nr. 3087 (i kraft 1 jan 2027, bl.a. tittel)")]
    assert all(c["passed"] for c in build.checks), [c for c in build.checks if not c["passed"]]


def test_the_acts_own_line_on_the_title_gives_a_row_when_the_header_names_the_act_and_not_the_title(tmp_path: Path):
    build = build_of(tmp_path, reg_field=REG_UNSAID, more_regs={"sf/sf-20261215-2865.xml": REG_ACT_2865})
    (row,) = [r for r in build.rows("coming_change") if r["stands_under"] == "title"]
    assert (row["act_id"], row["date"], row["note"]) == ("forskrift:2026-12-15-2865", "2027-01-01", "Endres ved forskrift 15 des 2026 nr. 2865 (i kraft 1 jan 2027)")
    assert row["wording"] == [{"says": "Forskriftens tittel skal lyde:", "words": ["Forskrift om prøving av barnehager og skoler"]},
                              {"says": "Forskriftens korttittel skal lyde:", "words": ["Prøveforskriften"]}]
    # without the act's line, a header that does not name the title gives no row on it
    (tmp_path / "without").mkdir()
    assert not titles(build_of(tmp_path / "without", reg_field=REG_UNSAID))


def test_a_sentence_that_only_mentions_a_title_gives_no_row(tmp_path: Path):
    field = ('Inntil endringen var tittelen lov om prøving. <strong>Endres</strong> ved lov <a href="lov/2026-06-12-22">12 juni 2026 nr. 22</a> (i kraft 1 jan 2027). '
             'Rettelser: 27.09.2018 (tilføyd overskrift før § 17-7a).')
    assert not titles(build_of(tmp_path, law_field=field))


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
    assert row["review_status"] == "unreviewed" and row["mark"] == "Oppsummert av KI (Prøvemodell 1, 24.12.2026). Ikke validert." and row["generated_by"]["model"] == "Prøvemodell"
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


def test_the_plain_page_names_the_act_only_where_two_change_one_law_on_one_day():
    # Issue #1535: «Barnevernsloven (1.1.2027), Barnevernsloven (1.1.2027)» on the live page read as the same thing twice.
    from ogl_publish.plainpages import coming_grounds

    def change(document, date, act, kind="law"):
        return {"document_id": document, "date": date, "act_id": act, "kind": kind}

    named = {"law:2001-01-01-1": "Prøveloven", "law:2002-02-02-2": "Annen lov"}
    first, second = change("law:2001-01-01-1", "2027-01-01", "law:2025-06-20-40"), change("law:2001-01-01-1", "2027-01-01", "law:2026-12-18-101")
    other, later, undated = change("law:2002-02-02-2", "2027-01-01", "law:2026-06-12-22"), change("law:2001-01-01-1", "2027-07-01", "law:2026-06-12-22"), change("law:2002-02-02-2", None, "law:2026-06-12-22")
    line = coming_grounds([first, second, other], lambda r: named[r["document_id"]])
    assert line == "Bygger på: Prøveloven (lov 20.6.2025 nr. 40, 1.1.2027), Prøveloven (lov 18.12.2026 nr. 101, 1.1.2027), Annen lov (1.1.2027)."
    # Without such a pair the line is as before: the document and the day, or the document alone when there is no day.
    assert coming_grounds([first, other, later, undated], lambda r: named[r["document_id"]]) == "Bygger på: Prøveloven (1.1.2027), Annen lov (1.1.2027), Prøveloven (1.7.2027), Annen lov."
    # A date in the document's own header has no act to name, and a decision Lovdata files as a regulation is not called one.
    own, decided = change("law:2001-01-01-1", "2027-01-01", None), change("law:2001-01-01-1", "2027-01-01", "forskrift:2026-05-05-700")
    assert coming_grounds([own, decided], lambda r: "Loven") == "Bygger på: Loven (1.1.2027), Loven (vedtak ført hos Lovdata som forskrift 5.5.2026 nr. 700, 1.1.2027)."
