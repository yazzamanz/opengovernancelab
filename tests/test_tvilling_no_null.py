"""Nothing that is not there is written on the page: no «null» from a missing part, and no button without its picture."""
import re
from pathlib import Path

import pytest

SRC = Path(__file__).parents[1] / "site" / "tvilling" / "src"
CODE = {p.name: p.read_text("utf-8") for p in sorted(SRC.glob("*.js"))}
CALL = re.compile(r"\.(?:replaceChildren|replaceWith|append|prepend|before|after)\(")


def _nulls(code: str) -> list[str]:
    """The arguments of the browser's own calls that can be null: it writes null as a word, while el() leaves it out.
    The code is laid out by a formatter, so an argument stands two steps in from the line of the call, or on that line."""
    found, lines = [], code.split("\n")
    for i, line in enumerate(lines):
        if not CALL.search(line):
            continue
        if not line.endswith("("):
            found += [line.strip()] if re.search(r"(?:: null|&& [^,]+)\);?$", line) and ".filter(" not in line else []
            continue
        step = len(line) - len(line.lstrip())
        for arg in lines[i + 1 :]:
            deep = len(arg) - len(arg.lstrip())
            if arg.strip() and deep <= step:
                break
            if (deep == step + 2 and re.search(r": null,?$|^\s*[^\s\"(]+ && ", arg)) or (deep == step + 4 and re.match(r"\s*: null,?$", arg)):
                found.append(arg.strip())
    return found


@pytest.mark.parametrize("name", CODE)
def test_no_call_can_write_null_as_a_word(name):
    assert _nulls(CODE[name]) == []


def test_the_check_sees_the_three_ways_it_was_written():
    assert _nulls('  p.replaceChildren(\n    a(),\n    gone\n      ? el(\n          "p",\n        )\n      : null,\n  );\n')
    assert _nulls("  p.replaceChildren(\n    lk ? kom(lk) : null,\n  );\n")
    assert _nulls("  p.append(lk ? kom(lk) : null);\n")
    assert not _nulls('  p.append(\n    el(\n      "p",\n      lk ? kom(lk) : null,\n    ),\n  );\n')


def test_every_picture_a_button_asks_for_is_there():
    sets = [m[1] for code in CODE.values() for m in re.finditer(r"(?:const ICO = |Object\.assign\(ICO, )\{(.*?)\n?\s*\};?", code, re.S)]
    have = {k for block in sets for k in re.findall(r"(\w+):\s*'<", block)}
    parts = re.search(r"const PARTI = \{(.*?)\n  \},", CODE["start.js"], re.S)[1]
    asked = set(re.findall(r'\w+: \["[^"]+", "(\w+)"\]', parts))
    for code in CODE.values():
        asked |= set(re.findall(r'\bPARTI\.\w+ = \["[^"]+", "(\w+)"\]', code)) | set(re.findall(r'\bico\("(\w+)", ', code))
    assert {"book", "sheet"} <= asked and asked <= have, asked - have
