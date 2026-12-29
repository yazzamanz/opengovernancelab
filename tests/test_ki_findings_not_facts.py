"""Issue #1314: faults KI believes it has found stood under "Fakta" on the ministries' pages, so they read as facts (AGENTS.md, rule 4).

What KI has found is KI's: it stands in the KI block, with model and date and "Ikke validert", and never under "Fakta"."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _file(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _box(case: str) -> list:
    """Draws the suggestions box from forslag.js with the actions of ``case``, and gives back the tree it drew."""
    if not shutil.which("node"):
        pytest.skip("no node")
    code = _file("forslag.js")
    suggest = code[code.index("function suggest(one) {"): code.index("// The choices at left")]
    is_ki = re.search(r"^  isKI = .*?;$", code, re.M).group(0).strip()
    program = (
        "const el = (t, a, ...k) => ({ t, c: (a && a.class) || '', k: k.flat(9).filter((x) => x != null && x !== false) }),\n"
        "  kib = (...w) => ({ t: 'kib', c: '', k: [], w }), out = (u, w) => ({ t: 'a', c: '', k: [w] }), nf = String, S = { focus: new Set() },\n"
        "  dlg = { replaceChildren(...k) { this.k = k; }, showModal() {}, close() {} }, $ = (id) => (id === 'dlg' ? dlg : { scrollIntoView() {} }),\n"
        "  actOf = () => [], follow = () => {};\n"
        "const " + is_ki.removesuffix(";") + ";\n"
        + case + "\nconst acts = () => ACTS;\n" + suggest + "\nsuggest();\nconsole.log(JSON.stringify(dlg.k));"
    )
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _text(n) -> str:
    return n if isinstance(n, str) else " ".join(_text(k) for k in n.get("k", []))


def _all(n, test):
    if isinstance(n, dict):
        if test(n):
            yield n
        for k in n.get("k", []):
            yield from _all(k, test)
    elif isinstance(n, list):
        for k in n:
            yield from _all(k, test)


def _under_fakta(tree) -> str:
    return " ".join(_text(d) for d in _all(tree, lambda n: n["t"] == "dl" and any(_text(k) == "Fakta" for k in n["k"])))


def _in_ki_block(tree) -> str:
    return " ".join(_text(d) for d in _all(tree, lambda n: "aib" in n["c"]))


MINISTRY = """let A = { id: "departement" };
const ACTS = [
  { id: "gamle", name: () => "Gamle forskrifter", fact: () => "Talt: 12 av 40 forskrifter.", read: "R" },
  { id: "feil", idea: 1, ki: ["27. desember 2026", "Claude Opus 5.6"], name: () => "KI har pekt på 126 mulige feil", fact: () => "KI har pekt på 126 steder.", read: "R" },
];"""

FAULTS = """let A = { id: "feil", findings: 1, mark: ["KI har pekt på mulige feil", "KI har lest lovene.", "27. desember 2026", "Claude Fable 5.2"] };
const ACTS = [{ id: "motsier", name: () => "3 mulige feil", fact: () => "KI mener at tallene ikke stemmer på 3 steder.", read: "R" }];"""


def test_a_fault_ki_has_found_on_a_ministry_stands_in_the_ki_block_and_not_under_fakta():
    tree = _box(MINISTRY)
    assert "KI har pekt på 126 steder." not in _under_fakta(tree), "an AI finding must never stand under «Fakta»"
    assert "KI har pekt på 126 steder." in _in_ki_block(tree) and "Ikke validert." in _in_ki_block(tree)
    marks = list(_all(tree, lambda n: n["t"] == "kib"))
    assert ["27. desember 2026", "Claude Opus 5.6"] == marks[-1]["w"][1:], "the KI block names the model and the date"
    assert "Talt: 12 av 40 forskrifter." in _under_fakta(tree), "a count from the data stays a fact"


def test_on_the_surface_of_faults_every_action_is_kis_and_carries_the_model_and_date_of_the_faults():
    tree = _box(FAULTS)
    assert _under_fakta(tree) == ""
    assert "KI mener at tallene ikke stemmer på 3 steder." in _in_ki_block(tree)
    assert list(_all(tree, lambda n: n["t"] == "kib"))[-1]["w"][1:] == ["27. desember 2026", "Claude Fable 5.2"]


def test_the_faults_are_kis_where_they_are_made():
    code = _file("strommer.js")
    faults = code[code.index("  const feil = {"): code.index("  const lab = ")]
    assert "findings: 1," in faults
    ministry = code[code.index('id: "feil",\n                idea: 1,'):]
    ministry = ministry[: ministry.index("go: [")]
    assert 'ki: madeBy("six.json feil"' in ministry


def test_no_text_on_the_faults_says_for_certain_that_there_is_a_fault():
    code = _file("strommer.js")
    for words in ("er det en feil", '"feil i utvalget"', "Hver prikk er en feil", '" feil i reglene"', "steder stemmer ikke"):
        assert words not in code, words
