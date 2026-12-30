"""What the two files from a table say of themselves (issue #1322): the period, the day, the filters and each column's own words; the year of each
figure in Min kommune; the laws behind its rows; and a count of nought written as 0, not left empty as if it were not known."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"


def _text(name: str) -> str:
    return (SRC / name).read_text("utf-8")


def _upto(name: str, begins: str, ends: str) -> str:
    text = _text(name)
    at = text.index(begins)
    return text[at:text.index(ends, at)]


def _run(program: str) -> object:
    if not shutil.which("node"):
        pytest.skip("no node")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


# The two files, as pyramide.js writes them, with the rest of the page given here in a simple form
FILES = _upto("pyramide.js", "const BYAI =", "/* ---- Views with a name") + _upto("pyramide.js", "function sheet()", "/* ---- The panes")
COUNT0 = "const " + re.search(r"count0 = \(v\) => .*?\}\),", _text("flater.js"))[0][:-1] + ";"
PAGE = """
const nf = (n) => String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, " "), say = (d) => "dag " + d, num = () => 99, iso = () => "2025-01-01",
  depName = () => "Dep", fOf = (c) => c.flt || null, fWords = () => "", focus = () => [], kiWords = () => "KI", readOn = () => "Hentet 1. desember 2026.",
  MIXED = "modellene", WHEN = "desember 2026", LES = "https://x.no/les/dokument/", SOURCE = {}, srcName = () => "Kilden", surfN = (id) => "Flaten " + id,
  HOMEURL = "https://forvaltningstvilling.no/tvilling/", refText = () => "", ownP = () => S, DATA = { docs: [] }, checked = new Set();
let A, S, PK = null;
const pkNow = () => PK, shownCols = () => A.cols.map((_, i) => i), tabRows = () => A.rows;
"""


def _files(surface: str, state: str = '{ from: 1, t: 2, dep: "", kinds: new Set([0]), q: "" }') -> dict[str, str]:
    said = _run(PAGE + COUNT0 + FILES + f"""
      A = {surface}; S = {state};
      console.log(JSON.stringify({{ ai: context()[1], sheet: sheet() }}));""")
    assert isinstance(said, dict)
    return said


LAWS = """{ id: "lover", name: "Lover", title: "Lovene", src: "Lovdata.", kinds: [["Lov"]], rows: [{ id: 1, i: 0, name: "Matloven", n: [0, 4, 0] }, { id: 2, i: null, name: "Ikke en lov", n: [null, null, null] }],
  cols: [{ h: "Veiledere", n: 1, ...count0((r) => r.n[0]) }, { h: "Forskrifter", n: 1, ...count0((r) => r.n[1]), tip: "Forskrifter gitt med hjemmel i loven." }, { h: "Venter", n: 1, ...count0((r) => r.n[2]) }] }"""


def test_a_count_of_nought_is_0_in_both_files_and_empty_only_where_nothing_was_counted():
    said = _files(LAWS)
    assert "| Matloven | 0 | 4 | 0 | " in said["ai"], "Matloven has no guide linked to it: that is a count, not a gap"
    assert "| Ikke en lov | – | – | – | " in said["ai"]
    assert "Tomme felt og «–» betyr at kilden ikke sier det eller at det ikke gjelder raden, ikke at det er null." in said["ai"]
    assert "0 i en telling betyr at vi ikke har funnet noen i dataene våre" in said["ai"]
    rows = said["sheet"].lstrip("\ufeff").split("\r\n")
    assert rows[0] == "Navn;Veiledere;Forskrifter;Venter;Lenke" and rows[1] == "Matloven;0;4;0;" and rows[2] == "Ikke en lov;;;;"


def test_the_table_still_shows_a_stroke_for_nought():
    said = _run("const nf = String;" + COUNT0 + """
      const c = count0((r) => r.n);
      console.log(JSON.stringify([c.v({ n: 0 }), c.f({ n: 0 }), c.f({ n: 3 }), c.v({ n: null }), c.f({ n: null })]));""")
    assert said == [0, "–", "3", None, "–"]


def test_no_count_on_the_laws_surface_turns_nought_into_nothing():
    code = _text("flater.js")
    for h in ("Venter", "Forskrifter", "Veiledere", "Skjemaer"):
        line = re.search(rf'\{{ h: "{h}", n: 1, wd: \d+, (.*?) \}},\n', code)[1]
        assert line.startswith("...count0(") and "|| null" not in line, h
    services = code[code.index('h: "Tjenester",\n          ki: 1,'):code.index('{ h: "Skjemaer"')]
    assert "...count0(" in services and "|| null" not in services


def test_the_spreadsheet_says_below_the_rows_what_it_is_when_and_what_each_column_is():
    said = _files(LAWS.replace('title: "Lovene"', 'title: "Lovene", cols0: 0').replace('{ h: "Veiledere"', '{ h: "Veiledere", flt: { in: ["Ja"] }'))
    rows = said["sheet"].lstrip("\ufeff").split("\r\n")
    assert rows[0].startswith("Navn;"), "the first line is still the headings"
    after = rows[rows.index(""):]
    for line in ("Om filen", "Flate;Flaten lover: Lovene", "Adresse;https://forvaltningstvilling.no/tvilling/#lover", "Hentet;Hentet 1. desember 2026.",
                 "Lastet ned;dag 99", "Periode;dag 1 til dag 2", "Filter på veiledere;Ja", "Rader;2, hele utvalget", "Kilder;Lovdata.",
                 "Kolonnene", "Forskrifter;Forskrifter gitt med hjemmel i loven."):
        assert line in after, line
    assert "- Forskrifter: Forskrifter gitt med hjemmel i loven." in said["ai"] and "- Periode: dag 1 til dag 2" in said["ai"]


def test_a_surface_that_goes_by_the_year_gives_the_years():
    said = _files(LAWS.replace('id: "lover"', 'id: "kommune", yearly: ["2025", "2026"], yr: (t) => String(2024 + t)'))
    assert "- Periode: 2025 til 2026" in said["ai"] and "Periode;2025 til 2026" in said["sheet"]


def test_a_surface_without_a_timeline_gives_no_period_but_the_day():
    said = _files(LAWS.replace('id: "lover"', 'id: "min", notime: 1'))
    assert "Periode" not in said["ai"] and "Periode" not in said["sheet"]
    assert "- Lastet ned: dag 99" in said["ai"] and "Lastet ned;dag 99" in said["sheet"]


def test_each_figure_in_min_kommune_has_its_year_in_the_table_and_both_files():
    code = _text("samme-tid.js")
    assert "yr: f[7] ?? null," in code, "the year the build has for the figure, kommune.js shows it as f[7] in the details"
    column = "(" + _upto("samme-tid.js", '{\n        h: "År",', '\n      n2("Verdi"').rstrip().rstrip(",") + ")"
    said = _files(f"""{{ id: "min", notime: 1, name: "Min kommune", title: "Kvinesdal", src: "SSB.", kinds: [["Tall"], ["Lov og forskrift"]],
      rows: [{{ id: 1, name: "Institusjon, kr per døgn", yr: 2025 }}, {{ id: 2, name: "Barnehageloven", yr: null }}], cols: [(() => {{ const G = "x"; return {column}; }})()] }}""")
    assert "| Institusjon, kr per døgn | 2025 |" in said["ai"] and "| Barnehageloven |  |" in said["ai"]
    rows = said["sheet"].lstrip("\ufeff").split("\r\n")
    assert rows[0] == "Navn;År;Lenke" and rows[1] == "Institusjon, kr per døgn;2025;" and rows[2] == "Barnehageloven;;"
    assert "År;Året tallet gjelder for." in rows
    sets = _text("flere-valg.js")
    assert '"": ["Slags", "Tema", "Hos kommunen", "År",' in sets and '0: ["Tema", "Hos kommunen", "År",' in sets, "shown where the figures are"


def test_the_figure_on_the_kommune_map_is_named_with_its_year_and_its_own_source():
    code = _text("olje.js")
    assert 'ft: () => m().name + ", " + yr(S.t) + ". Kilde: " + m().src[0]' in code and 'ft: () => m().name + ", " + m().years[0] + ". Kilde: " + m().src[0]' in code
    assert '{ h: "Kilde for tallet på kartet", off: 1, v: () => m().src[0], l: () => m().src[1] }' in code and 'put3(old["Kilde for tallet på kartet"]);' in _text("temaer.js")
    said = _files("""{ id: "kommune", name: "Kommune", title: "Kommunene", src: "SSB.", kinds: [["Kommuner"]], rows: [{ id: 1, name: "Bø" }],
      cols: [{ h: "Tallet på kartet", n: 1, v: () => 11, tip: "Det du har valgt", ft: () => "Barn i barnehage, 2025. Kilde: SSB, tabell 12562" }] }""")
    assert "Tallet på kartet;Barn i barnehage, 2025. Kilde: SSB, tabell 12562" in said["sheet"].split("\r\n")


def test_the_rows_of_min_kommune_give_their_laws_to_the_file():
    rules = _upto("nedlasting.js", "const under1 = () => {", "  fileId =").rstrip().rstrip(",") + ";"
    said = _run("""
      const DATA = { docs: [["Lov", 0], ["Forskrift", 1], ["Veileder", 2], ["Tjeneste", 3]], links: [] },
        surf = () => ({ rows: [] });
      """ + rules + """
      console.log(JSON.stringify([rulesOf({ di: 0 }), rulesOf({ di: 2 }), rulesOf({ svc: { base: [1, 2] } }), rulesOf({ o: [1, 2, 3] })]));""")
    assert said == [[0], [], [1], []]
