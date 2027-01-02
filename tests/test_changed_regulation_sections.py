"""Changed sections in central regulations: whose note names the regulation's last change, from which day, and which forms rest on them (issue #754). No network."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from ogl_publish import api
from ogl_publish.api import Api
from ogl_publish.build import OPEN_DOCUMENTS, Build, Input
from ogl_publish.export import export
from ogl_publish.steps import changedsections, changes, euacts, forms, lawgraph, stateservices
from ogl_publish.steps.changedsections import day_of, effect_of
from ogl_publish.store import load
from test_publish import FORM, LAW, LAW_FILE, R1, REG, document_file, get, legal_article, pack, small_graph
from test_portal_reader import run_reader
from test_rundskriv_comments_portal import needs_node, render, text

ACT = "forskrift:2026-06-26-1380"
ACT_LINK = '<a href="forskrift/2026-06-26-1380">26 juni 2026 nr. 1380</a>'
CHAPTER, SILENT, GONE = "forskrift:2003-03-03-3", "forskrift:2004-04-04-4", "forskrift:2005-05-05-5"
R2, R3 = "section:2002-02-02-2:paragraf-2", "section:2002-02-02-2:paragraf-3"


def header(act: str = "forskrift/2026-06-26-1380", day: str = "2026-06-26") -> str:
    return (f'<dt class="lastChangedBy">Sist endret ved</dt><dd class="lastChangedBy"><a href="{act}">{act}</a></dd>'
            f'<dt class="lastChangeInForce">Ikrafttredelse av siste endring</dt><dd class="lastChangeInForce">{day}</dd>')


def with_note(article: str, note: str) -> str:
    return article.removesuffix("</article>") + f'<article class="changesToParent">{note}</article></article>'


FILES = {
    # Two sections name the last change: one with a day of its own, one without. The third names only an older act.
    REG: document_file("SF/forskrift/2002-02-02-2", "Forskrift om prøving", header(), "".join((
        with_note(legal_article("1", "paragraf-1", "Tekst."), 'Endret ved <a href="forskrift/2010-05-05-500">forskrifter 5 mai 2010 nr. 500</a> (i kraft 1 juni 2010), '
                                                              '<a href="forskrift/2026-06-26-1380">26 juni 2026 nr. 1380</a> (i kraft 1 juli 2027, tidligere § 4).'),
        with_note(legal_article("2", "paragraf-2", "Tekst."), f"Tilføyd ved forskrift {ACT_LINK}."),
        with_note(legal_article("3", "paragraf-3", "Tekst."), 'Endret ved forskrift <a href="forskrift/2010-05-05-500">5 mai 2010 nr. 500</a> (i kraft 1 juni 2010).')))),
    # The note stands under the chapter, over a section that says nothing of the change.
    CHAPTER: document_file("SF/forskrift/2003-03-03-3", "Forskrift med kapittel", header(),
                           with_note('<section class="section" id="kapittel-1"><h2>Kapittel 1. Om prøving</h2>' + legal_article("1", "kapittel-1-paragraf-1", "Tekst.") + "</article>",
                                     f"Kapitlet endret ved forskrift {ACT_LINK} (i kraft 1 juli 2026).").removesuffix("</article>") + "</section>"),
    # The header names a change, and no note does.
    SILENT: document_file("SF/forskrift/2004-04-04-4", "Forskrift uten note", header(),
                          with_note(legal_article("1", "paragraf-1", "Tekst."), 'Endret ved forskrift <a href="forskrift/2010-05-05-500">5 mai 2010 nr. 500</a>.')),
}


def graph() -> dict:
    whole = small_graph()
    def section(document: str, anchor: str, number: str) -> dict:
        return {"id": f"section:{document.split(':')[1]}:{anchor}", "type": "section", "law_id": document, "chapter_id": f"chapter:{document.split(':')[1]}:0", "number": number, "title": "Prøving", "status": "in_force"}
    for document in (CHAPTER, SILENT):
        whole["nodes"] += [{"id": document, "type": "forskrift", "title": "Forskrift", "lov_id": document.split(":")[1]},
                           {"id": f"chapter:{document.split(':')[1]}:0", "type": "chapter", "law_id": document, "number": "0", "title": "Uten kapittel"}]
    whole["nodes"] += [section(REG, "paragraf-2", "2"), section(REG, "paragraf-3", "3"), section(CHAPTER, "kapittel-1-paragraf-1", "1"), section(SILENT, "paragraf-1", "1")]
    return whole


def made(tmp: Path, announcements: list[dict] | None = None, fewest: int = 0) -> Build:
    path = tmp / "graph.json"
    path.write_text(json.dumps(graph()), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp / "laws.tar.bz2", {"nl/nl-20010101-001.xml": LAW_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp / "regs.tar.bz2", {f"sf/sf-{n}.xml": f for n, f in enumerate(FILES.values())})), **lovdata),
                   Input(name="forms", path=str(path), source="brreg", licence="none", licence_verified=False, attribution="Brønnøysundregistrene"),
                   Input(name="form_links", path=str(path), source="brreg", licence="none", licence_verified=False, attribution="Brønnøysundregistrene"),
                   Input(name=stateservices.BODIES, path=str(stateservices.BODIES_FILE), source="brreg-enhetsregisteret", licence=None, licence_verified=False, reuse_basis=OPEN_DOCUMENTS,
                         attribution="Brønnøysundregistrene")])
    if announcements is not None:
        said = tmp / "announcements.jsonl"
        said.write_text("".join(json.dumps(r) + "\n" for r in announcements), "utf-8")
        build = Build([*build.inputs, Input(name=changedsections.ANNOUNCEMENTS, path=str(said), source="lovdata-lovtidend", licence="none", licence_verified=False, attribution="Lovdata, Norsk Lovtidend")])
    for step in (lawgraph.run, euacts.run, changes.run):
        step(build, {})
    empty = {c.name: None for c in forms.FORM.columns}
    build.add(forms.FORM, [{**empty, **{c.name: [] if c.type == "json" else False if c.type == "boolean" else 0 if c.type == "integer" else "x" for c in forms.FORM.columns if not c.nullable}, "id": FORM, "title": "Melding om prøving", "owner_name": "SKATTEETATEN"}])
    link = {"form_id": FORM, "to_kind": "section", "in_build": True, "target_status": "current", "may_be_a_span": False, "section_number": "1", "reference_as_written": None, "title_as_written": None, "target_url": None}
    build.add(forms.FORM_LINK, [{**link, "id": "l1", "to_id": R1, "to_document_id": REG}, {**link, "id": "l2", "to_id": R3, "to_document_id": REG}])
    changedsections.run(build, {"fewest_announcements": fewest})
    return build


@pytest.fixture(scope="module")
def build(tmp_path_factory) -> Build:
    return made(tmp_path_factory.mktemp("changed"))


@pytest.fixture(scope="module")
def served(build, tmp_path_factory) -> Path:
    tmp = tmp_path_factory.mktemp("served")
    return load(build.write(tmp / "builds"), tmp / "served")


def of(build: Build, document: str) -> dict[str, dict]:
    return {r["section_id"]: r for r in build.rows("changed_section") if r["document_id"] == document}


def test_a_note_on_one_section_gives_that_section_its_own_day_and_no_other_section_a_row(build):
    rows = of(build, REG)
    assert set(rows) == {R1, R2}   # § 3 names only an older act
    assert (rows[R1]["act_id"], rows[R1]["applies_from"], rows[R1]["day_from"], rows[R1]["in_force"]) == (ACT, "2027-07-01", "note", "2026-06-26")   # the older act's day is not taken for it
    assert (rows[R2]["applies_from"], rows[R2]["day_from"]) == ("2026-06-26", "header")
    assert all(r["roles"] == ["amending_act"] and r["kind"] == "forskrift" and r["other_days"] == [] for r in rows.values())
    assert (rows[R1]["forms"], rows[R2]["forms"]) == (1, 0)


def test_a_day_in_the_header_is_not_given_to_an_act_when_the_header_may_mean_another(tmp_path, monkeypatch):
    """QA on PR 983: the header named two acts, with the day after the other one."""
    two = FILES[REG].replace('<dd class="lastChangedBy">', '<dd class="lastChangedBy"><a href="forskrift/2026-05-05-900">forskrift/2026-05-05-900</a> fra 2026-06-26, ')
    monkeypatch.setitem(FILES, REG, two)
    rows = of(made(tmp_path), REG)
    assert (rows[R2]["applies_from"], rows[R2]["day_from"], rows[R2]["in_force"]) == (None, None, "2026-06-26") and rows[R1]["applies_from"] == "2027-07-01"


def test_an_act_that_says_straks_is_quoted_where_no_day_is_known_and_never_becomes_a_day(tmp_path, monkeypatch):
    """Issue #1089. R2's note gives no day and the header may mean another act; R1's note has a day."""
    two = FILES[REG].replace('<dd class="lastChangedBy">', '<dd class="lastChangedBy"><a href="forskrift/2026-05-05-900">forskrift/2026-05-05-900</a> fra 2026-06-26, ')
    monkeypatch.setitem(FILES, REG, two)
    words = "Forskriften trer i kraft straks."
    said = {"type": "announcement", "act": ACT, "announced": "2026-06-23", "at_once": [{"words": words, "law": None, "sections": None, "names_effect": False}]}
    for name, records, announced, at_once in (("said", [said], "2026-06-23", words), ("silent", [{**said, "at_once": []}], "2026-06-23", None), ("lacking", [], None, None)):
        (tmp_path / name).mkdir()
        build = made(tmp_path / name, records)
        rows = of(build, REG)
        assert (rows[R2]["applies_from"], rows[R2]["day_from"], rows[R2]["announced"], rows[R2]["at_once"]) == (None, None, announced, at_once)
        assert (rows[R1]["applies_from"], rows[R1]["announced"], rows[R1]["at_once"]) == ("2027-07-01", None, None)
        assert changedsections.ANNOUNCEMENTS in build.tables["changed_section"].sources and [c["check"] for c in build.checks if not c["passed"]] == []


@pytest.mark.parametrize(("words", "effect"), [("Forskriften trer i kraft straks med virkning fra og med inntektsåret 2026.", True), ("Vedtaket trer i kraft straks med virkning for inntektsåret 2022.", True), ("Forskriften trer i kraft straks.", False)])
def test_the_row_and_the_route_say_whether_the_sentence_names_an_effect_too(words, effect, tmp_path, monkeypatch):
    two = FILES[REG].replace('<dd class="lastChangedBy">', '<dd class="lastChangedBy"><a href="forskrift/2026-05-05-900">forskrift/2026-05-05-900</a> fra 2026-06-26, ')
    monkeypatch.setitem(FILES, REG, two)
    build = made(tmp_path, [{**SAYS_STRAKS, "at_once": [{"words": words, "law": None, "sections": None, "names_effect": effect}]}])
    rows = of(build, REG)
    assert (rows[R2]["at_once"], rows[R2]["at_once_names_effect"], rows[R1]["at_once_names_effect"]) == (words, effect, None) and [c["check"] for c in build.checks if not c["passed"]] == []
    db = sqlite3.connect(load(build.write(tmp_path / "builds"), tmp_path / "served"))
    db.row_factory = sqlite3.Row
    assert {r["section_id"]: r["at_once_names_effect"] for r in api.changed_sections_of(db) if r["document_id"] == REG} == {R1: None, R2: effect}


SAYS_STRAKS = {"type": "announcement", "act": ACT, "announced": "2026-06-23", "at_once": [{"words": "Forskriften trer i kraft straks.", "law": None, "sections": None, "names_effect": False}]}


@pytest.mark.parametrize("note", [
    f"Endret ved forskrift {ACT_LINK} (i kraft fra den tid Kongen bestemmer).",   # the note says the day is not decided
    f"Endres ved forskrift {ACT_LINK}.",   # the change is still to come
    f'Endret ved forskrift <a href="forskrift/2010-05-05-500">5 mai 2010 nr. 500</a> (endret ved forskrift {ACT_LINK}).',   # the act changed the act that changes the section
    f'Endret ved forskrift <a href="forskrift/2010-05-05-500">5 mai 2010 nr. 500</a>, jf. forskrift {ACT_LINK}.',   # the note only points to the act
])
def test_the_sentence_is_not_used_where_the_note_says_something_else(note, tmp_path, monkeypatch):
    two = FILES[REG].replace('<dd class="lastChangedBy">', '<dd class="lastChangedBy"><a href="forskrift/2026-05-05-900">forskrift/2026-05-05-900</a> fra 2026-06-26, ')
    monkeypatch.setitem(FILES, REG, two.replace(f"Tilføyd ved forskrift {ACT_LINK}.", note))
    row = of(made(tmp_path, [SAYS_STRAKS]), REG)[R2]
    assert (row["applies_from"], row["announced"], row["at_once"]) == (None, "2026-06-23", None), row


def test_packs_that_were_not_read_whole_and_words_that_do_not_say_straks_stop_the_build(tmp_path, monkeypatch):
    two = FILES[REG].replace('<dd class="lastChangedBy">', '<dd class="lastChangedBy"><a href="forskrift/2026-05-05-900">forskrift/2026-05-05-900</a> fra 2026-06-26, ')
    monkeypatch.setitem(FILES, REG, two)
    failed = lambda b: [c["check"] for c in b.checks if not c["passed"]]
    (tmp_path / "few").mkdir(), (tmp_path / "wrong").mkdir()
    assert failed(made(tmp_path / "few", [SAYS_STRAKS], fewest=2)) == ["changed sections: the packs of Lovtidend were read whole"]
    (wrong,) = failed(made(tmp_path / "wrong", [{**SAYS_STRAKS, "at_once": [{"words": "Forskriften trer i kraft 1. juli 2026.", "law": None, "sections": None, "names_effect": False}]}]))
    assert wrong.startswith("changed sections: what an act says of")


def test_a_note_on_a_chapter_is_read_and_gives_no_section_a_row(build):
    (note,) = [r for r in build.rows("regulation_change_note") if r["document_id"] == CHAPTER]
    assert (note["stands_under"], note["anchor"], note["section_id"], note["act_id"]) == ("chapter", "kapittel-1", None, ACT)
    assert of(build, CHAPTER) == {}


def test_a_regulation_whose_header_names_a_change_that_no_note_names_is_counted_and_has_no_row(build):
    assert of(build, SILENT) == {} and not [r for r in build.rows("regulation_change_note") if r["document_id"] == SILENT]
    assert {r["document_id"]: r["sections_naming_the_act"] for r in build.rows("document_change") if r["document_id"] != LAW} == {REG: 2, CHAPTER: 0, SILENT: 0}
    noted = build.notes["changed_sections"]
    assert (noted["forskrift"]["rows"], noted["forskrift"]["documents_whose_last_change_names_no_section"], noted["forskrift"]["of_them_named_in_a_note_elsewhere_in_the_document"]) == (2, 2, 1)
    assert noted["law"]["rows"] == 1 and noted["forskrift"]["day_from"] == {"note": 1, "header": 1}
    assert [c["check"] for c in build.checks if not c["passed"]] == []


def test_a_last_change_that_only_the_note_on_the_laws_title_names_is_in_the_history_with_no_section(tmp_path, monkeypatch):
    new = LAW_FILE.replace("lov/2020-06-19-77\">lov/2020-06-19-77</a> fra 2021-01-01</dd>", "lov/2025-06-20-82\">lov/2025-06-20-82</a></dd>"
                           '<dt class="miscInformation">Diverse</dt><dd class="miscInformation">Jf. lov <a href="lov/1999-01-01-1">1 jan 1999 nr. 1</a>. Lovens tittel endret ved lov '
                           '<a href="lov/2025-06-20-82">20 juni 2025 nr. 82</a> (i kraft 1 okt 2026).</dd>')
    monkeypatch.setitem(globals(), "LAW_FILE", new)
    build = made(tmp_path)
    (row,) = [r for r in build.rows("section_change") if r["stands_under"] == "title"]
    assert (row["document_id"], row["section_id"], row["anchor"], row["act_id"], row["role"]) == (LAW, None, None, "law:2025-06-20-82", "amending_act")
    assert row["note"] == "Lovens tittel endret ved lov 20 juni 2025 nr. 82 (i kraft 1 okt 2026)."
    assert build.notes["changes"]["notes_on_a_title"] == build.notes["changes"]["laws_with_a_note_on_the_title"] == 1
    noted = build.notes["changed_sections"]["law"]   # the note says nothing of the law's sections, so it is not one on a larger part of the law
    assert of(build, LAW) == {} and (noted["documents_whose_last_change_names_no_section"], noted["of_them_named_in_a_note_elsewhere_in_the_document"]) == (1, 0)
    assert [c["check"] for c in build.checks if not c["passed"]] == ["changed sections: the laws are not without a changed section"]   # the only law here


def test_the_history_of_laws_has_nothing_from_the_notes_under_regulations(build):
    assert {r["document_id"] for r in build.rows("section_change")} == {LAW}


@pytest.mark.parametrize(("note", "found"), [
    ("Endret ved forskrift 1 mars 2026 nr. 7 (i kraft 1 april 2026).", ("2026-04-01", "note", [])),
    ("Endret ved forskrift 1 mars 2026 nr. 7 (tidligere § 4).", ("2026-03-01", "header", [])),
    ("Endret ved forskrift 1 mars 2026 nr. 7 (med virkning fra 1 jan 2026).", ("2026-03-01", "header", [])),   # what it counts for is not when it is in force
    ("Endres ved forskrift 1 mars 2026 nr. 7 (i kraft fra den tid departementet bestemmer).", (None, None, [])),
    ("Endres ved forskrift 1 mars 2026 nr. 7.", (None, None, [])),
    ("Endret ved forskrift 1 mars 2026 nr. 7. Endres ved forskrift 1 mars 2026 nr. 7 (i kraft 1 jan 2028).", ("2026-03-01", "header", ["2028-01-01"])),
    ("Endret ved forskrifter 1 mars 2026 nr. 7 (i kraft 1 april 2026), 1 mars 2026 nr. 7 (i kraft 1 mai 2026).", ("2026-05-01", "note", ["2026-04-01"])),
    ("Tilføyes ved forskrift 1 mars 2026 nr. 7 (i kraft 1 jan 2027). Endres ved forskrift 1 mars 2026 nr. 7 (i kraft 1 jan 2030).", ("2027-01-01", "note", ["2030-01-01"])),
    ("Endrt ved forskrift 1 mars 2026 nr. 7 (i kraft 1 april 2026).", ("2026-04-01", "note", [])),   # a verb Lovdata has misspelt
    ("Endret ved forskrifter 1 mars 2026 nr. 77 (i kraft 1 april 2026), 1 mars 2026 nr. 7.", ("2026-03-01", "header", [])),   # nr. 77 is not nr. 7
])
def test_the_day_is_the_sections_own_and_the_headers_only_where_the_note_gives_none(note, found):
    assert day_of([note], "forskrift:2026-03-01-7", "2026-03-01", "2026-12-24") == found


@pytest.mark.parametrize(("note", "role"), [
    ("Endret ved <a href='forskrift/2010-05-05-500'>forskrifter 5 mai 2010 nr. 500</a>, " + ACT_LINK + ".", "amending_act"),
    ("Endret ved forskrift " + ACT_LINK + ".", "amending_act"), ("Endret ved vedtak " + ACT_LINK + ".", "amending_act"),
    ("Opphevet 31 des 2026, jf. forskrift " + ACT_LINK + ".", "reference"), ("Endret i " + ACT_LINK + ".", "not_read"),
])
def test_the_role_of_the_act_is_read_from_the_words_notes_under_regulations_use(note, role):
    document = document_file("SF/forskrift/2002-02-02-2", "Forskrift", header(), with_note(legal_article("1", "paragraf-1", "Tekst."), note))
    assert [(r["act_id"], r["role"]) for r in changes.last_change_notes(("f.xml", document))[1]] == [(ACT, role)]


def test_the_api_tells_laws_and_regulations_apart_and_names_the_forms(served):
    api = Api(served)
    body = get(api, "/v1/changed-sections")
    assert [r["section_id"] for r in body["data"]][:2] == [R1, R2] and body["data"][0]["resting_forms"] == [{"form_id": FORM, "title": "Melding om prøving", "owner_name": "SKATTEETATEN"}]
    page = body["page"]
    assert (page["sections"], page["laws"]["sections"], page["regulations"]["sections"]) == (3, 1, 2)
    assert page["regulations"] == {"sections": 2, "documents": 1, "with_forms": 1, "with_service_types": None, "with_duty_candidates": None, "forms": 1,
                                   "documents_with_no_section_listed": 2, "of_them_with_a_note_on_a_larger_part": 1}
    assert {r["kind"] for r in get(api, "/v1/changed-sections", "kind=law")["data"]} == {"law"} and len(get(api, "/v1/changed-sections", "kind=forskrift&on=forms")["data"]) == 1
    assert api.answer("GET", "/v1/changed-sections", "kind=x")[0] == 400
    assert len(get(api, f"/v1/documents/{REG}/changed-sections")["data"]) == 2 and get(api, f"/v1/documents/{SILENT}/changed-sections")["data"] == []


def test_a_section_or_regulation_that_is_gone_is_never_called_repealed(served):
    api = Api(served)
    assert api.answer("GET", f"/v1/documents/{GONE}/changed-sections", "")[0] == 404
    body = get(api, "/v1/changed-sections")
    assert GONE not in json.dumps(body)
    said = body["caveats"][0] + body["caveats_nb"][0]
    assert "can be gone from the pack and is then not listed" in said and "ikke dermed uendret" in said
    page = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "storting.js").read_text("utf-8")
    assert "At en paragraf eller en forskrift mangler, betyr ikke at den er opphevet." in page


@needs_node
def test_the_plain_files_answer_as_the_api_does(served, tmp_path):
    export(served, tmp_path / "dist")
    api, asked = Api(served), [("/changed-sections", {}), ("/changed-sections", {"kind": "forskrift"}), ("/changed-sections", {"kind": "law"}), ("/changed-sections", {"kind": "forskrift", "on": "forms"}), (f"/documents/{REG}/changed-sections", {})]
    answers, _ = run_reader(tmp_path / "dist", asked)
    for (route, params), answer in zip(asked, answers, strict=True):
        body = get(api, "/v1" + route, "&".join(f"{k}={v}" for k, v in params.items()))
        assert answer["ok"] and answer["body"]["data"] == body["data"] and answer["body"].get("page") == body.get("page"), route


@needs_node
def test_the_page_says_where_the_day_is_from_and_names_the_forms():
    row = {"kind": "forskrift", "day_from": "header", "applies_from": "2026-06-26", "other_days": ["2028-01-01"], "forms": 5, "service_types": 0, "duty_candidates": 0,
           "resting_forms": [{"form_id": f"f{n}", "title": f"Skjema {n}", "owner_name": "SKATTEETATEN"} for n in range(5)]}
    said = text(render('(r => { ' + ON_28_DEC_2026 + 'return el("div", {}, dayWords(r), restsOn(r)); })', row))
    assert "Noten oppgir ingen dato, så datoen er fra hodet i forskriften." in said and "Deler av endringen trer i kraft 1.1.2028." in said
    assert "5 skjemaer oppgir paragrafen som lovhjemmel" in said and "Skjema 4 (SKATTEETATEN)" in said and "Vis 2 skjemaer til" in said
    assert text(render('(r => el("div", {}, dayWords(r)))', {**row, "day_from": "note", "other_days": []})) == ""
    assert "ingen dato for når endringen gjelder fra" in text(render('(r => el("div", {}, dayWords(r)))', {**row, "day_from": None, "applies_from": None, "other_days": []}))


# Barnevernsloven § 5-1 (issue #1040): the note Lovdata's pack of 28 Dec 2026 holds under it, word for word. The header names two
# acts and does not say which its day is for, so no header day reaches the section.
BVL_5_1 = "Endret ved lov 19 juni 2026 nr. 35. Endres ved lov 19 juni 2026 nr. 35 (i kraft 1 jan 2027 iflg. res. 21 des 2026 nr. 3079)."
BVL_ACT = "law:2026-06-19-35"


def test_a_part_that_applies_on_an_unknown_day_leaves_barnevernsloven_5_1_without_a_day():
    assert day_of([BVL_5_1], BVL_ACT, None, "2026-12-28") == (None, None, ["2027-01-01"])
    # A header day that has not come is not the day of the part that applies already.
    assert day_of([BVL_5_1], BVL_ACT, "2027-01-01", "2026-12-28") == (None, None, ["2027-01-01"])


@needs_node
def test_the_page_says_that_part_of_barnevernsloven_5_1_applies_on_an_unknown_day():
    row = {"kind": "law", "applies_from": None, "day_from": None, "other_days": ["2027-01-01"]}
    said = text(render('(r => el("div", {}, el("span", {}, dayTag(r)), " ", dayWords(r)))', row))
    assert said.startswith("En del i kraft, dag ikke kjent En del av endringen er i kraft")
    assert "1.1.2027" in said and "Noten oppgir ingen dato for når endringen gjelder fra" not in said


# A chapter that is itself the section (issue #1036). The markup is cut down from Lovdata's packs of 28 Dec 2026: the heads'
# fields and the notes are word for word, the running text is shortened to a sentence.
def part(anchor: str, heading: str, inside: str, note: str | None = None) -> str:
    said = f'<article class="changesToParent">{note}</article>' if note else ""
    return f'<section class="section" data-name="{anchor}" id="{anchor}"><h2>{heading}</h2>{inside}{said}</section>'


def running(anchor: str, words: str) -> str:
    return f'<article class="legalP" id="{anchor}-ledd-1">{words}</article>'


def link(kind: str, act: str, words: str) -> str:
    return f'<a href="{kind}/{act}">{words}</a>'


ROAD, FOOD, PENSION = "forskrift:1964-07-16-3905", "forskrift:2003-12-19-1790", "law:1982-05-21-29"
CHAPTERS = {   # document -> (anchor, number) of each section the graph makes of it
    ROAD: [("kapittel-1", "kapI"), ("kapittel-2", "kapII")],
    FOOD: [("kapittel-7", "vedlegg"), ("kapittel-7-kapittel-1", "kap1")],
    PENSION: [("kapittel-2", "kapII")],
}
ROAD_FILE = document_file("SF/forskrift/1964-07-16-3905", "Forskrift om avkjørsler fra offentlig veg", header("forskrift/2019-12-13-1984", "2020-01-01"),
                          part("kapittel-1", "I", running("kapittel-1", "Anlegg av avkjørsel må ikke foretas uten etter skriftlig tillatelse av vegmyndigheten."),
                               f'Endret ved {link("forskrift", "2003-02-01-113", "forskrifter 1 feb 2003 nr. 113")}, {link("forskrift", "2019-12-13-1984", "13 des 2019 nr. 1984")} (i kraft 1 jan 2020).')
                          + part("kapittel-2", "II", running("kapittel-2", "For nye avkjørsler fra riksveg gjelder følgende:")))
FOOD_FILE = document_file("SF/forskrift/2003-12-19-1790", "Forskrift om delegering etter matloven", header("forskrift/2005-02-18-218", "2005-02-18"),
                          part("kapittel-7", "Vedlegg. Om delegering og myndighetsfordeling", running("kapittel-7", "Vedlegget forklarer delegeringen.")
                               + part("kapittel-7-kapittel-1", "1. Bakgrunn", running("kapittel-7-kapittel-1", "Matloven trådte i kraft.")),
                               f'Endret ved {link("forskrift", "2005-02-18-218", "forskrift 18 feb 2005 nr. 218")}.'))
PENSION_FILE = document_file("NL/lov/1982-05-21-29", "Lov om opphevelse av lov om pensjonsordning for åremålstilsatte",
                             '<dt class="lastChangedBy">Sist endret ved</dt><dd class="lastChangedBy"><a href="lov/2010-06-25-29">lov/2010-06-25-29</a> fra 2011-01-01</dd>'
                             '<dt class="lastChangeInForce">Ikrafttredelse av siste endring</dt><dd class="lastChangeInForce">2011-01-01</dd>',
                             part("kapittel-2", "II.", running("kapittel-2", "Full pensjon i Statens pensjonskasse skal være 8 ganger folketrygden."),
                                  f'Endret ved {link("lov", "1988-01-08-1", "lover 8 jan 1988 nr. 1")}, {link("lov", "2010-06-25-29", "25 juni 2010 nr. 29")} (ikr. 1 jan 2011).'))


@pytest.fixture(scope="module")
def chapters(tmp_path_factory) -> Build:
    tmp = tmp_path_factory.mktemp("chapters")
    nodes = []
    for document, sections in CHAPTERS.items():
        number = document.split(":")[1]
        nodes.append({"id": document, "type": document.split(":")[0], "title": "Prøving", "lov_id": number})
        for anchor, name in sections:
            nodes += [{"id": f"chapter:{number}:{anchor}", "type": "chapter", "law_id": document, "number": name, "title": name},
                      {"id": f"section:{number}:{anchor}", "type": "section", "law_id": document, "chapter_id": f"chapter:{number}:{anchor}", "number": name, "title": name, "status": "in_force"}]
    path = tmp / "graph.json"
    path.write_text(json.dumps({"nodes": nodes, "edges": []}), "utf-8")
    lovdata = dict(source="lovdata", licence="NLOD-2.0", licence_verified=True, attribution="Lovdata, NLOD 2.0")
    build = Build([Input(name="law_graph", path=str(path), **lovdata),
                   Input(name="laws_pack", path=str(pack(tmp / "laws.tar.bz2", {"nl/nl-19820521-029.xml": PENSION_FILE})), **lovdata),
                   Input(name="regulations_pack", path=str(pack(tmp / "regs.tar.bz2", {"sf/sf-19640716-3905.xml": ROAD_FILE, "del/sf-20031219-1790.xml": FOOD_FILE})), **lovdata)])
    for step in (lawgraph.run, euacts.run, changes.run, changedsections.run):
        step(build, {})
    return build


def test_a_chapter_that_is_itself_the_section_gets_its_row(chapters):
    assert set(of(chapters, ROAD)) == {"section:1964-07-16-3905:kapittel-1"}   # chapter II has no note
    (road,) = of(chapters, ROAD).values()
    assert (road["act_id"], road["applies_from"], road["day_from"]) == ("forskrift:2019-12-13-1984", "2020-01-01", "note")
    (pension,) = of(chapters, PENSION).values()
    assert (pension["section_id"], pension["applies_from"]) == ("section:1982-05-21-29:kapittel-2", "2011-01-01")
    assert {r["sections_naming_the_act"] for r in chapters.rows("document_change") if r["document_id"] in (ROAD, PENSION)} == {1}
    assert [c["check"] for c in chapters.checks if not c["passed"] and c["check"].startswith(("changes:", "changed sections:"))] == []


def test_a_note_on_a_chapter_that_holds_sections_gives_none_a_row(chapters):
    (note,) = [r for r in chapters.rows("regulation_change_note") if r["document_id"] == FOOD]
    assert (note["stands_under"], note["anchor"], note["section_id"]) == ("chapter", "kapittel-7", None)
    assert of(chapters, FOOD) == {}
    assert chapters.notes["changed_sections"]["forskrift"]["of_them_named_in_a_note_elsewhere_in_the_document"] == 1


# Bokføringsforskriften § 5-2-1 (issue #1037): the note in the pack of 28 Dec 2026, word for word.
BOOKKEEPING = ("Endret ved forskrifter 20 des 2006 nr. 1516 (i kraft 1 jan 2007), 26 mars 2010 nr. 464, 21 juni 2013 nr. 686 (i kraft 1 juli 2013), "
               "19 des 2013 nr. 1614 (i kraft 1 jan 2014). Endres ved forskrift 29 sep 2026 nr. 1933 (i kraft 1 jan 2028).")
# The page reads the reader's own date; here it is the day of the pack, so that the test says the same in 2028.
ON_28_DEC_2026 = "const Real = Date; Date = class extends Real { constructor(...a) { super(...(a.length ? a : ['2026-12-28T12:00:00Z'])); } }; "


def test_the_day_of_bokforingsforskriften_5_2_1_is_the_one_still_to_come():
    assert day_of([BOOKKEEPING], "forskrift:2026-09-29-1933", "2026-09-29", "2026-12-28") == ("2028-01-01", "note", [])


@needs_node
@pytest.mark.parametrize(("row", "said"), [
    ({"applies_from": "2028-01-01", "day_from": "note", "other_days": []}, "Trer i kraft 1.1.2028 "),
    ({"applies_from": "2026-12-28", "day_from": "note", "other_days": []}, "28.12.2026 "),   # on the day itself it applies
    ({"applies_from": "2026-07-01", "day_from": "note", "other_days": ["2026-01-01", "2027-01-01"]},
     "1.7.2026 Deler av endringen har en annen dato: 1.1.2026. Deler av endringen trer i kraft 1.1.2027. "),
    ({"applies_from": None, "day_from": None, "other_days": ["2027-01-01"]},   # barnevernsloven § 5-1
     "En del i kraft, dag ikke kjent En del av endringen er i kraft, men noten oppgir ingen dato for den. Andre deler av endringen trer i kraft 1.1.2027. "),
])
def test_the_page_marks_a_change_that_has_not_begun(row, said):
    view = "(r => { " + ON_28_DEC_2026 + 'return el("div", {}, el("span", {}, dayTag(r)), " ", dayWords(r)); })'
    assert text(render(view, {"kind": "forskrift", **row})) == said


# The day of effect (issue #1091): the notes from Lovdata's packs of 28 Dec 2026, word for word. Yrkessykdomsforskriften § 1 (forskrift 1997-03-11-220),
# and the wording of the suppleringsskatt notes (forskrift 2024-03-26-541).
YRKESSYKDOM = ("Endret ved forskrifter 28 juli 1997 nr. 902, 7 april 2020 nr. 726 (med virkning fra 1 mars 2020), "
               "21 des 2026 nr. 3144 (med virkning fra 1 jan 2027).")
STRAKS = "Endret ved forskrift 21 des 2026 nr. 3194 (i kraft straks med virkning fra 1 jan 2027)."
INCOME_YEAR = ("Endret ved forskrift 21 des 2026 nr. 3194 (i kraft straks med virkning fra og med inntektsåret 2025, "
               "for regnskapsår som begynner etter 31 des 2024).")
YRKE_ACT, SKATT_ACT = "forskrift:2026-12-21-3144", "forskrift:2026-12-21-3194"


@pytest.mark.parametrize(("note", "act", "effect"), [
    (YRKESSYKDOM, YRKE_ACT, (["2027-01-01"], [])),
    (STRAKS, SKATT_ACT, (["2027-01-01"], [])),
    (INCOME_YEAR, SKATT_ACT, ([], ["i kraft straks med virkning fra og med inntektsåret 2025, for regnskapsår som begynner etter 31 des 2024"])),
    (f"Tilføyd ved forskrift {ACT_LINK.split('>')[1].split('<')[0]}.", ACT, ([], [])),
    ("Endret ved forskrift 23 juni 2026 nr. 1239 (i kraft 1 sep 2026 med virkning fra 1 mai 2026 og 1 jan 2027).", "forskrift:2026-06-23-1239", (["2026-05-01", "2027-01-01"], [])),
])
def test_the_day_of_effect_is_read_apart_from_the_day_of_entry_into_force(note, act, effect):
    assert effect_of([note], act) == effect
    assert day_of([note], act, "2026-12-21", "2026-12-28")[:2] in (("2026-12-21", "header"), ("2026-09-01", "note"))   # the effect moves no day


@needs_node
@pytest.mark.parametrize(("note", "act", "said"), [
    (YRKESSYKDOM, YRKE_ACT, "Noten sier at endringen har virkning fra 1.1.2027. Datoen 21.12.2026 er fra hodet i forskriften. "),
    (STRAKS, SKATT_ACT, "Noten sier at endringen har virkning fra 1.1.2027. Datoen 21.12.2026 er fra hodet i forskriften. "),
    (INCOME_YEAR, SKATT_ACT, "Noten sier om virkningen: «i kraft straks med virkning fra og med inntektsåret 2025, for regnskapsår som begynner etter 31 des 2024». "
                             "Datoen 21.12.2026 er fra hodet i forskriften. "),
    ("Endret ved forskrift 21 des 2026 nr. 3144.", YRKE_ACT, "Noten oppgir ingen dato, så datoen er fra hodet i forskriften. "),
])
def test_the_page_never_says_no_date_where_the_note_gives_a_day_of_effect(note, act, said):
    effect_from, effect_words = effect_of([note], act)
    row = {"kind": "forskrift", "applies_from": "2026-12-21", "day_from": "header", "other_days": [], "effect_from": effect_from, "effect_words": effect_words}
    assert text(render("(r => el(\"div\", {}, dayWords(r)))", row)) == said


@needs_node
def test_the_list_quotes_straks_with_the_day_it_was_announced_and_leads_to_the_announcement():
    """Issue #1089. The day of the announcement is never told as the day the change applies from, and a row with none has no tag."""
    row = {"kind": "law", "act_href": "lov/2026-06-19-35", "applies_from": None, "day_from": None, "other_days": [], "announced": "2026-06-19", "at_once": "Endringen i barnevernsloven § 13-4 trer i kraft straks."}
    view = 'r => el("div", {}, dayTag(r), dayWords(r), announcementLink(r))'
    shown = render(f"({view})", row)
    assert text(shown) == ("Noten oppgir ingen dato for når endringen gjelder fra. Endringen ble kunngjort 19.6.2026 med ordene «Endringen i barnevernsloven § 13-4 trer i kraft straks.» "
                           " Les kunngjøringen i Norsk Lovtidend.")
    assert "https://lovdata.no/dokument/LTI/lov/2026-06-19-35" in json.dumps(shown)
    assert text(render(f"({view})", {**row, "announced": None, "at_once": None})).endswith("Kunngjøringen er ikke i dataene våre, så datoen mangler. ")


@needs_node
@pytest.mark.parametrize("words", ["Forskriften trer i kraft straks med virkning fra og med inntektsåret 2026.", "Vedtaket trer i kraft straks med virkning for inntektsåret 2022."])
def test_the_note_on_an_effect_stands_after_the_whole_sentence(words):
    row = {"kind": "forskrift", "act_href": "forskrift/2025-12-22-2862", "applies_from": None, "day_from": None, "other_days": [], "announced": "2025-12-23", "at_once": words, "at_once_names_effect": True}
    note = "Merk: Den samme setningen sier også hva endringen har virkning for, eller fra når."
    assert f"«{words}» {note}" in text(render('(r => el("div", {}, dayWords(r)))', row))
    assert "Merk:" not in text(render('(r => el("div", {}, dayWords(r)))', {**row, "at_once": "Forskriften trer i kraft straks.", "at_once_names_effect": False}))


@needs_node
@pytest.mark.parametrize(("effect", "before", "noted"), [
    ({}, "Noten oppgir ingen dato for når endringen gjelder fra. ", True), ({"effect_from": [], "effect_words": []}, "Noten oppgir ingen dato for når endringen gjelder fra. ", True),
    ({"effect_from": [], "effect_words": ["i kraft straks med virkning fra inntektsåret 2026"]}, "Noten sier om virkningen: «i kraft straks med virkning fra inntektsåret 2026». ", False),   # Svalbardskatteforskriften § 5
    ({"effect_from": ["2026-01-01"], "effect_words": []}, "Noten sier at endringen har virkning fra 1.1.2026. ", False)])
def test_the_note_on_an_effect_is_left_out_where_the_note_already_tells_of_it(effect, before, noted):
    words = "Forskriften trer i kraft straks med virkning fra og med inntektsåret 2026."
    row = {"kind": "forskrift", "act_href": "forskrift/2025-12-22-2862", "applies_from": None, "day_from": None, "other_days": [], "announced": "2025-12-23", "at_once": words, "at_once_names_effect": True, **effect}
    assert text(render('(r => el("div", {}, dayWords(r)))', row)).strip() == (f"{before}Endringen ble kunngjort 23.12.2025 med ordene «{words}»"
                                                                       + (" Merk: Den samme setningen sier også hva endringen har virkning for, eller fra når." if noted else ""))


@needs_node
def test_a_day_of_effect_and_an_act_that_says_straks_stand_together_without_saying_no_date():
    """Issues #1091 and #1089 on one row: the note's day of effect, then the act's own sentence. Neither becomes the day of entry into force."""
    row = {"kind": "law", "applies_from": None, "day_from": None, "other_days": [], "effect_from": ["2027-01-01"], "effect_words": [],
           "announced": "2026-12-21", "at_once": "Loven trer i kraft straks."}
    view = "(r => el(\"div\", {}, dayWords(r)))"
    assert text(render(view, row)) == "Noten sier at endringen har virkning fra 1.1.2027. Endringen ble kunngjort 21.12.2026 med ordene «Loven trer i kraft straks.» "
    assert text(render(view, {**row, "announced": None, "at_once": None})) == "Noten sier at endringen har virkning fra 1.1.2027. Vi vet ikke når endringen trer i kraft. "


# Short forms that give no "virkning" (QA on #1176), each bracket as the packs of 28 Dec 2026 have it for the last act.
@pytest.mark.parametrize("said", ["gjeld berre medhjelparoppdrag gitt etter 9 april 2010", "fra vårsemesteret 2011", "fom inntektsåret 2015", "f o m inntektsåret 2015",
                                  "fra inntektsåret 2025"])
def test_a_short_form_of_when_it_has_effect_is_quoted(said):
    assert effect_of([f"Endret ved forskrift {ACT_LINK.split('>')[1].split('<')[0]} ({said})."], ACT) == ([], [said])


@pytest.mark.parametrize("said", ["fra den tid Kongen bestemmer", "i kraft fra den tid Kongen bestemmer", "tidligere § 4", "fra 1 jan 2020", "fra og med 1 jan 2020", "fom 1 jan 2007",
                                  "f o m 6 okt 2011"])
def test_a_day_that_is_not_decided_and_a_bracket_about_something_else_are_no_effect(said):
    assert effect_of([f"Endret ved forskrift {ACT_LINK.split('>')[1].split('<')[0]} ({said})."], ACT) == ([], [])
