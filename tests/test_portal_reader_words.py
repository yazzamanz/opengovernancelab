"""The portal names things as a reader names them, never by an internal id or a source's code (issue #224).

Three cases from a persona test of the live site: a regulation's chapters and appendices shown as "§ kapII" and
"§ vedlegg3", Stortinget's procedure name "KLovforslag fra Regjeringen" set in the text of a case, and Stortinget's
codes for the events of a case (REFS, BEH1LOV, …) shown as words. The label rule exists twice, in the API
(``ogl_publish.api.section_label``, for the Explore view and the feed) and in the page (``core.js``); both are run here
on the same cases, so the two cannot drift apart.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.api import section_head, section_label

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CORE = (SRC / "core.js").read_text("utf-8")
STORTING = (SRC / "storting.js").read_text("utf-8")

# (number, title, what the reader sees). The first rows are the shapes the persona test found in the build.
CASES = [
    ("kapII", "II", "Kapittel II"),
    ("kapIII", "III", "Kapittel III"),
    ("kapIV", None, "Kapittel IV"),
    ("kap3", "3. Delegering av myndighet", "Kapittel 3. Delegering av myndighet"),
    ("vedlegg3", "Vedlegg 3 Skjema for melding", "Vedlegg 3 Skjema for melding"),
    ("vedlegg3", None, "Vedlegg 3"),
    # a title that does not carry the part's number is shown alone: the name may be made from the title, and a chapter
    # that does not exist is never made up (QA on PR 237: "Kapittel R Råd og utvalg")
    ("kapR", "Råd og utvalg", "Råd og utvalg"),
    ("kapI", "Rule I Jettison of Cargo", "Rule I Jettison of Cargo"),
    ("kapB", "Kapitel B.", "Kapitel B."),
    ("kapI", "a. I alminnelighet.", "a. I alminnelighet."),
    ("kap2", "Saksbehandling", "Saksbehandling"),
    ("kapII", "IIa", "IIa"),
    ("Delegering", "Delegering", "Delegering"),
    ("Vedlegg-til-punkt-11.-Instruks-f", "Vedlegg til punkt 11. Instruks for", "Vedlegg til punkt 11. Instruks for"),
    # a part whose number is a bare figure, titled as a chapter: the title says what it is, with no "§" before it
    ("3", "Kapittel 3. Tilsyn", "Kapittel 3. Tilsyn"),
    # sections and articles are as before
    ("7", "Krav til næringsmidler", "§ 7 Krav til næringsmidler"),
    ("3-2", "§ 3-2. Vilkår", "§ 3-2"),
    ("14–91", None, "§ 14–91"),
    ("art-5", "Formål", "Art. 5 Formål"),
    ("7", "Kapitteloverskrift", "§ 7 Kapitteloverskrift"),
    ("4", "Kapittel 3. Feil kapittel", "§ 4 Kapittel 3. Feil kapittel"),
]


@pytest.mark.parametrize("number, title, expected", CASES)
def test_the_api_names_a_chapter_or_appendix_by_its_own_label(number, title, expected):
    assert section_label(number, title) == expected
    assert not re.search(r"§\s*(kap|vedlegg|del)", section_label(number, title), re.I)


# (number, the head without a title). The head names a chapter's number only when the name holds a figure or a roman
# numeral of two letters or more; a letter gets the word alone, and a slug made from a title names no part (QA on PR 237).
HEADS = [
    ("kapII", "Kapittel II"), ("kapIV", "Kapittel IV"), ("kap3", "Kapittel 3"), ("kap12a", "Kapittel 12a"), ("vedlegg3", "Vedlegg 3"),
    ("delIII", "Del III"), ("kapR", "Kapittel"), ("kapN", "Kapittel"), ("kapB", "Kapittel"), ("kapI", "Kapittel"), ("vedlegg", "Vedlegg"),
    ("Delegering-til-Longyearbyen-loka", "Del av dokumentet"), ("Delegering", "Del av dokumentet"),
    ("Vedlegg-til-punkt-11.-Instruks-f", "Del av dokumentet"),
    ("7", "§ 7"), ("14–91", "§ 14–91"), ("art-5", "Art. 5"),
]


@pytest.mark.parametrize("number, expected", HEADS)
def test_the_head_alone_names_no_chapter_the_name_does_not_hold(number, expected):
    assert section_head(number) == expected


def _rule_from_core_js() -> str:
    start = CORE.index("const PART_WORDS")
    end = CORE.index("\n}\n", CORE.index("function sectionLabel")) + 3
    return CORE[start:end]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_page_uses_the_same_rule_as_the_api(tmp_path):
    script = tmp_path / "labels.js"
    script.write_text(_rule_from_core_js() + "\nconst cases = " + json.dumps(CASES, ensure_ascii=False) + ";\n"
                      "const heads = " + json.dumps(HEADS, ensure_ascii=False) + ";\n"
                      "process.stdout.write(JSON.stringify([cases.map(([n, t]) => sectionLabel(n, t)), heads.map(([n]) => sectionHead(n))]));\n", "utf-8")
    got = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True, check=True).stdout)
    labels, heads = got
    assert labels == [expected for _, _, expected in CASES]
    # the head alone, as the explorer's boxes and the links of a reference show it
    assert heads == [expected for _, expected in HEADS]


def test_a_sections_own_page_names_a_part_by_its_title():
    # the trail and "Hva henger sammen med …" on the section's page and in the lab have the title, and use it
    explorer = (SRC / "explorer.js").read_text("utf-8")
    lab = (SRC / "lab.js").read_text("utf-8")
    assert "const sectionNameWithTitle = (number, title) => sectionPart(number) ? short(sectionLabel(number, title), 40) : sectionName(number);" in explorer
    assert "const name = sectionNameWithTitle(s.number, s.title)" in explorer and "name = sectionNameWithTitle(s.number, s.title)" in lab
    assert "name = sectionName(s.number)" not in explorer + lab


def test_no_part_of_the_page_puts_a_paragraph_sign_before_a_number_by_itself():
    # every "§ " + number goes through sectionHead or sectionLabel in core.js, which know a part from a section
    for part in SRC.glob("*.js"):
        text = part.read_text("utf-8")
        found = re.findall(r'"§ " \+ \w', text)
        assert found == ([] if part.name != "core.js" else ['"§ " + n']), (part.name, found)


def test_a_case_shows_no_procedure_name_and_no_event_code_as_text():
    # Stortinget's codes for the events stay in the data and in the tooltip of the line; they are not set as text
    assert 'el("code", {}, e.code)' not in STORTING
    assert 'title: e.code ? "Stortingets kode for hendelsen: " + e.code : null' in STORTING
    assert "Koden etter trinnet" not in STORTING
    # the procedure is kept as Stortinget names it, unchanged, in the tooltip of the case type; never in the line itself
    assert STORTING.count("c.procedure") == 2
    assert 'title: c.procedure ? "Saksgangen slik Stortinget navngir den: " + c.procedure : null' in STORTING
    assert "[c.case_type, c.procedure" not in STORTING
