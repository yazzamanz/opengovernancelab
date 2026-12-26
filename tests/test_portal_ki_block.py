"""The one box for text a language model wrote (issue #307). It fails closed: a text without its model, version, day and
"unreviewed" is not drawn at all (AGENTS.md rule 4). The rows here are made for the test."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
ROW = {"generated_by": {"model": "Prøvemodell", "version": "1.0"}, "written_on": "2026-12-22", "review_status": "unreviewed"}
BLOCK = '((k, row, o) => kiBlock(k, row, o, el("p", {}, "En setning.", el("a", { href: "#section/s" }, "§ 1"))) || document.createElement("nothing"))'


def block(row=ROW, kind="summary", options=None):
    return render(BLOCK, {"__args": [kind, row, options or {}]})


@needs_node
@pytest.mark.parametrize("kind, words", [("summary", "Oppsummert av KI"), ("proposal", "Forslag fra KI"), ("answer", "Svar fra KI"), ("description", "Skrevet av KI"), ("reasoning", "Begrunnelse skrevet av KI")])
def test_the_box_says_before_and_after_the_text_that_ki_wrote_it_with_model_day_and_that_nobody_checked(kind, words):
    drawn = block(kind=kind, options={"about": "for Prøvestad", "id": "ki"})
    assert drawn["tag"] == "section" and drawn["attrs"]["aria-label"] == words + " for Prøvestad, ikke validert"
    head, body = drawn["children"]
    assert head["attrs"]["class"] == "ki-head" and re.fullmatch(words + r" Prøvemodell 1\.0, .*2026 Ikke validert", text(head))
    assert text(body).startswith("En setning.§ 1") and re.search(words + r" \(Prøvemodell 1\.0, .*2026\)\. Ikke validert\.$", text(body))


@needs_node
@pytest.mark.parametrize("change", [
    {"generated_by": None}, {"generated_by": {}}, {"generated_by": "Prøvemodell 1.0"}, {"generated_by": {"model": "Prøvemodell"}}, {"generated_by": {"model": " ", "version": "1.0"}},
    {"written_on": None}, {"written_on": "i dag"}, {"review_status": None}, {"review_status": "reviewed"}, {"review_status": ""}])
def test_a_text_that_does_not_say_how_it_was_made_is_not_drawn(change):
    drawn = block({**ROW, **change})
    assert drawn["tag"] == "nothing" and text(drawn) == ""


@needs_node
@pytest.mark.parametrize("inside, drawn", [
    ('el("p", {}, "En setning.")', False), ('el("p", {}, el("a", {}, "§ 1"))', False), ('el("p", {}, el("a", { href: "#" }, "§ 1"))', False), ('[null, "En setning."]', False),
    ('reviewIt()', False), ('[el("p", {}, "En setning."), reviewIt()]', False),   # the way to the form stands in many boxes and is no source
    ('el("a", { href: "#k-varsel" }, "Se varselet")', False), ('el("a", { href: "https://" }, "Side")', False), ('el("a", { href: "https://eksempel.test/" }, "Forsiden")', False),
    ('link("arbeidsbenk/3336", "Lag en sak")', False), ('link("decision/x", "Sammenlign")', False), ('link("sectionx", "Side")', False),
    ('[reviewIt(), el("details", { class: "proof-fold not-in-note" }, link("section/s", "§ 1"))]', True), ('link("duties", "Tellingen")', True),
    ('el("ul", {}, el("li", {}, el("a", { href: "https://eksempel.test/side" }, "Side")))', True), ('el("p", {}, link("section/s", "§ 1"))', True)])
def test_a_text_that_links_to_nothing_it_rests_on_is_not_drawn(inside, drawn):
    """AGENTS.md rule 4: every claim links to the section, document or figure it rests on (issue #472)."""
    box = render('(row => kiBlock("summary", row, {}, ' + inside + ') || document.createElement("nothing"))', ROW)
    assert box["tag"] == ("section" if drawn else "nothing")


@needs_node
def test_ssbs_tables_are_named_and_linked_under_the_figures():
    line = render('(() => ssbTables("12367", "07459", "14746"))', {})
    assert text(line) == "Kilde: SSB, tabell 12367 (regnskap), tabell 07459 (innbyggere i dag) og tabell 14746 (framskriving)."
    assert [a["attrs"]["href"] for a in find(line, "a")] == ["https://www.ssb.no/statbank/table/" + n for n in ("12367", "07459", "14746")]


@needs_node
def test_no_row_and_no_known_kind_draw_nothing():
    assert block(None)["tag"] == "nothing" and block(kind="fakta")["tag"] == "nothing"


@needs_node
def test_a_kommunes_summary_without_its_marks_is_not_drawn_either():
    drawn = render('(b => brief.draw(b, "Prøvestad") || document.createElement("nothing"))', {"facts": [], "written_on": "2026-12-22", "review_status": "unreviewed"})
    assert drawn["tag"] == "nothing"


@needs_node
def test_fact_analysis_and_proposal_differ_in_words_and_in_the_line_round_them():
    tags = render('(() => el("p", {}, ["fakta", "analyse", "forslag"].map(kiTag)))', {})
    assert [text(t) for t in find(tags, "span")] == ["Gjengitt av KI", "Analyse fra KI", "Forslag fra KI"]
    css = (SRC / "styles.css").read_text("utf-8")
    assert re.search(r"\.ki \.ki-analyse\s*\{\s*border-style:\s*dashed", css) and re.search(r"\.ki \.ki-forslag\s*\{\s*border-style:\s*dotted", css)


def test_the_words_are_the_gates():
    from ogl_publish.modeltext import MARKS
    kinds = dict(re.findall(r'(\w+): "([^"]+)"', re.search(r"const KI_KINDS = \{(.*?)\};", (SRC / "ki.js").read_text("utf-8")).group(1)))
    assert kinds == {**MARKS, "reasoning": "Begrunnelse skrevet av KI", "analysis": "Analyse fra KI"}   # the reasoning behind a draft and an analysis on a workbench are no kinds of the gate's


SOURCE = {"url": "https://eksempel.test/side", "publisher": "Prøveetaten", "title": "Side", "statement": "Det står her."}


@needs_node
def test_a_source_is_a_link_with_its_name_and_a_dead_one_is_told_and_is_no_link():
    alive = render("((f) => kiSource(f, 3))", {"__args": [SOURCE]})
    assert alive["tag"] == "a" and alive["attrs"]["href"] == SOURCE["url"] and alive["attrs"]["aria-label"] == "Kilde 3: Prøveetaten, Side (åpnes i nytt vindu)" and text(alive) == "[3]"
    dead = render('((f, row) => { linksNoted.set(f.url, row); return kiSource(f, 3); })', {"__args": [SOURCE, {"verdict": "dead", "http_status": 404, "checked_on": "2026-12-22"}]})
    assert dead["tag"] == "span" and text(dead) == "[3]" and "svarte 404" in dead["attrs"]["title"]


@needs_node
def test_the_block_gives_the_short_note_the_words_it_was_given():
    assert block(options={"short": "Oppsummert av KI: kort."})["attrs"]["data-short"] == "Oppsummert av KI: kort."


def test_no_other_part_draws_a_box_of_its_own():
    for path in SRC.glob("*.js"):
        if path.name != "ki.js":
            assert 'class: "ki"' not in path.read_text("utf-8") and "ki-head" not in path.read_text("utf-8"), path.name
