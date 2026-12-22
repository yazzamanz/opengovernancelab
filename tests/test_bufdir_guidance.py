"""Bufdir's documents in the shared table of rundskriv, and on a section's page (issue #152). No packs, no network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bufdir import documents
from ogl_publish.build import Build, Input
from ogl_publish.modeltext import Sources
from ogl_publish.ownnames import own_names
from ogl_publish.steps import rundskrivcomments as step

from test_bufdir import CIRCULAR, CIRCULAR_PAGE, GUIDE, GUIDE_PAGE, LETTER, LETTER_PAGE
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


@pytest.fixture()
def built(tmp_path: Path) -> Build:
    path = tmp_path / "bufdir_documents.jsonl"
    records = [{**documents.read_page(markup, address), "provenance": {"retrieved_at": "2026-12-22T05:06:23Z"}}
               for markup, address in ((GUIDE_PAGE, GUIDE), (CIRCULAR_PAGE, CIRCULAR), (LETTER_PAGE, LETTER))]
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), "utf-8")
    publisher = step.BUFDIR
    build = Build([Input(name=publisher.input, path=str(path), source=publisher.source, licence=publisher.licence, licence_verified=publisher.licence_verified,
                         attribution=publisher.attribution)])
    build._rows.update(document=ACTS, section=SECTIONS, section_change=[])
    step.run(build, {"fewest_guidance_pages": 1, "fewest_guidance_rows": 1})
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
    assert built.notes["guidance"]["bufdir_documents"]["places_not_tied"]["document_not_in_build"] == 3   # twice in the guide, once in the letter


def test_a_letter_is_read_as_it_was_on_its_own_date(built):
    row = rows(built)["51377-2-2023", "2021-06-18-97:paragraf-12-5"]
    assert (row["published"], row["last_changed"], row["document_kind"]) == ("2023-11-21", None, "tolkningsuttalelse")   # it gives no date of change, and none is made up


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
    assert "Bufdir skriver øverst på siden: " in words and "(lest 22.12.2026)" in words and "datert 2.3.2022" in words
    assert [text(q) for q in find(shown, "q")] == row["publisher_notice"].split("\n")
    assert "utgiveren kaller det «veileder»" in words
    words = text(render("guidanceBlock", {**body, "data": [{**row, "document_kind": None, "publisher_notice": None}]}))
    assert "kaller det" not in words and "null" not in words and "skriver øverst" not in words
