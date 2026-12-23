"""A service's page says why it rests on its sections, in the KI block, with the sections behind every claim (issue #455)."""

from __future__ import annotations

from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, needs_node, render, text

SECTION = {"section_id": "section:x:1", "section_number": "1", "section_title": "Rett", "document_id": "law:x", "document_title": "Lov om prøving", "document_short_title": "Prøveloven"}
SAID = {"text": "Barn har rett til prøving.", "question": False, "sections": [SECTION]}
OPEN = {"text": "Bør dette være en egen tjeneste?", "question": True, "sections": [SECTION]}
ROW = {"claims": [SAID, OPEN], "generated_by": {"model": "Prøvemodell", "version": "1"}, "written_on": "2026-12-23", "review_status": "unreviewed", "mark": "Forslag fra KI (Prøvemodell 1, 2026-12-23). Ikke validert."}


def drawn(reasoning) -> dict:
    return render("reasoningBlock", {"reasoning": reasoning})


@needs_node
def test_the_block_has_the_marks_the_claims_with_their_sections_and_the_open_points_as_questions():
    block = drawn(ROW)
    assert block["attrs"]["class"] == "ki" and block["attrs"]["aria-label"] == "Forslag fra KI om paragrafene bak tjenesten, ikke validert"
    claims, questions = find(block, "ul")
    assert text(claims) == "Barn har rett til prøving. Prøveloven § 1" and text(questions) == "Bør dette være en egen tjeneste? Prøveloven § 1"
    assert [a["attrs"]["href"] for a in find(claims, "a")] == ["#section/section%3Ax%3A1"]
    words = text(block)
    assert words.count("Prøvemodell 1, 23.12.2026") == 2 and "2026-12-23" not in words   # the day is written one way, in the head and in the foot
    assert "Prøvemodell 1, 23.12.2026" in words and words.index("Analyse fra KI") < words.index("Dette er ikke avklart") and "Hvorfor tjenesten bygger på disse paragrafene" in words


@needs_node
@pytest.mark.parametrize("row", [None, {**ROW, "generated_by": None}, {**ROW, "review_status": "reviewed"}, {**ROW, "claims": []}, {**ROW, "claims": [{**SAID, "sections": []}]}])
def test_without_marks_or_sections_no_claim_is_shown_and_the_page_says_so(row):
    block = drawn(row)
    assert "Barn har rett" not in text(block) and "Vi har ingen begrunnelse å vise nå" in text(block)


@needs_node
def test_a_claim_with_no_section_is_left_out():
    assert "Uten kilde" not in text(drawn({**ROW, "claims": [SAID, {**SAID, "text": "Uten kilde.", "sections": []}]}))


def test_the_english_reasoning_is_gone_from_the_page():
    page = "".join(p.read_text("utf-8") for p in (Path(__file__).resolve().parents[1] / "site" / "portal" / "src").glob("*.js"))
    assert "t.rationale" not in page and "t.open_point" not in page and "Skrevet på engelsk" not in page
