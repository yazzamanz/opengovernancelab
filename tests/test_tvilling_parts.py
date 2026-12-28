"""The parts of the new surfaces (issue #1153). They come in over several pull requests and are joined by the last of them;
until then nothing reads them, and nothing is published. What holds for every part is held here from the first one."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
PARTS = {p.name: p.read_text("utf-8") for p in sorted(SRC.iterdir())}
CALLS = ("fetch", "import", "Worker", "EventSource", "WebSocket", "sendBeacon", "importScripts")


def test_no_part_asks_another_service():
    for name, text in PARTS.items():
        for call in CALLS:
            assert not re.search(rf"\b{call}\(\s*[\"'`](?:\w+:)?//", text), f"{call} to another service in {name}"
        assert not re.search(r"\.src\s*=\s*[\"'`](?:https?:)?//|@import|url\(\s*[\"']?(?:https?:)?//", text), name
        assert "claude.ai" not in text and "googleapis" not in text, name


def test_a_part_can_be_read_in_one_sitting():
    """No part is minified or a bundle."""
    for name, text in PARTS.items():
        lines = text.splitlines()
        assert len(lines) < 3000 and sum(map(len, lines)) / len(lines) < 80, name


def _code(name: str) -> str:
    """The part without its comments, so that words in a comment prove nothing."""
    return re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", PARTS[name], flags=re.S)


def _squeezed(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def test_what_ai_made_says_so_in_words_with_the_model_and_the_date():
    """Rule 4. The sign is drawn in three places only: by ``kib``, which always gives the words beside it; in a table row, whose words stand
    under the table; and in those words. That they are seen on the page is for the browser tests that come with the page itself."""
    code = {name: _squeezed(_code(name)) for name in PARTS if name.endswith(".js")}
    marks, table = code["forslag.js"], code["tabell.js"]
    assert 'kiWords = (when = "28. desember 2026", model = OPUS) => "Laget av KI (" + model + ", " + when + "). Ikke validert"' in marks
    kib = 'kib = (what, when, model) => el("span", { class: "kig" }, kiSign(what, when, model), el("small", { class: "kiw" }, kiWords(when, model))),'
    assert marks.count(kib) == 1
    assert sum(text.count("kiSign") for text in code.values()) == 2, "kiSign is defined once and used once, in kib"
    # The drawing itself: in kiSign, in a row, and under the table.
    drawn = {name: len(re.findall(r"\bkim\b\(", text)) for name, text in code.items() if re.search(r"\bkim\(", text)}
    assert drawn == {"forslag.js": 1, "tabell.js": 2}
    assert [name for name, text in code.items() if '"#kim"' in text or "#kim'" in text] == ["forslag.js"]
    # The words under the table are there whenever a cell or a row has the sign.
    assert "r.ai && !A.mark ? kim() : " in table and "c.ki && r.pay ? kib(" in table
    assert table.count('$("kin").hidden') == 1
    assert '$("kin").hidden = !(I.some((i) => A.cols[i].ki) || (!A.mark && vis.some((r) => r.ai)));' in table
    assert '$("kin").replaceChildren("Det som er merket ", kim(), " er laget eller koblet av KI (" + MIXED + ", desember 2026). Ikke validert");' in table
    assert not [name for name, text in code.items() if name != "tabell.js" and '"kin"' in text]


def test_no_day_of_today_is_written_into_the_code():
    """What is "today" and "the last year" follows the build (``setToday``), and the day a source was read comes from ``om.json`` or is said to be missing."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _code(name)
        assert not re.search(r'num\("202[67]-(?!12-31|01-01"\);)|span: \[\s*"\d{4}|Hentet \d|per \d+\. \w+ 20\d\d', code), name
    assert "setToday(new Date().toISOString().slice(0, 10));" in _code("grunn.js")


def test_what_is_kept_in_the_browser_can_be_deleted_from_the_privacy_page():
    """The button there takes every name that begins with "lovgraf"."""
    for name, text in PARTS.items():
        constants = dict(re.findall(r'\b([A-Za-z_]+) ?= ?"([^"]*)"', text))
        for word, constant in re.findall(r'(?:local|session)Storage\.setItem\(\s*(?:"([^"]+)"|(\w+))', text):
            assert (word or constants[constant]).startswith("lovgraf."), name
