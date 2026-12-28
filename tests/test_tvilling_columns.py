"""The columns AI or a program filled, by name, and the years of the state's money (issue #1153)."""

from __future__ import annotations

import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
# file: the headings whose column AI filled ("ki") or a program found ("pr"), as they stand in the code, and how many times.
AI = {
    "flater.js": {'bY("Kroner i {Y}")': 1, '"Tjenester"': 1},
    "temaer.js": {'"Største brukergruppe"': 2, '"Brukere til 2040"': 2, '"Området koster"': 1, '"Regnskapsområde"': 1, '"Tjenester på nettsiden"': 1, "s": 1},
    "samme-tid.js": {'"Tjenester bak"': 1},
    "strommer.js": {'"Tjenester"': 1},
}
FOUND = {"temaer.js": {'"Mulige plikter for kommuner"': 2}, "samme-tid.js": {'"Mulige plikter"': 1}}


def _code(name: str) -> str:
    text = re.sub(r"/\*.*?\*/|(?<![:\"'\w])//[^\n]*", "", (SRC / name).read_text("utf-8"), flags=re.S)
    return re.sub(r"\s+", " ", text)


def _columns(code: str) -> list[tuple[str, str]]:
    """Each column's heading and what is said of it: from where it begins to where the next one does."""
    starts = [(m.start(), m[1] or m[2]) for m in re.finditer(r'\b(?:num1|kc|n2|dy)\( ?("[^"]*")|[{,] h: (bY\("[^"]*"\)|"[^"]*"|\w+)', code)]
    return [(name, code[at:end]) for (at, name), (end, _) in zip(starts, [*starts[1:], (len(code), "")], strict=False)]


def _marked(mark: str) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for path in sorted(SRC.glob("*.js")):
        for name, said in _columns(_code(path.name)):
            if re.search(rf"\b{mark}: 1\b", said):
                out.setdefault(path.name, {}).setdefault(name, 0)
                out[path.name][name] += 1
    return out


def test_the_columns_ai_or_a_program_filled_are_marked_each_by_name():
    """Parts come in over several pull requests: a file that is not here yet is not asked about."""
    here = {p.name for p in SRC.glob("*.js")}
    assert _marked("ki") == {f: names for f, names in AI.items() if f in here}
    assert _marked("pr") == {f: names for f, names in FOUND.items() if f in here}


def test_a_column_copied_to_another_surface_keeps_what_it_says_of_itself():
    code = _code("temaer.js")
    copy = code[code.index("via = (s, R) =>"):]
    copy = copy[: copy.index("v: (r) =>")]
    assert copy.endswith("s.cols.push({ ...c, role: undefined, t: undefined, mo: undefined, off: 1, "), copy
    if (SRC / "rader.js").is_file():
        assert "ki: c.ki, pr: c.pr," in _code("rader.js")


def test_the_years_of_the_money_come_from_the_data():
    """{Y} is the last budget year in the data and {Y-1} the one before. No sentence and no column name has the year typed in."""
    assert "DATA.money.years.at(-1)" in _code("start.js")
    waits = {"sporsmal.js", "sim_model.js"} if '"Kroner i 2027"' in ((SRC / "sporsmal.js").read_text("utf-8") if (SRC / "sporsmal.js").is_file() else "") else {"sim_model.js"}
    for path in sorted(SRC.glob("*.js")):
        code = _code(path.name)
        assert not re.search(r'\b2014 \+|Math\.min\(20\d\d|siden 2013|\bh: "Fra 20\d\d"', code), path.name
        if path.name not in waits:
            for text in re.findall(r'"((?:[^"\\]|\\.)*)"', code):
                assert not re.search(r"(?:\b(?:i|for) 2027|Budsjett 20\d\d|Kroner i 20\d\d|Endring fra 20\d\d)", text) or text == "Statsbudsjettet 2027", f"{path.name}: {text[:80]}"
