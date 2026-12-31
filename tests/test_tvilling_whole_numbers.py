"""A number is not split over two lines: «av 9 491» stood on a phone as «av 9» and «491» (30 December 2026)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


@pytest.mark.skipif(not shutil.which("node"), reason="no node")
@pytest.mark.parametrize(("text", "shown"), [
    ("er endret siden 30. desember 2016, av 9 491", "er endret siden 30. desember 2016, av 9~491"), ("1 234 567 kroner", "1~234~567 kroner"), ("i 2027 200 saker", "i 2027 200 saker"),
    ("3 rader", "3 rader"), ("2 174 mrd. kr", "2~174 mrd. kr"), (None, None)])
def test_the_space_inside_a_number_does_not_break_and_other_spaces_do(text: str | None, shown: str | None):
    line = re.search(r"^  unbroken = (.+?),\n  calm = ", (SRC / "grunn.js").read_text("utf-8"), re.M | re.S)[1]
    done = run_node(f"const unbroken = {line};\nconsole.log(JSON.stringify(unbroken({json.dumps(text)})))")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == (shown and shown.replace("~", "\u00a0"))


def test_the_figures_beside_the_picture_and_the_headings_of_the_table_use_it():
    assert "c.hw() : unbroken(name))" in (SRC / "tabell.js").read_text("utf-8")   # «Netto innflytting per 1 000»
    assert "unbroken(nf(circ.length))" in (SRC / "krav.js").read_text("utf-8")
    assert 'el("strong", {}, unbroken(v)), el("span", {}, unbroken(w))' in (SRC / "tilstand.js").read_text("utf-8")
