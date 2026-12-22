"""Bufdir's documents in the shared table of rundskriv, and on a section's page (issue #152). No packs, no network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bufdir import documents
from ogl_publish import api, privacy
from ogl_publish.build import Build, Input
from ogl_publish.modeltext import Sources
from ogl_publish.ownnames import own_names
from ogl_publish.portal import page as portal_page
from ogl_publish.steps import rundskrivcomments as step

from test_bufdir import CIRCULAR, CIRCULAR_PAGE, GUIDE, GUIDE_PAGE, LETTER, LETTER_PAGE
from test_portal_reader import ROOT
from test_rundskriv_comments_portal import find, needs_node, render, text

NEW, KOMMUNE, FOSTER, RIGHTS = "law:2021-06-18-97", "law:2018-06-22-83", "forskrift:2023-10-13-1632", "forskrift:2022-12-20-2358"


def act(key: str, title: str, short: str | None, begins: str) -> dict:
    return {"id": key, "kind": key.split(":")[0], "lov_id": key.split(":")[1], "title": title, "short_title": short, "valid_from": begins, "date_in_force_raw": begins,
            "in_force_state": "in_force", "in_force_as_of": "2026-12-21"}


ACTS = [act(NEW, "Lov om barnevern (barnevernsloven)", "Barnevernsloven – bvl", "2023-01-01"),
        act(KOMMUNE, "Lov om kommuner og fylkeskommuner (kommuneloven)", "Kommuneloven – koml", "2019-10-28"),
        act(FOSTER, "Forskrift om fosterhjem", None, "2024-01-01"), act(RIGHTS, "Forskrift om barns rettigheter i barnevernsinstitusjon", None, "2023-01-01")]
SECTIONS = [{"id": f"section:{d.split(':')[1]}:paragraf-{n}", "document_id": d, "number": n, "ordinal": i}
            for i, (d, n) in enumerate([(NEW, "1-3"), (NEW, "1-8"), (NEW, "12-5"), (NEW, "2-1"), (KOMMUNE, "25-1"), (FOSTER, "5"), (RIGHTS, "2")])]


BINDING = "<p>Rundskriv og veiledere er bindende for barnevernstjenesten, jf. barnevernsloven § 1-3.</p>"


def build_of(tmp_path: Path, guides: list[tuple[str, str]], letters: list[tuple[str, str]], not_read: tuple[dict, ...] = ()) -> Build:
    inputs = []
    for publisher, pages in ((step.BUFDIR, guides), (step.BUFDIR_STATEMENTS, letters)):
        path = tmp_path / f"{publisher.input}.jsonl"
        records = [documents.read_page(markup, address) for markup, address in pages]
        path.write_text("".join(json.dumps({**r, "publisher_notice_read": "2026-12-22" if r["publisher_notice"] else None}, ensure_ascii=False) + "\n" for r in records)
                        + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in not_read if (r["list"] == "tolkningsuttalelser") == publisher.letters), "utf-8")
        inputs.append(Input(name=publisher.input, path=str(path), source=publisher.source, licence=publisher.licence, licence_verified=publisher.licence_verified,
                            attribution=publisher.attribution))
    build = Build(inputs)
    build._rows.update(document=ACTS, section=SECTIONS, section_change=[])
    step.run(build, {"fewest_guidance_pages": 1, "fewest_guidance_rows": 1})
    return build


@pytest.fixture()
def built(tmp_path: Path) -> Build:
    build = build_of(tmp_path, [(GUIDE_PAGE, GUIDE), (CIRCULAR_PAGE, CIRCULAR)], [(LETTER_PAGE, LETTER)])
    assert not [c for c in build.checks if not c["passed"]]
    return build


def rows(build: Build) -> dict[tuple[str, str], dict]:
    return {(r["rundskriv"], r["section_id"].split(":", 1)[1]): r for r in build.rows("rundskriv_comment")}


def test_a_document_is_tied_to_the_sections_it_names_with_its_own_facts(built):
    row = rows(built)["saksbehandlingsrundskrivet", "2021-06-18-97:paragraf-1-3"]
    assert (row["rundskriv_title"], row["document_kind"], row["published"], row["last_changed"]) == ("Barnevernsrundskrivet", "rundskriv", "2023-03-30", "2026-04-16")
    assert row["section_url"] == CIRCULAR + "#heading-contentlink-4252" and row["heading"] == "42.5 Valg av fosterhjem" and row["issuer"] == "Bufdir"
    assert row["comment"] is None and step.BUFDIR.licence is None and step.BUFDIR.licence_verified is False   # no licence is stated: the text stays with Bufdir


def test_the_guide_on_the_act_of_1992_is_not_tied_to_the_act_of_2021(built):
    names = {section for name, section in rows(built) if name.startswith("veileder_internkontroll")}
    assert names == {"2018-06-22-83:paragraf-25-1"}   # kommuneloven, and not barnevernsloven § 2-1
    assert built.notes["guidance"]["bufdir_documents"]["places_not_tied"]["document_not_in_build"] == 2


def test_a_letter_is_read_as_it_was_on_its_own_date(built):
    row = rows(built)["51377-2-2023", "2021-06-18-97:paragraf-12-5"]
    assert (row["published"], row["last_changed"], row["document_kind"]) == ("2023-11-21", None, "tolkningsuttalelse")   # it gives no date of change, and none is made up


def test_no_words_of_a_letter_are_published_but_its_title_and_citation(tmp_path):
    guide, letter = (page.replace("</main>", BINDING + "</main>") for page in (CIRCULAR_PAGE, LETTER_PAGE))
    build = build_of(tmp_path, [(guide, CIRCULAR)], [(letter, LETTER)])
    said = {r["input"]: r["binding_words"] for r in build.rows("rundskriv_comment")}
    assert said["bufdir_documents"].startswith("Rundskriv og veiledere er bindende") and said["bufdir_statements"] is None   # a letter may be about a person's case
    for row in (r for r in build.rows("rundskriv_comment") if r["input"] == "bufdir_statements"):
        assert row["heading"] == row["rundskriv_title"] and "Det rettslige grunnlaget" not in json.dumps(row, ensure_ascii=False)
    assert not [c for c in build.checks if not c["passed"]]
    assert step.words_that_may_not_be_shown([{**row, "binding_words": "En setning."}]) == [row["id"]]   # and a hard check holds it


def test_the_notes_say_the_letters_are_here(built):
    notes = built.notes["guidance"]
    assert "letters of interpretation" not in notes["bufdir_documents"]["what_is_not_here"]
    assert notes["bufdir_statements"]["documents"] == 1 and "the words of the letters" in notes["bufdir_statements"]["what_is_not_here"]


def test_the_publishers_own_notice_is_kept_word_for_word_with_the_day_it_was_read(built):
    row = rows(built)["veileder_internkontroll_for_kommunens_barnevernstjeneste", "2018-06-22-83:paragraf-25-1"]
    assert row["publisher_notice"].split("\n") == ["Innholdet på denne siden kan være utdatert",
                                                   "Innholdet er ikke oppdatert i henhold til ny barnevernslov som trådte i kraft 1. januar 2023."]
    assert row["publisher_notice_read"] == "2026-12-22" and row["publisher_status"] is None
    assert built.notes["guidance"]["bufdir_documents"]["documents_with_a_notice_of_the_publishers_own"] == ["Internkontroll for kommunens barnevernstjeneste - en veileder"]


def test_a_short_name_is_read_where_the_document_explains_it(built):
    assert rows(built)["saksbehandlingsrundskrivet", "2023-10-13-1632:paragraf-5"]["cited_as"] == "fosterhjemsforskriften § 5"
    sources = Sources.of(ACTS, SECTIONS)
    here = {"name": "rettighetsforskriften", "before": "Se forskrift om barns rettigheter i barnevernsinstitusjon av 20. desember 2022"}
    older = {"name": "rettighetsforskriften", "before": "forskrift om rettigheter og bruk av tvang under opphold i barneverninstitusjon"}
    assert own_names([here], sources) == {"rettighetsforskriften": RIGHTS}
    assert own_names([older], sources) == {} and own_names([here, older], sources) == {}   # an act not in the data, and one name for two acts


@needs_node
def test_the_section_page_quotes_the_notice_and_names_no_kind_the_title_does_not_say(built):
    [row] = [r for r in built.rows("rundskriv_comment") if r["publisher_notice"]]
    body = {"data": [row], "caveats": [], "caveats_nb": [], "provenance": [{"input": "bufdir_documents", "attribution": step.BUFDIR.attribution, "licence": None, "licence_verified": False}],
            "statements": {}}
    shown = render("guidanceBlock", body)
    words = text(shown)
    assert "Bufdir skriver øverst på siden, om dokumentet er oppdatert: " in words and "(lest 22.12.2026)" in words and "datert 2.3.2022" in words
    assert [text(q) for q in find(shown, "q")] == row["publisher_notice"].split("\n")
    assert "utgiveren kaller det «veileder»" in words
    words = text(render("guidanceBlock", {**body, "data": [{**row, "document_kind": None, "publisher_notice": None}]}))
    assert "kaller det" not in words and "null" not in words and "skriver øverst" not in words


@needs_node
def test_the_letters_stand_in_the_block_for_tolkningsuttalelser(built):
    row = rows(built)["51377-2-2023", "2021-06-18-97:paragraf-12-5"]
    guide = rows(built)["saksbehandlingsrundskrivet", "2021-06-18-97:paragraf-1-3"]
    source = {"attribution": step.BUFDIR.attribution, "licence": None, "licence_verified": False}
    body = {"data": [guide, row], "caveats": [], "caveats_nb": [], "statements": {}, "provenance": [{"input": i, **source} for i in ("bufdir_documents", "bufdir_statements")]}
    words = text(render("commentsBlock", body))
    assert "Rundskriv og veiledere som nevner paragrafen (1)" in words and "Tolkningsuttalelser som nevner paragrafen (1)" in words and "21.11.2023" in words


NOT_READ = ({"id": "bufdir:veiledere-og-retningslinjer:x", "list": "veiledere-og-retningslinjer", "document_url": "https://www.bufdir.no/fagstotte/produkter/x/",
             "document_title": "Samværsveilederen", "left_out": "no_answer"},
            {"id": "bufdir:veiledere-og-retningslinjer:y", "list": "veiledere-og-retningslinjer", "document_url": "https://www.bufdir.no/fagstotte/produkter/y/",
             "document_title": None, "left_out": "moved"})


class Database:
    """Only what ``comments_not_read`` asks a database for: the build's manifest."""

    def __init__(self, notes: dict) -> None:
        self.notes = notes

    def execute(self, sql: str):
        return self

    def fetchone(self):
        return [json.dumps({"notes": self.notes})]


def test_the_build_and_the_page_say_which_pages_were_not_read(tmp_path):
    build = build_of(tmp_path, [(GUIDE_PAGE, GUIDE)], [(LETTER_PAGE, LETTER)], NOT_READ)
    assert not [c for c in build.checks if not c["passed"]]
    notes = build.notes["guidance"]
    assert notes["bufdir_documents"]["documents"] == 1    # a page that was not read is no document of the build
    assert notes["bufdir_documents"]["pages_not_read"] == [
        {"title": "Samværsveilederen", "document_url": NOT_READ[0]["document_url"], "reason": "no_answer"},
        {"title": None, "document_url": NOT_READ[1]["document_url"], "reason": "moved"}]
    assert notes["bufdir_statements"]["pages_not_read"] == []
    assert not list(privacy.value_faults("data/build.json", build.notes))    # or the build stops on the very night a page fails
    [(english, norwegian)] = api.comments_not_read(Database(build.notes)).items()   # one source with pages not read: one caveat
    assert norwegian == ("2 av sidene på listen over rundskriv og veiledere fra Bufdir kunne ikke leses da dataene ble hentet, og mangler derfor her: "
                         "Samværsveilederen; https://www.bufdir.no/fagstotte/produkter/y/. Det sier ingenting om dokumentene selv.")
    assert english.startswith("2 of the pages on Bufdir's list of rundskriv and guides could not be read") and "Samværsveilederen" in english
    for word in ("opphev", "fjernet", "utgått", "utdatert", "repealed", "withdrawn", "removed", "gone"):
        assert word not in (english + norwegian).lower()
    assert api.comments_not_read_short(Database(build.notes)) == {english: "2 av sidene fra Bufdir kunne ikke leses og mangler her; det sier ingenting om dem."}


def test_nothing_is_said_when_every_page_was_read_and_a_long_list_is_counted(built):
    assert api.comments_not_read(Database(built.notes)) == {} and api.comments_not_read(Database({})) == {}
    many = {"guidance": {"bufdir_statements": {"issuer": "Bufdir", "pages_not_read": [{"title": f"Brev {n}", "document_url": "a", "reason": "moved"} for n in range(12)]}}}
    [norwegian] = api.comments_not_read(Database(many)).values()
    assert norwegian.startswith("12 av sidene på listen over tolkningsuttalelser fra Bufdir") and "Brev 9; og 2 til." in norwegian and "Brev 10" not in norwegian
    [short] = api.comments_not_read_short(Database(many)).values()
    assert short.startswith("12 av tolkningsuttalelsene fra Bufdir") and len(short.split()) <= 20


@needs_node
def test_the_caveat_stands_on_the_section_and_on_the_law(built):
    [caveat] = api.comments_not_read(Database({"guidance": {"bufdir_documents": {"issuer": "Bufdir", "pages_not_read": [{"title": "Samværsveilederen", "document_url": "a", "reason": "moved"}]}}})).values()
    row = {**rows(built)["saksbehandlingsrundskrivet", "2021-06-18-97:paragraf-1-3"], "section_number": "1-3", "section_title": "Barnets beste"}
    body = {"data": [row], "caveats": ["x"], "caveats_nb": [caveat], "statements": {},
            "provenance": [{"input": "bufdir_documents", "attribution": step.BUFDIR.attribution, "licence": None, "licence_verified": False}]}
    for view in ("commentsBlock", "commentedSections"):
        assert caveat in text(render(view, body)), view


@needs_node
def test_a_section_with_no_document_says_that_a_page_was_not_read(built):
    notes = {"guidance": {"bufdir_documents": {"issuer": "Bufdir", "pages_not_read": [{"title": "Samværsveilederen", "document_url": "a", "reason": "moved"}]}}}
    [(english, norwegian)] = api.comments_not_read(Database(notes)).items()
    fixed = api.NORWEGIAN[api.COMMENTS_ARE]
    empty = {"data": [], "caveats": [api.COMMENTS_ARE, english], "caveats_nb": [fixed, norwegian], "statements": {}, "provenance": []}
    words = text(render("notReadBlock", {"__args": [empty, "paragrafen"]}))
    assert norwegian in words and "Vi har ikke funnet noen henvisning til paragrafen i dokumentene som er lest." in words and fixed not in words   # only what this block is about
    page = portal_page(ROOT / "site" / "portal")
    for view, what in (("commentsBlock", "paragrafen"), ("commentedSections", "en paragraf her")):
        assert f'commented ? {view}(commented) : null, commented ? null : notReadBlock(comments, "{what}")' in page
    # nothing when every page was read, and nothing in a build with no rundskriv at all
    for body in ({**empty, "caveats_nb": [fixed]}, None):
        assert render("notReadBlock", {"__args": [body, "paragrafen"]}) is None
