"""The pages say which model wrote a service type, and on which day, beside "Ikke validert" (issue #495, AGENTS.md rule 4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from test_rundskriv_comments_portal import needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
OLD = {"generated_by": {"model": "Prøvemodell", "version": "1"}, "drafted": "2026-12-19"}
NEW = {"generated_by": {"model": "Prøvemodell", "version": "2"}, "drafted": "2026-12-22"}


@needs_node
@pytest.mark.parametrize(("rows", "words"), [
    ([OLD], "Ikke validert Skrevet av KI (Prøvemodell 1, 19.12.2026)."),
    ([OLD, NEW, OLD], "Ikke validert Skrevet av KI (Prøvemodell 1, 19.12.2026; Prøvemodell 2, 22.12.2026)."),   # each model and day once
    ([], "Ikke validert"), ([{"generated_by": None, "drafted": None}], "Ikke validert"),
])
def test_the_mark_names_each_model_and_day_once(rows, words):
    assert text(render('(rows => el("p", {}, typesByAi(rows)))', {"__args": [rows]})) == words


@pytest.mark.parametrize(("file", "start", "end"), [
    ("services.js", "async function serviceTypesView(", "\n}"), ("services.js", "async function serviceTypeView(", "\n}"), ("services.js", "function serviceDescription(", "\n}"),
    ("services.js", "function kommuneReading(", "\n}"), ("services.js", "async function serviceAreasView(", "\n}"), ("kostra.js", "function kostraItem(", "\n}"),
    ("find.js", "function besideBlock(", "\n}"), ("history.js", "function sinceBlock(", "\n}"), ("lab.js", "async function labView(", "\n}"), ("buildbasis.js", "async function buildBasisView(", "\n}"),
    ("services.js", "function sectionServicesBlock(", "\n}"), ("pyramid.js", "function choose(", "\n  }"), ("pyramid.js", "const madeBy = ", "\n"),
])
def test_each_part_of_the_page_that_uses_a_service_type_says_who_wrote_it(file, start, end):
    page = (SRC / file).read_text("utf-8")
    part = page[page.index(start):]
    part = part[:part.index(end)]
    assert "aiWrote(" in part or "typesByAi(" in part
    assert "KI-økten som laget" not in part
