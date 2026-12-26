"""A section's page puts what the reader came for first (the owner, 22 Dec 2026): the section's own text, then what
hangs on it with the way to each part, then what it means for a kommune, then the lists, and the figure of the same links folded and last. A long list
shows its first rows and folds the rest; nothing is taken off the page."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
EXPLORER = (SRC / "explorer.js").read_text("utf-8")
SECTION = EXPLORER[EXPLORER.index("async function section(id)"):EXPLORER.index("async function documentView(")]
SHOWN = SECTION[SECTION.index("  show(trailBar(),"):SECTION.index("  foot(body, onSection")]


def test_the_parts_of_a_sections_page_stand_in_the_readers_order():
    order = ['el("h1", { class: "small" }, title)', 'el("summary", {}, "Paragrafens tekst")', "    impact,", "commentsBlock(commented)", "rulingsBlock(rulings)", "billsBlock(bills)", "remarksBlock(remarks, bills)", 'id: "liste-plikt"', "sectionServicesBlock(services, d)",
             'id: "liste-tjeneste"', "sectionCostBlock(figures)", "kostraIndicators(indicators,", 'list("hjemmel", hjemmel,', 'list("henviser", henviser,', 'id: "liste-endrer"', 'el("summary", {}, "Se sammenhengene som figur")']
    places = [SHOWN.index(part) for part in order]
    assert places == sorted(places), [order[i] for i in range(1, len(order)) if places[i] < places[i - 1]]


def test_the_figure_is_folded_and_the_text_is_open_unless_it_is_very_long():
    figure = SHOWN[SHOWN.index('el("details", { class: "lawtext not-in-note with-graph" }'):]
    assert "open" not in figure[:figure.index("focusGraph(")], "the figure stands open"
    assert 'open: s.text && s.text.length < 2500 ? "" : null' in SHOWN
    assert 'class: "explorer"' not in SHOWN, "the figure and the counts no longer share a box at the top"


def test_a_long_list_shows_twelve_rows_and_folds_the_rest_with_their_number():
    assert "const LIST_SHOWN = 12;" in SECTION
    assert 'items.length <= LIST_SHOWN + 3 ? el("ul", { class: "list" }, items)' in SECTION, "a list of a few more than twelve is not folded for the sake of three rows"
    assert '"Vis de " + number(items.length - LIST_SHOWN) + " andre"' in SECTION and "items.slice(LIST_SHOWN)" in SECTION
    assert 'KINDS_OF_LINK[key].label + " (" + number(nodes.length) + ")"' in SECTION, "the heading still says how many there are in all"
    assert "nodes.length ? folded(nodes.map(" in SECTION


def test_the_figure_says_where_the_same_stands_as_lists():
    assert "Det samme står som lister på siden" in EXPLORER and "som lister under" not in EXPLORER
