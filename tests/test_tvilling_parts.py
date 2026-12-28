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


def test_what_a_part_fetches_is_named_where_it_is_fetched():
    """An address in a variable, or a picture from elsewhere, would pass the test above. So each fetch begins with a file of our own in quotation
    marks, and nothing is drawn from an address. ``getF`` (vindu.js) is the one that takes a name, and its callers are held to the same."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _squeezed(_code(name))
        for call, first in re.findall(r"\b(fetch|getF)\( ?([^\s,)]+)", code):
            ours = re.match(r'"(?!\w+:|//)[\w./-]+"?', first)
            assert ours or (name, call, first) in {("vindu.js", "fetch", "n"), ("vindu.js", "getF", "n"), ("samme-tid.js", "getF", "f")}, f"{name}: {call}({first}"
        assert not re.search(r"\.src ?=(?!=)|new (?:Image|Audio|Worker|XMLHttpRequest|EventSource|WebSocket)\b|\bel\( ?[\"'`](?:img|script|link|object|embed|video|audio|source|frame)[\"'`]", code), name
        for frame in re.finditer(r"\bel\( ?[\"'`]iframe[\"'`], ?\{([^}]*)\}", code):   # a demo stands in a frame with its own text, never with an address
            assert "srcdoc" in frame[1] and not re.search(r"\bsrc:", frame[1]) and "sandbox" in frame[1], name
        assert not re.search(r'setAttribute\( ?"(?:src|href)",(?! ?"#)', code), name


def test_a_lower_figure_is_never_called_a_saving():
    for name, text in PARTS.items():
        for found in re.finditer(r"besparelse|innsparing|sparer (?:penger|\d)", text, re.I):
            assert text[max(0, found.start() - 17) : found.end()].endswith("ikke en mulig innsparing"), name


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
    assert 'el("div", { class: "aih" }, kib(), el("h2", {}, on ? "Hva nå? KI foreslår" : "KI-hypoteser"))' in marks, "the suggestions begin with the mark"
    assert sum(text.count("kiSign") for text in code.values()) == 2, "kiSign is defined once and used once, in kib"
    # The drawing itself: in kiSign, and in the table in a heading, in a row and in the words under it.
    drawn = {name: len(re.findall(r"\bkim\(", text)) for name, text in code.items() if re.search(r"\bkim\(", text)}
    assert drawn == {"forslag.js": 1, "tabell.js": 3}
    assert [name for name, text in code.items() if '"#kim"' in text or "#kim'" in text] == ["forslag.js"]
    # The words under the table are there whenever a heading or a row has the sign, and name the columns.
    assert "c?.ki ? kim() : null" in table and "r.ai && !A.mark ? kim() : " in table
    assert "kis = I.map((i) => A.cols[i]).filter((c) => c.ki)" in table and "air = !A.mark && vis.some((r) => r.ai);" in table
    assert table.count('$("kin").hidden') == 1 and '$("kin").hidden = !(kis.length || prs.length || air);' in table
    assert '". Laget eller koblet av KI (" + MIXED + ", desember 2026). Ikke validert. "' in table
    assert '": funnet av et program. Ikke validert."' in table
    assert not [name for name, text in code.items() if name != "tabell.js" and '"kin"' in text]


def test_a_column_ai_filled_keeps_its_mark_on_every_surface():
    """A column is copied to other surfaces with what it says of itself. One whose explanation says that AI or a program made it, has the mark."""
    for name in (n for n in PARTS if n.endswith(".js")):
        code = _squeezed(_code(name))
        assert not re.search(r"\b(?:ki|pr): (?:undefined|null|0|false)\b", code), name
        for tip in re.finditer(r'tip: (?:"[^"]*"|[\w.()=>!]+(?: [\w.()=>!]+)*)(?: \+ (?:"[^"]*"|[\w.()=>!]+(?: [\w.()=>!]+)*))*', code):
            words = tip[0]
            mark = "ki: 1" if re.search(r"\bKIs?\b", words) else "pr: 1" if re.search(r"\b[Ee]t program\b", words) else ""
            # The mark stands in the same braces as the explanation.
            own = code[code.rfind("{", 0, tip.start()) : code.find("}", tip.end())]
            assert mark in own, f"{name}: {tip[0][:90]}"


def test_no_amount_or_count_is_written_into_a_sentence():
    """A figure from a source comes from the data. What is left are limits the page itself sets, such as "minst 100"."""
    for name in (n for n in PARTS if n.endswith(".js") and n != "sim_model.js"):
        for text in re.findall(r'"((?:[^"\\]|\\.)*)"', _code(name)):
            assert not re.search(r"\d ?(?:mrd|milliarder|millioner|TWh)|\b(?:elleve|seksten|halvparten er)\b|\bstørste enkelt|noen annen", text, re.I), f"{name}: {text[:90]}"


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
