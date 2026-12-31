"""The search finds a form of Oppgaveregisteret by its name and by its number (issue #1006). The names and numbers are the register's own. No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, needs_node, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
FORMS = [{"id": f"form:{n}", "title": title, "number": number, "owner_name": owner} for n, (title, number, owner) in enumerate([
    ("Ukentlig rapportering av lakselus", None, "MATTILSYNET"), ("Kostnadsindeks for buss - Leverandører av biodiesel", "RA-0787", "STATISTISK SENTRALBYRÅ"),
    ("Forenklet a-melding for veldedig eller allmennyttig organisasjon", None, "SKATTEETATEN"), ("A-melding direkte levering", None, "SKATTEETATEN"),
    ("A-Melding innsendelse fra system", "A02", "SKATTEETATEN"), ("A-Melding melding om lønnet arbeid i hjemmet", None, "SKATTEETATEN"),
    ("Elektronisk innlevering av: Næringsspesifikasjon", "RF-1547", "SKATTEETATEN")])]


def found(q: str, forms: list[dict] = FORMS) -> list[str]:
    return [t for t in text(render('((forms, q) => el("p", {}, formsFor(forms, q).map(f => f.title + "|")))', {"__args": [forms, q]})).split("|") if t]


@needs_node
@pytest.mark.parametrize("form", FORMS, ids=lambda f: f["number"] or f["title"])
def test_the_exact_name_and_the_exact_number_give_the_form_first(form: dict):
    assert found(form["title"])[0] == form["title"] and found(form["title"].upper())[0] == form["title"]
    assert not form["number"] or found(form["number"].lower())[0] == form["title"]


@needs_node
def test_an_exact_name_or_number_comes_before_a_name_that_begins_so():
    """QA on #1476: with the rule for the exact name taken out, no test failed, for an exact name also begins with what is typed."""
    forms = [{"id": f"form:{n}", "title": title, "number": number, "owner_name": "ETAT"} for n, (title, number) in enumerate([("A02 kort", None), ("Melding om noe som har et langt navn", "A02")])]
    assert found("a02", forms) == ["Melding om noe som har et langt navn", "A02 kort"]


@needs_node
@pytest.mark.parametrize("q, count", [("a-melding", 4), ("lakselus", 1), ("0787", 1), ("rapportering av lus", 0), ("lakselus buss", 0), ("av", 0), ("kommune", 0), ("2027", 0), ("", 0), ("næringsspesifikasjonen", 1)])
def test_every_word_that_says_something_must_be_met(q: str, count: int):
    assert len(found(q)) == count


@needs_node
def test_five_are_shown_with_the_owner_and_the_way_to_the_rest():
    many = [{"id": f"form:{n}", "title": f"Melding om fangst {n}", "number": f"FD-{n:04}", "owner_name": "FISKERIDIREKTORATET"} for n in range(8)]
    block = render("formBlock", {"__args": [many, "fangst"]})
    assert len(find(block, "li")) == 5 and "5 av 8 vises her." in text(block) and "FISKERIDIREKTORATET" in text(block) and "Skjemaer for innbyggere er ikke med." in text(block)
    assert [a["attrs"]["href"] for a in find(block, "a")][-1] == "#forms"
    assert "vises her" not in text(render("formBlock", {"__args": [FORMS, "lakselus"]})) and render("formBlock", {"__args": [FORMS, "jernbane"]}) is None


@needs_node
def test_no_hits_leads_to_the_forms_too_and_the_page_waits_for_them_only_when_everything_is_searched():
    assert "#forms" in json.dumps(render("noHits", {"__args": ["alt", "xyzzy", [], None]}))
    front = (SRC / "front.js").read_text("utf-8")
    assert "const lookingForms = all && !citing ? lookForms() : null;" in front and "own || near || names || forms, where" in front
