"""Analyser on /tvilling/: each figure names the file, table or address its numbers come from, and the year they are for (issue #1556, part D: faults 17 to 20).

The checks run the page's own code in node: the sources of each surface, and the sources a figure gets from the columns it shows."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

import pytest

from node_script import run_node

SRC = Path(__file__).resolve().parents[1] / "site" / "tvilling" / "src"
FLATER, FIGUR, FLATE = ((SRC / n).read_text("utf-8") for n in ("analyse-flater.js", "analyse-figur.js", "flater.js"))
WORDS = json.loads((SRC.parent / "en" / "words.json").read_text("utf-8"))["text"]
# The front pages issue #1556 found as sources, and the pages one level under them that are no table or file either
# data.stortinget.no/eksport answers 404 by itself (QA on #1564); the build reads the cases at /eksport/saker
FRONT = {"data.stortinget.no/eksport", "lovdata.no/", "www.regjeringen.no/", "www.ssb.no/statbank", "data.brreg.no/oppgaveregisteret/", "eur-lex.europa.eu/", "data.stortinget.no/", "data.norge.no/", "lovdata.no/register/lovtidend"}
PACKS = ("gjeldende-lover.tar.bz2", "gjeldende-sentrale-forskrifter.tar.bz2")


def _node(tail: str):
    if not shutil.which("node"):
        pytest.skip("node is not here")
    code = FLATER.split("  ANAMON = [")[0].rstrip().rstrip(",") + ";"
    own = re.search(r"\nfunction fSrcOf\(n\) \{.*?\n\}\n", FLATER, re.S)
    assert own, "the sources of a figure are worked out in one place"
    done = run_node("const Y10 = 0, TODAY = 0, iso = (t) => t, fHueW = (n) => n.by;\nlet A = { rows: [] }, S = {};\n" + code + own.group(0) + tail)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def _figure(surface: str, y: str, x: str | None = None, by: str | None = None, sz: str | None = None):
    """What the source line under a figure of the surface names, for these columns"""
    col = lambda h: "null" if h is None else json.dumps({"h": h})
    return _node(f"const F = ANAF[{json.dumps(surface)}];\nconsole.log(JSON.stringify(fSrcOf({{ F, ym: {col(y)}, xm: {col(x)}, by: {col(by)}, sz: {col(sz)} }})));")


def _all_sources():
    return _node("""const L = [];
for (const [id, F] of [...Object.entries(ANAF), ["dep", ANAFDEP]]) {
  for (const s of F.src) L.push([id, ...s]);
  for (const p of Object.values(F.srcBy || {})) for (const s of p.src || []) L.push([id, ...s]);
}
console.log(JSON.stringify(L));""")


def test_no_source_of_a_figure_is_a_front_page():
    found = _all_sources()
    assert len(found) > 20
    for surface, name, url in found:
        where = urlparse(url)
        assert where.scheme == "https" and name, (surface, url)
        assert where.netloc + where.path not in FRONT and where.path.strip("/"), (surface, name, url)


def test_lovdata_is_named_by_its_open_packs_and_their_file_names():
    lovdata = [(s, n, u) for s, n, u in _all_sources() if "lovdata" in u]
    assert lovdata
    for surface, name, url in lovdata:
        assert url.startswith("https://api.lovdata.no/v1/publicData/get/"), (surface, url)
        file = url.rsplit("/", 1)[1]
        assert file in PACKS and file in name and name.endswith("(stor fil)"), (surface, name)  # a press starts a download of the whole pack
    assert {u.rsplit("/", 1)[1] for surface, _, u in lovdata if surface == "lover"} == set(PACKS)


def test_the_reports_and_their_minutes_name_the_register_they_come_from_alone():
    """Fault 17: «Hvilke rapporter tar mest tid?» named Lovdata and regjeringen.no; the minutes are Kommunalt rapporteringsregister's."""
    said = _figure("krav", "Minutter per rapport", by="Hvem ber om det")
    assert said["src"] == [["Kommunalt rapporteringsregister, rapporteringsplikter", "https://data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter"]]
    # a figure of the demands themselves still names the laws and the circulars
    names = [n for n, _ in _figure("krav", "n", x="Hvem ber om det")["src"]]
    assert names[0].startswith("Lovdata") and "regjeringen.no, rundskriv" in names and not any("rapporteringsregister" in n for n in names)


@pytest.mark.parametrize("y, x, by", [("n", "Område", "@skjema"), ("Kommuner med skjema", None, "Område"), ("@enkel", "Kommuner med skjema", "@kommer")])
def test_the_count_of_kommuner_with_a_form_names_where_the_forms_were_found(y, x, by):
    """Fault 18: the count comes from the kommuner's own web pages, as Regel-IDE found them, and said «Kilde: Lovdata»."""
    said = _figure("tjenester", y, x, by)
    assert said["src"][0] == ["Regel-IDE, kommunetjenester", "https://finnuro.github.io/regel-ide/kommunetjenester/"]
    assert any("kommunenes egne nettsider" in t and "innlogging" in t for t in said["notes"])
    assert _figure("tjenester", "n", "Område", "Hvem gir den")["notes"] == []


def test_a_kommune_where_no_form_was_found_is_not_said_to_lack_one():
    assert "Hvor mangler det skjema på nett?" not in FLATER
    assert '"Hvor har vi ikke funnet skjema på nett?", "n", "Område"' in FLATER
    assert "Hvor har vi ikke funnet skjema på nett?" in WORDS


@pytest.mark.parametrize("y", ["Milliarder kroner", "@lonn", "I staten, milliarder"])
def test_the_kroner_per_occupation_are_said_to_be_the_pages_own_reckoning_in_the_source_line(y):
    """Fault 19: that stood only under «Mer om tallene»."""
    said = _figure("administrasjon", y, "Gruppe")
    assert [n for n, _ in said["src"]] == ["SSB tabell 11418", "SSB tabell 09174"]
    assert any(t.startswith("Kronene per yrke er regnet ut av siden") for t in said["notes"])
    assert _figure("administrasjon", "Årsverk", "rad")["notes"] == []


@pytest.mark.parametrize("day, year", [("2026-12-31", 2025), ("2025-12-31", 2025), ("2025-06-30", 2024), ("2024-12-31", 2024), ("2023-03-01", 2023), ("2021-12-31", 2023)])
def test_the_year_over_a_figure_of_occupations_is_the_year_the_surface_reads(day, year):
    """Fault 19: the figures showed 2025 with no year. The year is the one flater.js reads the numbers for (yOf), worked out from the years the rows have."""
    rows = '[{ years: { 2023: [1], 2024: [1] } }, { years: { 2025: [1] } }]'
    assert _node(f"A = {{ rows: {rows} }}; S = {{ t: {json.dumps(day)} }};\nconsole.log(JSON.stringify(ANAF.administrasjon.yr()));") == year
    own = re.search(r"yOf = \(t\) => String\(clamp\(year\(t\) - \(iso\(t\)\.endsWith\(\"12-31\"\) \? 0 : 1\), 2023, 2025\)\)", FLATE)
    assert own, "the surface still reads its numbers the same way; if it changes, change ANAF.administrasjon.yr too"


def test_the_year_stands_over_the_figure_and_the_sources_go_into_the_file():
    assert '". Tallene er for " + n.F.yr()' in FLATER
    assert 'c.h !== "@vekst"' in FLATER, "a figure of the change from 2023 to 2025 says its years in its own name"
    assert "o.src.flatMap(" in FLATER and "o.notes.join(" in FLATER and "n.F.src.flatMap(" not in FLATER
    assert "fSrcOf(n).src.map((x) => [\"Kilde\", ...x])" in FIGUR and "n.F.src" not in FIGUR


def test_every_new_text_has_english():
    for text in ["Regel-IDE, kommunetjenester", "Kommunalt rapporteringsregister, rapporteringsplikter", "Oppgaveregisteret, skjema", ". Tallene er for ", "Om kildene", "SSB, PxWebApi", "Felles datakatalog, tjenester"]:
        assert text in WORDS, text
