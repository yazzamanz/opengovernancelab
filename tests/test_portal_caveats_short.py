""""Les dette først" is short: the first sentence of each of the first two caveats when those are short, otherwise two
short sentences that say there are caveats and what they are about; and every caveat whole in a fold right under. The owner, 22 Dec 2026: "The read this first boxes are way too big. Make the point with just a couple
of sentences." Nothing is taken away, and a note copied from the page has every caveat."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from test_rundskriv_comments_portal import find, render, text

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

# Made for the test; not the portal's caveats.
LONG = ["En kandidat er en paragraf der et program har funnet ord. Programmet leser ordene og ikke noe annet. Ingen rad er validert.",
        "Tallene er fra 2025, f.eks. for barnehage, og gjelder nr. 3 i listen. De sier ikke hva loven krever.",
        "Fylkeskommunene er ikke med.", "Forskrifter er ikke lest."]


def box(lines, english=False):
    return render("caveats", {"caveats": lines} if english else {"caveats_nb": lines, "caveats": ["x"]})


def test_the_box_makes_its_point_in_two_sentences():
    note = box(LONG)
    assert note["attrs"]["role"] == "note" and text(find(note, "strong")[0]) == "Les dette først"
    [short] = [c for c in note["children"] if isinstance(c, dict) and c["tag"] == "p"]
    assert text(short) == "En kandidat er en paragraf der et program har funnet ord. Tallene er fra 2025, f.eks. for barnehage, og gjelder nr. 3 i listen."


def test_a_caveat_that_opens_with_a_long_sentence_is_not_cut_and_the_box_points_to_the_fold():
    """Cutting a sentence of sixty words in the middle could change what it says. The box then says that there are caveats."""
    long_first = "En kandidat er en paragraf i en lov eller sentral forskrift der et program har funnet ord som kan legge en plikt på en kommune eller fylkeskommune, på et organ eller en tjeneste i den, eller i en passiv setning som nevner den. Mer."
    note = box([long_first, "Kort. Mer.", "Tredje."])
    assert text(find(note, "p")[0]) == "Det er 3 forbehold om hvordan dette er laget og hva som ikke er med. Les dem før du bruker opplysningene."
    assert [text(li) for li in find(note, "li")] == [long_first, "Kort. Mer.", "Tredje."] and text(find(note, "summary")[0]) == "Les alle forbeholdene (3)"
    one = box([long_first])
    assert text(find(one, "p")[0]) == "Det er et forbehold om hvordan dette er laget og hva som ikke er med. Les det før du bruker opplysningene."
    assert len(text(find(note, "p")[0])) < 120, "the point is a couple of short sentences"


def test_a_short_word_with_a_full_stop_does_not_end_the_sentence():
    assert text(find(box(["Se f.eks. § 3. ledd og nr. 4 i loven. Resten er ikke med."]), "p")[0]) == "Se f.eks. § 3. ledd og nr. 4 i loven."


def test_every_caveat_stands_whole_in_the_fold_and_the_fold_says_how_many():
    note = box(LONG)
    [fold] = find(note, "details")
    assert text(find(fold, "summary")[0]) == "Les alle forbeholdene (4)" and "open" not in fold["attrs"]
    assert [text(li) for li in find(fold, "li")] == LONG
    one = box([LONG[0]])
    assert text(find(one, "summary")[0]) == "Les hele forbeholdet" and [text(li) for li in find(one, "li")] == [LONG[0]]


def test_a_box_that_already_is_a_couple_of_sentences_has_no_fold():
    note = box(["Fylkeskommunene er ikke med.", "Forskrifter er ikke lest."])
    assert find(note, "details") == [] and text(find(note, "p")[0]) == "Fylkeskommunene er ikke med. Forskrifter er ikke lest."


def test_caveats_in_english_are_marked_as_english_short_and_whole():
    note = box(["Only current law is covered. Repealed law is not.", "Counts are counts."], english=True)
    assert find(note, "p")[0]["attrs"] == {"lang": "en"} and all(li["attrs"] == {"lang": "en"} for li in find(note, "li"))


def test_no_caveats_gives_no_box():
    assert render('(b => caveats(b) || document.createElement("nothing"))', {"caveats": []})["tag"] == "nothing"


def test_a_note_copied_from_the_page_keeps_what_is_folded():
    """ "Kopier alt på siden" walks the page's nodes, folds included; details is one of the blocks it holds."""
    share = (SRC / "share.js").read_text("utf-8")
    assert "details" in share[share.index("const HOLDS_BLOCKS"):share.index("\\n", share.index("const HOLDS_BLOCKS"))]
