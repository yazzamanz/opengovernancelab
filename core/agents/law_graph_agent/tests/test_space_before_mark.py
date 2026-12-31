"""A section's text has no space before a full stop that only the joining of the markup made (issue #1530).

No network. The markup is that of Lovdata's packs; the words are those of the act quoted in issue #1513.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from law_graph_agent import parser  # noqa: E402

CITED = "lov 16. juni 1989 nr. 54 om offisiell statistikk"
SAID = f"Fra samme tid oppheves {CITED}"
LINK = f'<a href="lov/1989-06-16-54">{CITED}</a>'


def ledd(inner: str) -> list[str]:
    tag = BeautifulSoup(f'<article class="legalP">{inner}</article>', "html.parser").article
    return [text for text, *_ in parser._ledd_blocks(tag, "ledd-1")]


@pytest.mark.parametrize("mark", [".", ",", ";", ":"])
@pytest.mark.parametrize("named", [LINK, f"<i>{CITED}</i>", f'{CITED}<sup class="footnotereference">1</sup>', f"<span><em>{CITED}</em></span>"])
def test_no_space_comes_between_the_end_of_the_markup_and_the_mark(named, mark):
    assert ledd(f"Fra samme tid oppheves {named}{mark}") == [SAID + mark]


@pytest.mark.parametrize("markup", [f"{LINK} .", f"<i>{CITED} </i>.", f"{LINK}<span> </span>.", f"{LINK}<br/>.", f"{LINK}\n."])
def test_a_space_or_a_line_that_the_file_has_is_kept(markup):
    assert ledd(f"Fra samme tid oppheves {markup}") == [SAID + " ."]


def test_the_words_before_and_after_a_list_are_joined_the_same_way():
    points = f"<ol><li data-name=\"a)\">{LINK}.</li></ol>"
    assert ledd(f"Fra <i>samme tid</i>: {points}<i>Dette gjelder</i>.") == ["Fra samme tid:", f"{CITED}.", "Dette gjelder."]
    assert ledd(f"<i>Disse</i> .{points}") == ["Disse .", f"{CITED}."]
