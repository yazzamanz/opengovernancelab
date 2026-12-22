"""What the reader needs to decide comes first (the owner, 22 Dec 2026): "Ta med videre" stands last on the page and not
under the heading, and the three marks of what a thing is carry a small sign and a colour beside their words, with a
legend. The words always stand; a sign alone never says it."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
CSS = (SRC / "styles.css").read_text("utf-8")
PARTS = {p.name: p.read_text("utf-8") for p in SRC.glob("*.js")}
MARKS = {"merke-ok": "Kan brukes", "merke-utkast": "Første utkast", "merke-ikke-validert": "Ikke validert"}


def test_the_take_away_box_stands_last_on_the_page_and_not_under_the_heading():
    take = PARTS["share.js"][PARTS["share.js"].index("function takeAway(name)"):PARTS["share.js"].index("async function assistantView()")]
    assert "view.append(box);" in take and ".after(box)" not in take


def test_every_mark_has_a_sign_of_its_own_that_is_drawn_and_has_no_text():
    """A letter such as a half circle is missing in some fonts and is read out by some screen readers. The sign is a shape."""
    base = re.search(r'\.tag\[class\*="merke-"\]::before \{ content: "";[^}]*border-radius: 50%;[^}]*\}', CSS)
    assert base, "the sign must be drawn with an empty content"
    fills = {mark: re.search(r"\." + mark + r"::before \{ background: ([^;]+); \}", CSS).group(1) for mark in MARKS}
    assert len(set(fills.values())) == 3, fills
    assert fills["merke-ok"] == "currentColor" and "50%" in fills["merke-ikke-validert"] and fills["merke-utkast"] == "transparent"


def test_a_mark_is_never_a_sign_without_its_words():
    """Wherever the class is written, the words are written with it; and the words are never written without the class."""
    for name, code in PARTS.items():
        for mark, words in MARKS.items():
            for found in re.finditer(r'class: "tag [a-z]+ ' + mark + r'" \}, "([^"]*)"', code):
                assert found.group(1) == words, (name, mark, found.group(1))
            assert not re.search(r'class: "tag [a-z]+" \}, "' + words + '"', code), (name, words, "written without its sign")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")
def test_the_mark_not_validated_keeps_its_words_for_the_hard_check():
    mark = render("notReviewed", {})
    assert text(mark) == "Ikke validert" and "merke-ikke-validert" in mark["attrs"]["class"]


def test_the_legend_says_what_each_mark_means_and_what_no_mark_means():
    about = PARTS["front.js"][PARTS["front.js"].index("async function aboutView()"):]
    assert "Slik leser du merkene" in about
    for mark, words in MARKS.items():
        assert 'class: "tag ' in about and mark + '" }, "' + words + '"' in about, mark
    assert "lest fra kilden eller talt opp fra den" in about and "Kilden står nederst på hver side" in about


# --- QA's notes on PR 416 and PR 421 ---------------------------------------------------------------------------------

def test_not_validated_has_one_colour_wherever_it_stands():
    """The half disc stood in the blue of a draft on the list of changed sections; the legend shows it in amber."""
    for name, part in PARTS.items():
        assert "tag draft merke-ikke-validert" not in part, name
        for classes in re.findall(r'class: "([^"]*merke-ikke-validert[^"]*)"', part):
            assert classes == "tag warn merke-ikke-validert", (name, classes)


def test_the_legend_claims_a_sign_only_where_there_is_one():
    """Explore's badges and a column head on the screening page say "ikke validert" in words and colour, without the sign."""
    about = PARTS["front.js"]
    assert "har et merke med ord og farge, og de fleste steder et tegn." in about and "ord, tegn og farge" not in about


def test_the_list_of_changes_marks_the_unconfirmed_licence_outside_the_fold():
    view = PARTS["storting.js"][PARTS["storting.js"].index("async function changesView()"):]
    view = view[:view.index("foot(body);")]
    assert "show(trailBar(), licence ? el(\"p\", {}, licenceNotConfirmed()) : null," in view
    assert re.search(r"const licence = \(body\.caveats_nb \|\| \[\]\)\.some\(", view)
