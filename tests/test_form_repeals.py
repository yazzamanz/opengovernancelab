"""The act that repeals a legal basis a form states (issue #1014): whose words are shown, and when nothing is said of a repeal.

The words are Lovdata's own: statistikkloven § 22 as it stands today, and the announcements in Norsk Lovtidend."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest

from ogl_publish.api import FORMS_REPEALS, Api
from ogl_publish.build import Build, Input
from ogl_publish.export import export
from ogl_publish.steps import formrepeals as step
from ogl_publish.store import load
from ogl_publish.tables import Column, Table

from test_portal_reader import NODE, ROOT, run_reader
from test_publish import FORM, LAW, LOVTIDEND, S1, make_build

NEW, OLD = "law:2019-06-21-32", "law:1989-06-16-54"
TITLE = "Lov om offisiell statistikk og Statistisk sentralbyrå (statistikkloven)"
SECTION_22 = ("(1) Loven trer i kraft fra den tiden Kongen bestemmer. Fra samme tid oppheves lov 16. juni 1989 nr. 54 om offisiell statistikk og Statistisk Sentralbyrå. "
              "Kongen kan sette i kraft de ulike bestemmelsene i loven til forskjellig tid.\n(2) Departementet kan gi overgangsbestemmelser.")
ANNOUNCED = "Følgende lov oppheves: Lov 16. juni 1989 nr. 54 om offisiell statistikk og Statistisk Sentralbyrå (statistikkloven)."
LOCAL = "forskrift:1993-04-02-268"   # a local regulation: no act was read that repeals it

DOCUMENT = Table(name="document", description="d", key=("id",), columns=tuple(Column(n) for n in ("id", "title", "short_title", "date_in_force_raw", "in_force_state")))
SECTION = Table(name="section", description="s", key=("id",), columns=tuple(Column(n) for n in ("id", "document_id", "number", "text", "lovdata_url")))
LINK = Table(name="form_link", description="l", key=("id",), columns=(Column("id"), Column("form_id"), Column("to_document_id"), Column("in_build", "boolean")))


def repeal(document: str, act: str, words: str, how: str = "sentence", begins: str | None = "Kongen bestemmer", title: str = TITLE) -> dict:
    return {"type": "repeal", "document": document, "act": act, "act_title": title, "how": how, "words": words, "date_in_force_raw": begins}


def pack(path: Path, files: dict[str, str]) -> str:
    """A pack of current law with each file's markup under <main>, as Lovdata's files have it."""
    with tarfile.open(path, "w:bz2") as archive:
        for name, main in files.items():
            body = f"<html><header></header><main>{main}</main></html>".encode()
            info = tarfile.TarInfo(name)
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
    return str(path)


def made(tmp_path: Path, repeals: list[dict], stated: list[str], state: str = "in_force", begins: str = "2019-11-01, 2020-01-01, 2021-01-01", text: str = SECTION_22, markup: str = "") -> Build:
    path = tmp_path / "repeals.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in repeals), "utf-8")
    packs = {"laws_pack": pack(tmp_path / "laws.tar.bz2", {"nl/nl-20190621-032.xml": markup} if markup else {}), "regulations_pack": pack(tmp_path / "regulations.tar.bz2", {})}
    build = Build([Input(name=name, path=packs.get(name, str(path)), **LOVTIDEND) for name in step.FORM_BASIS_REPEAL.sources])
    build.add(DOCUMENT, [{"id": NEW, "title": TITLE, "short_title": "Statistikkloven", "date_in_force_raw": begins, "in_force_state": state}])
    build.add(SECTION, [{"id": "section:2019-06-21-32:kapittel-6-paragraf-2", "document_id": NEW, "number": "22", "text": text, "lovdata_url": "https://lovdata.no/lov/2019-06-21-32/§22"}])
    build.add(LINK, [{"id": f"link:{n}", "form_id": f"service:brreg:{n}", "to_document_id": d, "in_build": d == NEW} for n, d in enumerate(stated)])
    step.run(build, {})
    assert [c for c in build.checks if not c["passed"]] == []
    return build


def test_the_words_are_those_of_the_section_as_it_stands_today(tmp_path):
    build = made(tmp_path, [repeal(OLD, NEW, ANNOUNCED)], [OLD, OLD, LOCAL, NEW])
    [row] = build.rows("form_basis_repeal")
    assert row["words"] == "Fra samme tid oppheves lov 16. juni 1989 nr. 54 om offisiell statistikk og Statistisk Sentralbyrå."
    assert (row["document_id"], row["act_id"], row["act_in_build"], row["section_id"]) == (OLD, NEW, True, "section:2019-06-21-32:kapittel-6-paragraf-2")
    assert row["act_in_force_on"] is None   # the header names three days, and which of them the repeal has is not known
    assert row["review_status"] == "unreviewed"
    assert {k: v for k, v in build.notes["form_basis_repeals"].items() if k != "is"} == {"documents_outside_the_packs": 2, "with_an_act_that_repeals_them": 1, "with_the_words_in_current_law": 1, "forms": 2}


@pytest.mark.parametrize("name", ['<a href="lov/1989-06-16-54">{}</a>.', "<i>{}</i>.", '{}<sup class="footnotereference">1</sup>.'])
def test_a_space_that_the_joining_of_the_markup_made_is_gone(tmp_path, name):
    """The law graph joins the pieces of a section's text with a space; the act's file has none before the full stop (issue #1513)."""
    cited = "lov 16. juni 1989 nr. 54 om offisiell statistikk"
    markup = f'<article class="legalP">Fra samme tid oppheves {name.format(cited)}</article>'
    [row] = made(tmp_path, [repeal(OLD, NEW, ANNOUNCED)], [OLD], text=f"Fra samme tid oppheves {cited} .", markup=markup).rows("form_basis_repeal")
    assert (row["words"], row["section_id"] is not None) == (f"Fra samme tid oppheves {cited}.", True)


def test_a_space_the_act_itself_has_is_kept():
    words = "Lov A oppheves , og lov B ; og lov C ."
    assert step.as_the_act_has_it(words, "Lov A oppheves , og lov B; og lov C .") == "Lov A oppheves , og lov B; og lov C ."
    assert step.as_the_act_has_it(words, "Noe helt annet.") == words   # the place is not found: nothing is changed
    assert step.as_the_act_has_it("… oppheves lov C .", "Fra nå oppheves lov C.") == "… oppheves lov C."


def test_words_that_no_longer_stand_in_the_act_are_read_from_lovtidend(tmp_path):
    [row] = made(tmp_path, [repeal(OLD, NEW, ANNOUNCED)], [OLD], begins="2021-01-01", text="Fra samme tid oppheves: – – –").rows("form_basis_repeal")
    assert (row["words"], row["section_id"], row["act_in_force_on"]) == (ANNOUNCED, None, "2021-01-01")


def test_an_act_that_only_repeals_is_told_from_lovtidend_with_its_own_day(tmp_path):
    act, words = "forskrift:2022-12-13-2162", "Forskrift 17. desember 2008 nr. 1502 til lov om toll og vareførsel (tollforskriften) oppheves."
    [row] = made(tmp_path, [repeal("forskrift:2008-12-17-1502", act, words, begins="2023-01-01", title="Forskrift om oppheving av tollforskriften")], ["forskrift:2008-12-17-1502"]).rows("form_basis_repeal")
    assert (row["act_id"], row["act_in_build"], row["section_id"], row["words"], row["act_in_force_on"]) == (act, False, None, words, "2023-01-01")


@pytest.mark.parametrize(("repeals", "stated", "state"), [
    ([repeal(OLD, NEW, ANNOUNCED)], [LOCAL], "in_force"),                                   # nothing says that it is repealed
    ([repeal(OLD, NEW, ANNOUNCED)], [OLD], "not_in_force"),                                 # the act has not begun
    ([repeal("law:1993-06-11-0", NEW, "Lov 11. juni 1993 oppheves.")], ["law:1993-06-11-0"], "in_force"),   # the link has no number: several acts can have the day
    ([repeal("law:1989-06-16-5", NEW, "Lov 16. juni 1989 nr. 5 oppheves.")], [OLD], "in_force"),           # another act of the same day
])
def test_nothing_is_said_of_a_repeal_without_words_for_this_very_document(tmp_path, repeals, stated, state):
    assert made(tmp_path, repeals, stated, state=state).rows("form_basis_repeal") == []


def test_words_in_current_law_go_before_a_newer_act_that_stands_only_in_lovtidend(tmp_path):
    [row] = made(tmp_path, [repeal(OLD, NEW, ANNOUNCED), repeal(OLD, "law:2024-01-01-1", "Lov 16. juni 1989 nr. 54 oppheves.")], [OLD]).rows("form_basis_repeal")
    assert row["act_id"] == NEW


def test_no_half_word_is_shown_at_a_cut():
    text = "Forskriften trer i kraft 1. januar 2025. Fra 1. januar 2025 oppheves forskrift 4. juni 1997 nr. 589 om praksis."
    assert step.whole_words(text, "anuar 2025 oppheves forskrift 4. juni 1997 nr. 589 om praksis.") == "… 2025 oppheves forskrift 4. juni 1997 nr. 589 om praksis."
    assert step.whole_words(text, "Fra 1. januar 2025 oppheves forskrift 4. juni 1997 nr. 589 om prak") == "Fra 1. januar 2025 oppheves forskrift 4. juni 1997 nr. 589 om …"
    assert step.whole_words(text, text) == text and step.whole_words(text, "Følgende oppheves: a. forskrift") == "Følgende oppheves: a. forskrift"


# --- the answers and the files --------------------------------------------------------------------------------------

STATED = "law:1985-06-21-78"   # what the form of the tests' own build states and the build does not have


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("form-repeals")
    build = make_build(tmp)
    build.inputs.append(Input(name=step.INPUT, path=str(ROOT / "LICENSE"), **LOVTIDEND))
    build.input_sha256[step.INPUT] = "0" * 64
    build.add(step.FORM_BASIS_REPEAL, [{"document_id": STATED, "act_id": LAW, "act_title": "Lov om prøving", "act_in_build": True, "section_id": S1, "words": "Lov 21. juni 1985 nr. 78 oppheves.", "act_in_force_on": None, "review_status": "unreviewed"}])
    database = load(build.write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist", ROOT / "site" / "portal")
    return database, tmp / "dist"


@pytest.mark.skipif(NODE is None, reason="node is needed to run the page's own reader")
def test_the_routes_and_the_files_say_the_same_of_a_repealed_basis_and_nothing_of_the_others(built):
    database, dist = built
    asks = [("/form-links", {"limit": 200}), ("/forms-not-in-packs", {"limit": 200}), (f"/forms/{FORM}", {}), (f"/documents/{LAW}/forms", {"limit": 200})]
    answers, _ = run_reader(dist, asks)
    for (path, params), mine in zip(asks, answers):
        theirs = json.loads(json.dumps(Api(database).answer("GET", "/v1" + path, "&".join(f"{k}={v}" for k, v in params.items()))[1]))
        assert {k: mine["body"][k] for k in ("data", "caveats", "statements")} == {k: theirs[k] for k in ("data", "caveats", "statements")}, path
    links, outside, form, inside = (a["body"] for a in answers)
    assert {r["to_document_id"] for r in links["data"] if r["repeal"]} == {STATED} and len(links["data"]) > 1
    said = outside["data"][0]["repeal"]
    assert (said["act_id"], said["section_id"], said["words"], said["act_in_build"], said["review_status"]) == (LAW, S1, "Lov 21. juni 1985 nr. 78 oppheves.", True, "unreviewed") and said["section_number"] and "lovdata_url" in said
    assert [bool(r["repeal"]) for r in form["data"]["legal_basis"]] == [r["to_document_id"] == STATED for r in form["data"]["legal_basis"]]
    assert all(FORMS_REPEALS in a["caveats"] and step.INPUT in {p["input"] for p in a["provenance"]} for a in (links, outside, form))
    assert FORMS_REPEALS not in inside["caveats"] and all(r["repeal"] is None for r in inside["data"])


def test_a_build_without_repeals_answers_as_before(tmp_path):
    answer = Api(load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")).answer("GET", "/v1/forms-not-in-packs", "")[1]
    assert [r["repeal"] for r in answer["data"]] == [None] and FORMS_REPEALS not in answer["caveats"]


def test_a_list_after_the_verb_gives_each_act_its_own_words():
    """Særavgiftsloven 2026 § 26-1: the verb stands before what Lovdata marks, and the three laws in a list inside it."""
    from lovtidend.repeals import read_act
    item = "<li><article>lov {} om {}</article></li>".format
    markup = ('<main><article class="legalP">Loven trer i kraft fra det tidspunkt Kongen bestemmer. Fra samme tidspunkt oppheves</article><article class="document-change">'
              '<article class="change" data-repeal-part="lov/1933-05-19-11 lov/1959-06-19-2"><ul>' + item("19. mai 1933 nr. 11", "særavgifter") + item("19. juni 1959 nr. 2", "båter")
              + '</ul></article></article></main>')
    said = {r["document"]: r["words"] for r in read_act("law:2026-06-19-41", markup)}
    before = "Loven trer i kraft fra det tidspunkt Kongen bestemmer. Fra samme tidspunkt oppheves "
    assert said == {"law:1933-05-19-11": before + "lov 19. mai 1933 nr. 11 om særavgifter", "law:1959-06-19-2": before + "lov 19. juni 1959 nr. 2 om båter"}


def test_words_that_do_not_repeal_are_not_put_before_the_marked_act():
    from lovtidend.repeals import read_act
    markup = '<main><p>Loven gjelder straks.</p><article class="change" data-repeal-part="lov/1933-05-19-11"><p>lov 19. mai 1933 nr. 11</p></article></main>'
    assert [r["words"] for r in read_act("law:2026-06-19-41", markup)] == ["lov 19. mai 1933 nr. 11"]
