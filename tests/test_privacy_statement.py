"""The privacy statement on the portal says what the code does (issue #640): every name the pages keep something under in the
browser, and every field the feedback form sends, stands in it. A change to either fails here until the statement is changed too."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
STATEMENT = (SRC / "privacy.js").read_text("utf-8")
PAGES = {p.name: p.read_text("utf-8") for p in SRC.glob("*.js") if p.name != "privacy.js"}
FEEDBACK = (ROOT / "netlify" / "functions" / "feedback.mjs").read_text("utf-8")


def _list(name: str) -> str:
    return STATEMENT[STATEMENT.index(f"const {name} = ["):].split("\n];", 1)[0]


def _kept_by_the_pages() -> set[str]:
    """The names under "lovgraf", with a constant followed to its words. A name made of a constant and more is known by how it begins."""
    names = set()
    for text in PAGES.values():
        constants = dict(re.findall(r'\b([A-Za-z_]+) ?= ?"([^"]*)"', text))
        for call, word, constant in re.findall(r'(keep\.set|(?:local|session)Storage\.setItem)\(\s*(?:"([^"]+)"|(\w+))', text):
            name = word or constants.get(constant)
            if name is None:
                assert constant == "key", f"{constant} is not followed"   # the names of forgetKommune, which only empties them
                continue
            names.add(re.sub(r"^lovgraf[.-]", "", name))
    return names - {""}


def test_everything_the_pages_keep_in_the_browser_is_told():
    told = set(re.findall(r'"([a-z0-9.-]+)"', "".join(re.findall(r"\[\[(.*?)\]", _list("KEPT")))))
    kept = _kept_by_the_pages()
    assert {"tema", "rolle", "kommune", "folger", "sist", "utforsk-1", "arbeidsbenk."} <= kept
    assert kept == told


def test_everything_the_feedback_form_sends_is_told():
    fields = set(re.findall(r'"(\w+)"', re.search(r"for \(const field of \[(.*?)\]\)", FEEDBACK).group(1)))
    told = set(re.findall(r'^  \["(\w+)"|, \["(\w+)"', _list("SENT"), re.M))
    told = {a or b for a, b in told}
    assert "message" in fields
    # "website" is a trap no person sees. The other three come with #605 and #609: the kommune is told beside the page, and the
    # e-mail address and the yes to questions in the part about notices.
    assert fields - {"website", "kommune", "email", "questions"} == told


def test_the_pages_set_no_cookie_and_ask_no_one_else():
    for name, text in PAGES.items():
        assert "document.cookie" not in text and "sendBeacon" not in text, name
        assert not re.search(r'fetch\(\s*["`]https?:', text), name


def test_the_statement_says_who_wrote_it_and_who_answers_for_it():
    assert "Skrevet av KI" in STATEMENT and "Ingen jurist har kontrollert den" in STATEMENT and re.search(r'model: "Claude [^"]+"', STATEMENT)
    assert "er ansvarlig for personopplysningene" in STATEMENT and "klage-til-datatilsynet" in STATEMENT


def test_the_statement_has_an_address_and_a_link_at_the_foot_and_at_the_form():
    page = (SRC / "page.html").read_text("utf-8")
    assert '<a href="#personvern">' in page[page.index("<footer>"):page.index("</footer>")]
    assert '<a href="#personvern">' in page[page.index('<section id="feedback"'):page.index("<footer>")]
    assert 'name === "personvern" ? privacyView()' in PAGES["share.js"]
