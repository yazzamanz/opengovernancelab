"""Rundskriv and veiledere that name a section: the rows, the routes, the export and the page (issue #152). No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish.api import Api
from ogl_publish.build import Input
from ogl_publish.export import export
from ogl_publish.steps import rundskrivcomments as rc
from ogl_publish.store import load

from test_portal_reader import NODE, run_reader
from test_publish import LAW, REG, R1, S1, S2, get, make_build
from test_rundskriv_comments_portal import find, render, text

SITE = "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-om-proving/"
needs_node = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")


def page(part: str, passages: list[tuple[str, str]], changed: str = "2026-04-17", links: dict | None = None) -> dict:
    """One page as the connector ``udir`` writes it."""
    return {"id": "udir:regelverk-og-tilsyn/skole-og-opplaring/rundskriv-om-proving" + (f"/{part}" if part else ""), "document_url": SITE, "document_title": "Rundskriv om prøving",
            "listed_as": "Rundskriv om prøving", "page_url": SITE + (f"{part}/" if part else ""), "page_title": part.capitalize() or "Rundskriv om prøving", "kind": "Rundskriv",
            "published": "2026-03-11", "last_changed": changed, "publisher_status": "Gyldig innhold", "historic": False, "language": "nb",
            "passages": [{"heading": heading, "anchor": heading.lower(), "text": words, **(links or {})} for heading, words in passages], "provenance": {"retrieved_at": "2026-12-22T00:00:00Z"}}


PAGES = [page("", [("Innledning", "Rundskrivet er ikke rettslig bindende."), ("Innledning", "Her utdypes reglene.")]),
         page("ansvar", [("Hvem", "Dette står i prøveloven § 1."), ("Hvem", "Se også prøveloven § 1 og § 2.")]),
         page("gammelt", [("Før", "Dette står i prøveloven § 1 og prøveloven § 7.")], changed="2019-05-02")]


def with_guidance(tmp: Path, pages: list[dict] = PAGES, comments: bool = True, options: dict | None = None):
    build = make_build(tmp)
    build.tables.pop(rc.RUNDSKRIV_COMMENT.name)
    build.checks = [c for c in build.checks if not c["check"].startswith("rundskriv comments")]
    if not comments:
        build.inputs = [i for i in build.inputs if i.name != rc.INPUT]
    path = tmp / "udir.jsonl"
    path.write_text("".join(json.dumps(p) + "\n" for p in pages), "utf-8")
    build.inputs.append(Input(name=rc.UDIR.input, path=str(path), source="udir", licence=None, licence_verified=False, reuse_basis=rc.UDIR.reuse_basis, attribution=rc.UDIR.attribution,
                              retrieved_at=rc.fetched_on(path)))
    build.input_sha256[rc.UDIR.input] = rc.records_sha256(path)
    rc.run(build, options or {"fewest_rundskriv_comments": 1, "fewest_guidance_pages": 1, "fewest_guidance_rows": 1})
    return build


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> tuple[Path, Api]:
    tmp = tmp_path_factory.mktemp("guidance")
    database = load(with_guidance(tmp).write(tmp / "builds"), tmp / "served")
    export(database, tmp / "dist")
    return tmp / "dist", Api(database)


def test_a_page_gives_one_row_for_each_section_and_none_of_its_text(tmp_path: Path):
    build = with_guidance(tmp_path)
    rows = {(r["page_url"].removeprefix(SITE), r["section_id"]): r for r in build.rows("rundskriv_comment") if r["input"] == rc.UDIR.input}
    assert set(rows) == {("ansvar/", S1), ("ansvar/", S2), ("gammelt/", S1)}
    row = rows["ansvar/", S2]
    assert (row["comment"], row["comment_characters"], row["cited_as"]) == (None, 0, "prøveloven § 1 og § 2")
    assert (row["issuer"], row["document_kind"], row["rundskriv_title"], row["chapter_heading"], row["heading"]) == ("Utdanningsdirektoratet", "Rundskriv", "Rundskriv om prøving", "Ansvar", "Hvem")
    assert row["section_url"] == SITE + "ansvar/#hvem" and (row["link_basis"], row["link_class"], row["review_status"]) == ("cited_in_text", "suggested", "unreviewed")
    assert row["binding_words"] == "Rundskrivet er ikke rettslig bindende."           # said on the front page, true of the whole document
    assert rows["gammelt/", S1]["section_changed_since"] == "2021-01-01" and rows["ansvar/", S1]["section_changed_since"] is None
    note = build.notes["guidance"][rc.UDIR.input]
    assert (note["documents"], note["pages"], note["rows"], note["places_not_tied"]) == (1, 3, 3, {"section_not_in_build": 1})
    [comment] = [r for r in build.rows("rundskriv_comment") if r["input"] == rc.INPUT]
    assert comment["comment"] and (comment["link_basis"], comment["link_class"], comment["review_status"]) == ("publisher_link", "asserted", None)


def test_too_few_pages_or_an_address_elsewhere_fails_the_build(tmp_path: Path):
    failed = [c["check"] for c in with_guidance(tmp_path / "few", options={"fewest_rundskriv_comments": 1}).checks if not c["passed"]]
    assert any("Utdanningsdirektoratet: the pages were read whole" in c for c in failed)
    elsewhere = [{**p, "page_url": "https://example.org/x/"} for p in PAGES]
    assert any("every address is the publisher's own" in c["check"] for c in with_guidance(tmp_path / "else", elsewhere).checks if not c["passed"])


def test_a_build_can_have_the_documents_without_the_comments(tmp_path: Path):
    build = with_guidance(tmp_path, comments=False)
    assert build.tables["rundskriv_comment"].sources == (rc.UDIR.input,) and {r["input"] for r in build.rows("rundskriv_comment")} == {rc.UDIR.input}


def test_the_routes_say_that_a_program_tied_some_of_the_rows(built):
    _, api = built
    body = get(api, f"/v1/sections/{S1}/comments")
    assert [r["input"] for r in body["data"]] == [rc.INPUT, rc.UDIR.input, rc.UDIR.input]
    assert all(r["quote_cut"] is None or isinstance(r["quote_cut"], bool) for r in body["data"])   # true and false, not 1 and 0
    assert (body["statements"]["link_class"], body["statements"]["review_status"]) == ("mixed", "unreviewed") and "no person has reviewed" in body["caveats"][1]
    assert {p["input"]: (p["licence"], p["licence_verified"], p["reuse_basis"]) for p in body["provenance"]}[rc.UDIR.input] == (None, False, rc.UDIR.reuse_basis) and rc.UDIR.reuse_basis.startswith("åndsverkloven § 14 første ledd")
    rows = get(api, f"/v1/documents/{LAW}/comments")["data"]
    assert [r["link_basis"] for r in rows] == ["publisher_link", "cited_in_text", "cited_in_text", "cited_in_text"] and all("comment" not in r for r in rows)


@needs_node
def test_the_pages_reader_gives_what_the_api_gives(built):
    folder, api = built
    routes = [f"/sections/{S1}/comments", f"/sections/{S2}/comments", f"/sections/{R1}/comments", f"/documents/{LAW}/comments", f"/documents/{REG}/comments"]
    answers, _ = run_reader(folder, [(route, {}) for route in routes])
    for route, answer in zip(routes, answers, strict=True):
        theirs = get(api, "/v1" + route)
        assert answer["ok"] and all(answer["body"].get(k) == theirs.get(k) for k in ("data", "caveats", "caveats_nb", "provenance", "statements", "page")), route


@needs_node
def test_the_section_lists_each_document_once_apart_from_the_comments(built):
    _, api = built
    shown = render("commentsBlock", get(api, f"/v1/sections/{S1}/comments"))
    comments, guidance = [s for s in find(shown, "section")]
    words = text(guidance)
    assert "Helsedirektoratets kommentar" in text(comments) and "Utdanningsdirektoratet" not in text(comments)
    assert "Rundskriv og veiledere som nevner paragrafen (1)" in words and "Ikke validert" in words and "Lisens ikke bekreftet" in words
    assert "Helsedirektoratet" not in words and "Kilde: Utdanningsdirektoratet. Lisens: ikke oppgitt (prosjektet har ikke funnet noen lisens fra utgiveren)" in words
    assert "Hentet fra utgiveren 22.12.2026." in words and "Hentet fra utgiveren" not in text(comments)   # the day the stored copy was read
    assert "utgiveren kaller det «Rundskriv»" in words and "nevner «prøveloven § 1»" in words and "sist endret 17.4.2026" in words
    assert "Om det er bindende, sier dokumentet selv: Rundskrivet er ikke rettslig bindende." in words
    assert words.count("Paragrafen er endret etter det (1.1.2021)") == 1               # only the page from 2019
    assert [a["attrs"]["href"] for a in find(guidance, "a")] == [SITE, SITE + "ansvar/#hvem", SITE + "gammelt/#før"]


@needs_node
def test_a_document_that_says_nothing_of_being_binding_is_not_said_to_be_either(built):
    _, api = built
    body = get(api, f"/v1/sections/{S2}/comments")
    body["data"][0]["binding_words"] = None
    assert "Vi fant ingen setning der dokumentet selv sier om det er bindende." in text(render("commentsBlock", body))


@needs_node
def test_the_laws_page_counts_the_sections_named_and_the_service_page_says_what_is_read(built):
    _, api = built
    words = text(render("commentedSections", get(api, f"/v1/documents/{LAW}/comments")))
    assert "Paragrafer med Helsedirektoratets kommentar (1)" in words and "Paragrafer som er nevnt i rundskriv og veiledere (2)" in words
    assert "1 dokument fra Utdanningsdirektoratet nevner paragrafer her" in words
    bases = [{"document_id": LAW, "document_title": "Prøveloven", "document_short_title": None}]
    words = text(render("typeNotIncluded", {"__args": [bases, False, get(api, f"/v1/sections/{S1}/comments")]}))
    assert words.endswith("Rundskriv og veiledere fra Utdanningsdirektoratet står på siden til paragrafer de nevner. Andre rundskriv og veiledere er ikke lest inn.")
