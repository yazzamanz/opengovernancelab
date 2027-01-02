"""Each form on /tvilling/ has the ministry Enhetsregisteret has above its owner, so that Departement can say who is behind the forms that take businesses the most time (issue #1562).

The build ties the form by its owner's organisation number (``steps/forms.py``); the page gets one tie for each owner (``tvilling/bodies.py``) and gives every form of the owner
that ministry (``strommer.js``). An owner the register has under no ministry is left out, and the answer counts its forms. The page's own code is run in node."""

from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from node_script import run_node
from ogl_publish.steps import forms, stateservices
from ogl_publish.tvilling import bodies
from ogl_publish.tvilling.common import Source
from test_publish import FORM2, make_build

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "tvilling" / "src"
VARS, FLATER, STROMMER = ((SRC / n).read_text("utf-8") for n in ("analyse-variabler.js", "analyse-flater.js", "strommer.js"))
SKATTEETATEN = "974761076"
# Skatteetaten's hours a year on the Skjemaer surface, as #1556 read them from the live build
TAX_HOURS = 4_740_923


def _node(code: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    done = run_node(code)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


# ---- The list of bodies, from Enhetsregisteret ----
def test_every_form_owner_the_register_puts_under_a_ministry_is_on_the_list_with_its_page():
    listed = {r["organisation_number"]: r for r in map(json.loads, stateservices.BODIES_FILE.read_text("utf-8").splitlines())}
    assert listed[SKATTEETATEN]["ministry"] == "Finansdepartementet"
    for number in ("986965610", "982531950", "874761532", "972417920", "972417831"):   # Helfo, Politidirektoratet, Økokrim, UD, JD: the owners added for the forms
        assert listed[number]["url"] == "https://virksomhet.brreg.no/nb/oppslag/enheter/" + number and listed[number]["read_on"]
    for number in ("985198292", "983609155"):   # Avinor AS and Enova SF: the register has no unit above them, so nothing is guessed
        assert number not in listed


def test_the_script_adds_new_bodies_and_keeps_the_ones_not_asked_for(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import public_bodies

    out = tmp_path / "bodies.jsonl"
    old = {"body": "Skatteetaten", "organisation_number": SKATTEETATEN, "register_name": "SKATTEETATEN", "asked_for": None, "ministry": "Finansdepartementet", "url": "u", "read_on": "2026-12-27"}
    out.write_text(json.dumps(old, ensure_ascii=False) + "\n", "utf-8")
    register = {"1": {"navn": "HELFO", "overordnetEnhet": "2"}, "2": {"navn": "HELSE- OG OMSORGSDEPARTEMENTET"}, "3": {"navn": "AVINOR AS"}}
    monkeypatch.setattr(public_bodies, "OUT", out)
    monkeypatch.setattr(public_bodies, "unit", lambda number: register[number])
    asked = tmp_path / "asked.jsonl"
    asked.write_text('{"body": "Helfo", "organisation_number": "1"}\n{"body": "Avinor AS", "organisation_number": "3"}\n', "utf-8")
    assert public_bodies.main(str(asked)) == 0
    rows = [json.loads(line) for line in out.read_text("utf-8").splitlines()]
    assert [(r["body"], r["ministry"]) for r in rows] == [("Helfo", "Helse- og omsorgsdepartementet"), ("Skatteetaten", "Finansdepartementet")]
    assert rows[1] == old


# ---- The build: the form table ----
def test_a_form_carries_the_ministry_above_its_owner_and_where_that_comes_from(tmp_path: Path):
    rows = {r["id"]: r for r in make_build(tmp_path).rows("form")}
    tax = rows[FORM2]
    assert tax["owner_organisation_number"] == SKATTEETATEN and tax["ministry"] == "Finansdepartementet"
    assert tax["ministry_source"]["url"] == "https://virksomhet.brreg.no/nb/oppslag/enheter/" + SKATTEETATEN and tax["ministry_source"]["unit"] == "SKATTEETATEN"
    assert all(r["ministry"] for r in rows.values())   # both owners of the small build are on the list


def test_an_owner_the_list_does_not_have_gets_no_ministry(tmp_path: Path):
    build = make_build(tmp_path / "b")
    only = tmp_path / "bodies.jsonl"
    only.write_text("\n".join(line for line in stateservices.BODIES_FILE.read_text("utf-8").splitlines() if SKATTEETATEN not in line) + "\n", "utf-8")
    build.inputs = [replace(i, path=str(only)) if i.name == stateservices.BODIES else i for i in build.inputs]
    build.checks.clear()
    for name in ("form", "form_link"):
        build.tables.pop(name)
    forms.run(build, {})
    tax = next(r for r in build.rows("form") if r["id"] == FORM2)
    assert (tax["ministry"], tax["ministry_source"]) == (None, None)
    assert build.notes["forms"]["bodies_without_a_ministry"] == ["SKATTEETATEN"]


def test_a_number_the_list_has_under_two_ministries_is_left_out(tmp_path: Path):
    path = tmp_path / "bodies.jsonl"
    row = {"body": "A", "organisation_number": "1", "register_name": "A", "asked_for": None, "url": "u", "read_on": "2027-01-01"}
    path.write_text("".join(json.dumps({**row, **more}) + "\n" for more in ({"ministry": "Finansdepartementet"}, {"body": "B", "ministry": "Utenriksdepartementet"})), "utf-8")
    assert forms.ministries_of(path) == {}


# ---- The page's data: one tie for each owner ----
def _source(tmp_path: Path, rows: list[dict]) -> Source:
    (tmp_path / "data").mkdir(parents=True)
    (tmp_path / "data" / "pyramid.json").write_text(json.dumps({"ministries": ["Finansdepartementet", "Helse- og omsorgsdepartementet", "Utenriksdepartementet"]}), "utf-8")
    (tmp_path / "data" / "forms.json").write_text(json.dumps(rows), "utf-8")
    return Source(tmp_path)


def _form(owner: str, ministry: str | None, url: str | None = "https://virksomhet.brreg.no/nb/oppslag/enheter/1") -> dict:
    return {"owner_name": owner, "ministry": ministry, "ministry_source": ministry and {"unit": owner, "url": url, "read_on": "2027-01-01"}}


def test_the_page_gets_the_ministry_of_each_owner_by_the_name_it_shows(tmp_path: Path):
    found = bodies.form_ministries(_source(tmp_path, [
        _form("SKATTEETATEN", "Finansdepartementet"), _form("SKATTEETATEN", "Finansdepartementet"), _form("HELFO", "Helse- og omsorgsdepartementet", "h"),
        _form("AVINOR AS", None), _form("MIDLERTIDIG ETAT", "Et departement som ikke finnes"),
    ]))
    assert found == {"Helfo": [1, "h"], "Skatteetaten": [0, "https://virksomhet.brreg.no/nb/oppslag/enheter/1"]}


def test_the_tie_is_read_from_the_forms_file_the_real_export_writes(tmp_path: Path):
    """The export writes ``ministry_source`` as the database keeps a json column, as text: the page's data reads it from there (QA on #1588)."""
    from ogl_publish.export import export
    from ogl_publish.store import load

    export(load(make_build(tmp_path / "b").write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist")
    # the small build's laws name two ministries only; Finansdepartementet is added to them, and the forms file stays as the export wrote it
    pyramid = tmp_path / "dist" / "data" / "pyramid.json"
    whole = json.loads(pyramid.read_text("utf-8"))
    pyramid.write_text(json.dumps({**whole, "ministries": [*whole["ministries"], "Finansdepartementet"]}), "utf-8")
    source = Source(tmp_path / "dist")
    tax = next(f for f in source.read("forms.json") if f["owner_name"] == "SKATTEETATEN")
    assert tax["ministry"] == "Finansdepartementet" and isinstance(tax["ministry_source"], str)
    found = bodies.form_ministries(source)
    assert found["Skatteetaten"] == [source.pyramid["ministries"].index("Finansdepartementet"), "https://virksomhet.brreg.no/nb/oppslag/enheter/" + SKATTEETATEN]


# ---- The page: the forms, the analysis and its answer ----
FORMS_ROW = re.search(r"dep: (DATA\.fdep\?\.\[f\[1\]\]\?\.\[0\] \?\? -1),\n\s*depAt: (DATA\.fdep\?\.\[f\[1\]\]\?\.\[1\] \|\| null),", STROMMER)
WITHOUT = re.search(r"function formsWithoutDep\(\) \{.*?\n\}\n", VARS, re.S)


def _page(forms_: list[list], fdep: dict) -> str:
    """The page's own code for a form's ministry, for @deptimer and for the count of forms without one, over forms given as ``[name, owner, hours]``."""
    assert FORMS_ROW and WITHOUT, "the page has the code this test runs"
    return ("const nf = (v) => String(v), noV = (v) => v == null || v === '', num = (s) => Math.round(Date.parse(s) / 864e5), TODAY = num('2027-01-01');\n"
            f"const DATA = {{ docs: [], fdep: {json.dumps(fdep)} }}, ORG = null, KOM = null, who = () => ({{ a: new Set(), f: new Set() }}), colH = () => null, depName = (d) => 'D' + d;\n"
            f"const rows = {json.dumps(forms_)}.map((f) => ({{ name: f[0], owner: f[1], hours: f[2], dep: {FORMS_ROW.group(1)}, depAt: {FORMS_ROW.group(2)} }}));\n"
            "const U = [{ id: 'lover', rows: [], cols: [] }, { id: 'skjemaer', rows }], surf = (id) => U.find((u) => u.id === id);\nlet A = { rows: [] };\n"
            + VARS + "\n")


FDEP = {"Skatteetaten": [0, "https://virksomhet.brreg.no/nb/oppslag/enheter/974761076"], "Helfo": [1, "h"]}
FORMS = [["Skattemelding", "Skatteetaten", TAX_HOURS - 923], ["A-melding", "Skatteetaten", 923], ["Refusjon", "Helfo", 0], ["Reisegaranti", "Reisegarantifondet", 40], ["Billettmelding", "Avinor AS", 60]]


def test_forms_carry_the_ministry_of_their_owner_and_its_page():
    done = _node(_page(FORMS, FDEP) + "console.log(JSON.stringify(rows.map((r) => [r.dep, r.depAt])));")
    assert done == [[0, FDEP["Skatteetaten"][1]], [0, FDEP["Skatteetaten"][1]], [1, "h"], [-1, None], [-1, None]]


def test_skatteetatens_hours_land_under_finansdepartementet_and_only_ministries_with_hours_have_the_figure():
    # 0 is Finansdepartementet, 1 has only a form with no time, 2 has no form
    assert _node(_page(FORMS, FDEP) + "console.log(JSON.stringify([0, 1, 2].map((dep) => FV['@deptimer'].v({ dep }))));") == [TAX_HOURS / 1000, None, None]


def test_the_answer_says_how_many_forms_have_no_ministry_and_whose_they_are():
    said = _node(_page(FORMS, FDEP) + "console.log(JSON.stringify(formsWithoutDep()));")
    assert said == "2 av 5 skjemaer er ikke med, fordi Enhetsregisteret ikke har noe departement over etaten som eier dem: Avinor AS, Reisegarantifondet. De har til sammen 100 timer i året."
    assert _node(_page(FORMS[:3], FDEP) + "console.log(JSON.stringify(formsWithoutDep()));") == ""


def test_the_question_is_offered_again_in_plain_words_with_the_count_and_both_sources():
    sys.path.insert(0, str(ROOT / "scripts" / "kommune_briefs"))
    from brief import called_saving

    tried = re.search(r'\["(Hvem står bak skjemaene som tar mest tid for bedriftene\?)", "@deptimer", "rad", \{[^\n]*say: \(\) => formsWithoutDep\(\)', FLATER)
    assert tried and called_saving(tried.group(1)) == []
    assert "Hvem kan spare bedriftene" not in FLATER
    assert '"@deptimer": { src: [FORMSRC, BODYSRC]' in FLATER and 'BODYSRC = ["Enhetsregisteret, overordnet enhet", "https://data.brreg.no/enhetsregisteret/api/enheter"]' in FLATER
    words = json.loads((ROOT / "site" / "tvilling" / "en" / "words.json").read_text("utf-8"))
    assert any("Hvem står bak skjemaene som tar mest tid for bedriftene?" in part for part in (words, *(v for v in words.values() if isinstance(v, dict))))
