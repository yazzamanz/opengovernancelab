"""The privacy statement on the portal says what the code does (issue #640): every name the pages keep something under in the
browser, and every field the feedback form sends, stands in it. A change to either fails here until the statement is changed too."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
STATEMENT = (SRC / "privacy.js").read_text("utf-8")
PAGES = {p.name: p.read_text("utf-8") for p in [*SRC.glob("*.js"), SRC / "page.html", SRC.parent / "reader.js"] if p.name != "privacy.js"}
FEEDBACK = (ROOT / "netlify" / "functions" / "feedback.mjs").read_text("utf-8")


def _list(name: str) -> str:
    return STATEMENT[STATEMENT.index(f"const {name} = ["):].split("\n];", 1)[0]


def _kept_by_the_pages() -> set[str]:
    """The names under "lovgraf", with a constant followed to its words. A name made of a constant and more is known by how it begins."""
    names = set()
    for page, text in PAGES.items():
        constants = dict(re.findall(r'\b([A-Za-z_]+) ?= ?"([^"]*)"', text))
        for call, word, constant in re.findall(r'(keep\.set|(?:local|session)Storage\.setItem)\(\s*(?:"([^"]+)"|(\w+))', text):
            name = word or constants.get(constant)
            if name is None:
                # Only forgetKommune takes its names from a list, and it empties them. Any other variable must be a constant with its words.
                assert (page, constant) == ("kommune.js", "key") and text.count("keep.set(key") == text.count('keep.set(key, "")') == 1, f"{constant} in {page} is not followed"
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
    # "website" is a trap no person sees. The other two come with #609 and are told in the part about notices. The kommune
    # field that comes with #605 is not told yet: whoever adds it adds a line to SENT.
    assert fields - {"website", "email", "questions"} == told


def test_the_form_in_the_page_sends_only_what_is_told():
    """The page's own list of what it sends, and not only what the function takes: a new field fails in either place."""
    share = PAGES["share.js"]
    report = re.search(r"const report = \{(.*?)\};\n", share, re.S).group(1)
    sent = set(re.findall(r"(?:^|[{,])\s*(\w+)\s*(?=[:,}]|$)", report)) - {"website"}   # a trap no person sees
    assert {"kind", "message", "page", "view", "build", "row", "source"} <= sent
    told = {a or b for a, b in re.findall(r'^  \["(\w+)"|, \["(\w+)"', _list("SENT"), re.M)}
    assert sent - {"email", "questions"} == told
    assert not re.search(r"\breport(\.\w+|\[[^]]+\]) ?=[^=]|Object\.assign\(report", share)   # and nothing is added to it afterwards
    assert share.count('fetch("/api/feedback"') == 1 and "body: JSON.stringify(report)" in share


def test_what_a_reader_may_not_expect_is_told():
    assert "søkeordene dine" in STATEMENT and "GitHub-brukernavnet ditt" in STATEMENT and "uten at du trykker på knappen" in STATEMENT
    opened = STATEMENT[STATEMENT.index("Noe lagres bare ved at du åpner en side"):].split("Resten lagres", 1)[0]
    assert all(words in opened for words in ("de siste sidene", "hvor nye lovdataene var", "oppsettet i Utforsk", "Kommunen din"))


def test_the_pages_set_no_cookie_and_ask_no_one_else():
    for name, text in PAGES.items():
        assert not re.search(r"document\.cookie|sendBeacon|indexedDB|\bcaches\.|serviceWorker|cookieStore", text), name
        assert not re.search(r'fetch\(\s*["`]https?:', text), name


def test_the_statement_says_who_wrote_it_and_who_answers_for_it():
    assert "Skrevet av KI" in STATEMENT and "Ingen jurist har kontrollert den" in STATEMENT and re.search(r'model: "Claude [^"]+"', STATEMENT)
    assert "er ansvarlig for personopplysningene" in STATEMENT and "klage-til-datatilsynet" in STATEMENT


def test_the_statement_has_an_address_and_a_link_at_the_foot_and_at_the_form():
    page = (SRC / "page.html").read_text("utf-8")
    assert '<a href="#personvern">' in page[page.index("<footer>"):page.index("</footer>")]
    assert '<a href="#personvern">' in page[page.index('<section id="feedback"'):page.index("<footer>")]
    assert 'name === "personvern" ? privacyView()' in PAGES["share.js"]
