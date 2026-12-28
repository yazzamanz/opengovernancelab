"""Oil, gas and electricity year by year, with the publishers' own forecasts (issue #1120). The fixtures are cut from the publishers' own pages and workbooks, read on 28 December 2026. No network."""

from __future__ import annotations

import functools
import html
import io
import json
import os
import re
import shutil
import subprocess
import threading
import zipfile
from dataclasses import replace
from http.server import ThreadingHTTPServer
from pathlib import Path
from xml.sax.saxutils import escape

import pytest
from ogl_publish import __main__ as entry
from ogl_publish import referenceseries as own
from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.steps import ministries
from ogl_publish.steps import referenceseries as step
from ogl_publish.store import load
from public_services.http import SourceError
from reference_series import norskpetroleum, nve, statnett
from reference_series.__main__ import FILE, MANIFEST, SOURCES, run
from reference_series.common import AGENT, FORECAST, MEASURED, Series, Site, failures, sheets
from ssb_pxweb import reference

from test_bill_remarks import failed
from test_hazard_map import CHROME, Quiet
from test_portal_reader import run_reader
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
CUTS = ROOT / "tests" / "fixtures" / "reference_series"
BOOKS = json.loads((CUTS / "workbooks.json").read_text("utf-8"))
AT = "2026-12-28T06:00:00Z"
TERMS = "<html><body><p>Innhold på nettstedet Norskpetroleum.no kan brukes etter reglene i <a>Norsk lisens for offentlige data (NLOD)</a> .</p></body></html>"


def workbook(tables: dict[str, list[dict[str, str | float]]]) -> bytes:
    main, office = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    words = sorted({v for rows in tables.values() for row in rows for v in row.values() if isinstance(v, str)})
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as book:
        book.writestr("xl/sharedStrings.xml", f'<sst xmlns="{main}">' + "".join(f"<si><t>{escape(w)}</t></si>" for w in words) + "</sst>")
        book.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{office}"><sheets>' + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(tables, 1)) + "</sheets></workbook>")
        book.writestr("xl/_rels/workbook.xml.rels", "<Relationships>" + "".join(f'<Relationship Id="rId{i}" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(tables) + 1)) + "</Relationships>")
        for i, rows in enumerate(tables.values(), 1):
            cells = "".join(f'<row r="{n}">' + "".join(f'<c r="{c}{n}" t="s"><v>{words.index(v)}</v></c>' if isinstance(v, str) else f'<c r="{c}{n}"><v>{v}</v></c>' for c, v in row.items()) + "</row>" for n, row in enumerate(rows, 1) if row)
            book.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet xmlns="{main}"><sheetData>{cells}</sheetData></worksheet>')
    return held.getvalue()


NVE_AT, NVE_BOOK = nve.START + "langsiktig-kraftmarkedsanalyse-2025/", "https://www.nve.no/media/1/vedlegg-nves-langsiktige-kraftmarkedsanalyse-2025.xlsx"
STATNETT_BOOK = "https://www.statnett.no/globalassets/lma/nokkeltall-langsiktig-markedsanalyse-2026-2060.xlsx"


def answers() -> dict[str, bytes]:
    return {
        norskpetroleum.PRODUCTION: (CUTS / "production.html").read_bytes(), norskpetroleum.INCOME: (CUTS / "income.html").read_bytes(), norskpetroleum.COSTS: (CUTS / "costs.html").read_bytes(), norskpetroleum.TERMS: TERMS.encode(),
        nve.START: '<html><a href="/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/langsiktig-kraftmarkedsanalyse-2023/">a</a><a href="/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/langsiktig-kraftmarkedsanalyse-2025/">b</a></html>'.encode(),
        NVE_AT: b'<html><h1>Langsiktig kraftmarkedsanalyse 2025</h1><a href="/media/2/tall-bak-figurer.xlsx">x</a><a href="/media/1/vedlegg-nves-langsiktige-kraftmarkedsanalyse-2025.xlsx">y</a></html>', NVE_BOOK: workbook(BOOKS["nve"]),
        statnett.PAGE: '<html><a href="/globalassets/lma/nokkeltall-langsiktig-markedsanalyse-2026-2060.xlsx">Nøkkeltall Langsiktig markedsanalyse 2026-2060 (770 KB)</a><a href="/globalassets/lma/nokkeltall-langsiktig-markedsanalyse-2024-2050.xlsx">old</a></html>'.encode(),
        STATNETT_BOOK: workbook(BOOKS["statnett"])}


def of(found) -> dict[str, Series]:
    assert failures(found) == []
    return {s.id: s for s in found.series}


def at(series: Series, year: int) -> tuple[float, str]:
    return next((v, kind) for y, v, kind in series.values if y == year)


def changed(address: str, old: str, new: str) -> dict[str, bytes]:
    held = answers()
    assert old.encode() in held[address]
    return {**held, address: held[address].replace(old.encode(), new.encode())}


# ---- what each source says -----------------------------------------------------------------------------------------------------------------


def test_oil_and_gas_is_history_to_the_last_year_the_directorate_calls_history_and_its_forecast_after():
    series = of(norskpetroleum.read(answers().__getitem__))
    total = series["oil-gas-total"]
    assert at(total, 2025) == (239.3, MEASURED) and at(total, 2026)[1] == FORECAST and at(total, 2035) == (158.6, FORECAST) and "Vi har lagt dem sammen" in total.summed
    assert at(total, 2035)[0] == round(sum(at(series[f"oil-gas-ahead-{key}"], 2035)[0] for _, key, _ in norskpetroleum.PARTS), 1)
    assert at(series["oil-gas-oil"], 1970) == (0, MEASURED) and at(series["oil-gas-oil"], 2025) == (106.8, MEASURED) and at(series["oil-gas-gas"], 2030) == (107.8, FORECAST)
    assert series["oil-gas-gas"].values[0][0] == 1971, "a year with no bar is left out and is not nought"
    assert all(s.summed is None for i, s in series.items() if i != "oil-gas-total")


def test_the_costs_are_history_and_forecast_as_the_heading_says_and_the_price_year_is_in_the_unit():
    invested = of(norskpetroleum.read(answers().__getitem__))["oil-gas-investments"]
    assert at(invested, 2024) == (225.1, MEASURED) and at(invested, 2025) == (246.4, FORECAST) and invested.unit == "milliarder kroner, 2026-priser"


def test_the_states_income_and_the_forecast_of_it_are_two_series_since_their_prices_differ():
    series = of(norskpetroleum.read(answers().__getitem__))
    was, ahead = series["oil-gas-state-income"], series["oil-gas-state-income-ahead"]
    assert at(was, 2022) == (1498.1, MEASURED) and was.unit == "milliarder kroner, 2027-priser" and was.values[-1][0] == 2025
    assert ahead.values == ((2026, 776.8, FORECAST), (2027, 568.4, FORECAST)) and ahead.unit == "milliarder kroner, priser det året" and ahead.edition == "Prop. 28 S (2026-2027) og Nasjonalbudsjettet 2027"


def test_the_licence_is_verified_only_when_the_publisher_says_it_in_this_run():
    assert (norskpetroleum.read(answers().__getitem__).licence, norskpetroleum.read(answers().__getitem__).licence_verified) == ("NLOD", True)
    silent = norskpetroleum.read({**answers(), norskpetroleum.TERMS: b"<html><p>Ta kontakt.</p></html>"}.__getitem__)
    assert (silent.licence, silent.licence_verified) == (None, False)
    assert not any(m.read(answers().__getitem__).licence_verified for m in (nve, statnett))


@pytest.mark.parametrize("address, old, new", [
    (norskpetroleum.COSTS, "Historiske tall for 2013-2024 og prognose for 2025-2030", "Tall for 2013-2030"),
    (norskpetroleum.COSTS, "Milliarder NOK (2026)", "Milliarder"),
    (norskpetroleum.PRODUCTION, '"Historisk"', '"Produsert"'),
    (norskpetroleum.PRODUCTION, "Kilde: Sokkeldirektoratet", "Kilde: Noen andre"),
    (norskpetroleum.PRODUCTION, "106.8", "206.8"),
    (norskpetroleum.INCOME, "faste 2027-kroner", "kroner"),
    (norskpetroleum.INCOME, "mrd. kroner, nominelt", "mill. dollar"),
])
def test_a_page_that_no_longer_says_what_its_figures_are_is_not_read(address, old, new):
    with pytest.raises(SourceError):
        norskpetroleum.read(changed(address, old, new).__getitem__)


def test_a_year_that_is_both_history_and_forecast_is_not_read():
    with pytest.raises(SourceError, match="both history and forecast"):
        norskpetroleum.read({**answers(), norskpetroleum.INCOME: answers()[norskpetroleum.INCOME].replace(b"<strong>2026</strong>", b"<strong>2025</strong>")}.__getitem__)


@pytest.mark.parametrize("values, wrong", [(((2024, 1, MEASURED), (2025, 2, FORECAST), (2026, 3, MEASURED)), "a measured year after a forecast"), (((2025, 1, MEASURED), (2024, 2, MEASURED)), "years"), (((2025, 1, MEASURED), (2025, 2, FORECAST)), "years"),
                                           (((2025, float("nan"), MEASURED),), "a figure or its kind"), (((2025, 1, "guess"),), "a figure or its kind")])
def test_a_series_whose_years_or_kinds_do_not_hold_is_a_fault(values, wrong):
    good = nve.read(answers().__getitem__)
    assert failures(good) == [] and failures(replace(good, series=(replace(good.series[0], values=values),))) == [f"nve-production: {wrong}"]


def test_nve_gives_its_base_case_from_the_newest_analysis_and_none_of_the_start_year():
    series = of(nve.read(answers().__getitem__))
    assert [y for y, _, _ in series["nve-production"].values] == [2030, 2035, 2040, 2050] and at(series["nve-production"], 2050) == (205, FORECAST) and at(series["nve-use"], 2050) == (189.54, FORECAST)
    assert at(series["nve-sea-wind"], 2030) == (0, FORECAST) and {s.edition for s in series.values()} == {"Langsiktig kraftmarkedsanalyse 2025"} and {k for s in series.values() for _, _, k in s.values} == {FORECAST}


def test_statnett_gives_its_middle_course_and_three_others_for_what_is_used():
    series = of(statnett.read(answers().__getitem__))
    assert at(series["statnett-use"], 2060) == (184.9, FORECAST) and at(series["statnett-production"], 2050) == (184.7, FORECAST) and series["statnett-use"].scenario == "Medium"
    assert [at(series[f"statnett-use-{key}"], 2050)[0] for key in ("low", "high-surplus", "high-deficit")] == [159.8, 200, 210] and at(series["statnett-data-centres"], 2035) == (17, FORECAST)


@pytest.mark.parametrize("source, book, sheet, row, cell", [(nve, NVE_BOOK, "Produksjon i Norden", 0, "A"), (nve, NVE_BOOK, "Forbruk i Norden", 1, "K"), (statnett, STATNETT_BOOK, "Forbruk og produksjon Norden", 2, "B"), (statnett, STATNETT_BOOK, "Norsk forbruk", 37, "B")])
def test_a_workbook_with_another_shape_is_not_read(source, book, sheet, row, cell):
    tables = json.loads(json.dumps(BOOKS["nve" if source is nve else "statnett"]))
    tables[sheet][row][cell] = "Noe annet"
    with pytest.raises(SourceError):
        source.read({**answers(), book: workbook(tables)}.__getitem__)


def test_what_is_not_a_workbook_or_lacks_the_sheet_is_a_source_that_could_not_be_read():
    for body, wanted in ((b"<html>", "a"), (workbook({"a": [{"A": 1.0}]}), "b")):
        with pytest.raises(SourceError):
            sheets(body, (wanted,))


# ---- how a site is asked -------------------------------------------------------------------------------------------------------------------


def site(robots: tuple[int, bytes], page: tuple[int, bytes] = (200, b"side")) -> tuple[Site, list, list]:
    asked, slept = [], []

    def answer(address: str, agent: str) -> tuple[int, bytes]:
        asked.append(address)
        assert agent == AGENT
        return robots if address.endswith("/robots.txt") else page
    return Site(answer, slept.append), asked, slept


def test_robots_is_read_first_and_the_pause_it_asks_for_is_kept():
    ask, asked, slept = site((200, b"\xef\xbb\xbfUser-agent: *\nCrawl-delay: 20\n"))
    assert ask("https://www.nve.no/a") == b"side" and ask("https://www.nve.no/b") == b"side"
    assert asked == ["https://www.nve.no/robots.txt", "https://www.nve.no/a", "https://www.nve.no/b"] and slept == [20, 20]


@pytest.mark.parametrize("robots", [(200, b"User-agent: *\nDisallow: /"), (200, b"User-agent: *\nDisallow:\n\nUser-agent: ClaudeBot\nDisallow: /"), (403, b""), (200, b"<html>robot?"), (200, b"User-agent: *\nCrawl-delay: 600")])
def test_a_site_that_closes_the_page_to_programs_or_to_ai_by_name_is_not_asked(robots):
    ask, asked, _ = site(robots)
    with pytest.raises(SourceError):
        ask("https://www.nve.no/a")
    assert asked == ["https://www.nve.no/robots.txt"]


def test_a_site_with_no_robots_closes_nothing_and_a_refusal_is_asked_once():
    ask, _, _ = site((404, b""))
    assert ask("https://www.statnett.no/a") == b"side"
    ask, asked, _ = site((404, b""), (403, b""))
    with pytest.raises(SourceError, match="403"):
        ask("https://www.statnett.no/a")
    assert len(asked) == 2


# ---- the file ----------------------------------------------------------------------------------------------------------------------------


def lines(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / FILE).read_text("utf-8").splitlines()]


def test_a_source_that_cannot_be_read_is_named_with_why_and_takes_nothing_else_with_it(tmp_path: Path):
    without = {k: v for k, v in answers().items() if k != STATNETT_BOOK}
    manifest = run(tmp_path, AT, site=lambda: without.__getitem__)
    held = {r["source"]: r for r in lines(tmp_path) if r["type"] == "reference_source"}
    assert not manifest["ok"] and list(manifest["missed"]) == ["statnett"] and not held["statnett"]["read"] and held["nve"]["read"] and not any(r["source"] == "statnett" for r in lines(tmp_path) if r["type"] == "reference_series")


def test_nothing_read_leaves_no_file_not_even_an_older_one(tmp_path: Path):
    assert run(tmp_path, AT, site=lambda: answers().__getitem__)["ok"] and (tmp_path / FILE).exists()
    assert len(run(tmp_path, AT, site=lambda: {}.__getitem__)["missed"]) == len(SOURCES) and not (tmp_path / FILE).exists()


def test_what_was_read_today_is_kept_for_the_rest_of_the_day(tmp_path: Path):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import same_day
    run(tmp_path / "read", AT, site=lambda: answers().__getitem__)
    same_day.keep(tmp_path / "store", tmp_path / "read", [""], AT[:10], "reference-series")
    same_day.take(tmp_path / "store", tmp_path / "again", [""], AT[:10], "reference-series")
    assert (tmp_path / "again" / FILE).read_bytes() == (tmp_path / "read" / FILE).read_bytes() and (tmp_path / "again" / MANIFEST).exists()


def test_ssb_gives_a_line_for_each_kind_of_power_and_each_user_and_a_gap_stays_a_gap():
    def ssb(url: str) -> dict:
        table = url.split("/tables/")[1].split("/")[0]
        by, codes = ("ContentsCode", list(reference.MADE.values())) if table == reference.BALANCE else ("Forbrukargruppe", list(reference.USED.values()))
        contents = codes if by == "ContentsCode" else ["Forbruk"]
        dims = {by: codes, **({} if by == "ContentsCode" else {"ContentsCode": contents}), "Tid": ["1950", "2025"]}
        return {"class": "dataset", "label": f"{table}: prøve", "updated": "2026-05-08T06:00:00Z", "id": list(dims), "size": [len(v) for v in dims.values()], "value": [None if n % 2 == 0 else n for n in range(2 * len(codes))],
                "dimension": {k: {"category": {"index": {c: i for i, c in enumerate(v)}, "label": {c: c for c in v}, **({"unit": {c: {"base": "GWh"} for c in v}} if k == "ContentsCode" else {})}} for k, v in dims.items()}}
    found = {r["line"]: r for r in reference.read(AT, ssb)}
    assert set(found) == set(own.FROM_SSB) and found["production"]["years"] == {"1950": None, "2025": 1} and found["water"]["years"]["2025"] == 3 and found["households"]["table"] == "14489"
    assert [v["year"] for v in own.ssb_series(found.values())[0]["values"]] == [2025], "a year with no figure is no year"


# ---- the build ---------------------------------------------------------------------------------------------------------------------------


def ssb_line(line: str, years: dict[str, float | None]) -> dict:
    return {"type": "reference_line", "line": line, "table": "08307", "unit": "GWh", "years": years, "provenance": {"source_url": "https://data.ssb.no/api/pxwebapi/v2/tables/08307/data", "table_updated": "2026-05-08T06:00:00Z", "retrieved_at": AT}}


POWER = [ssb_line("production", {"1950": 16924, "2024": 157136, "2025": 161793}), ssb_line("use", {"1950": 16924, "2024": 138697, "2025": 138993}), ssb_line("wind", {"1950": None, "2025": 13899})]   # SSB's own, table 08307


def built(folder: Path, power: list[dict] = POWER, held: dict[str, bytes] | None = None):
    build = make_build(folder)
    (folder / "state.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in power), "utf-8")
    run(folder, AT, site=lambda: (held or answers()).__getitem__)
    inputs = [Input(name=ministries.SSB, path=str(folder / "state.jsonl"), source="ssb", licence="NLOD", licence_verified=False, attribution="Prøve")]
    inputs += [Input(name=step.INPUT + s["source"], path=str(folder / FILE), source=s["source"], licence="NLOD", licence_verified=False, attribution="Prøve") for s in (step.sources_in(folder / FILE) if (folder / FILE).exists() else [])]
    for i in inputs:
        build.inputs.append(i)
        build.input_sha256[i.name] = sha256_of(Path(i.path))
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("reference")
    build = built(folder)
    assert failed(build) == [] and build.notes["reference_series"]["not_read"] == []
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


@pytest.fixture(scope="module")
def data(served) -> dict:
    return json.loads((served[0] / "data" / "reference_series.json").read_text("utf-8"))


def test_every_row_says_all_a_figure_needs_by_itself(tmp_path: Path):
    build = built(tmp_path)
    row = next(r for r in build.rows(own.VALUES) if (r["series"], r["year"]) == ("nve-use", 2050))
    assert row == {"series": "nve-use", "year": 2050, "value": 189.54, "unit": "TWh", "kind": "forecast", "publisher": nve.PUBLISHER, "url": NVE_AT, "read_on": "2026-12-28"}


def test_the_route_the_file_and_the_static_reader_say_the_same(served, data):
    body = get(served[1], "/v1/reference-series")
    assert body["data"] == data and any("never this project's" in c for c in body["caveats"]) and [s["id"] for s in data["sectors"]] == list(own.SECTORS)
    if shutil.which("node"):
        found, outside = run_reader(served[0], [("/reference-series", {})])
        assert outside == [] and found[0]["body"]["data"] == data and any("aldri vårt" in c for c in found[0]["body"]["caveats_nb"])


def test_what_was_asked_for_and_is_not_here_is_said(data):
    assert {g["sector"] for g in data["not_here"]} == set(own.SECTORS) and {s["sector"] for s in data["series"]} == {"oil_gas", "electricity"} and all(g["text"] and g["url"].startswith("https://") for g in data["not_here"])
    wind = next(s for s in data["series"] if s["id"] == "ssb-wind")
    assert wind["values"] == [{"year": 2025, "value": 13899, "kind": "measured"}]


def test_a_source_that_was_not_read_is_named_and_the_build_stands(tmp_path: Path):
    build = built(tmp_path, power=[], held={k: v for k, v in answers().items() if k != NVE_BOOK})
    assert failed(build) == [] and build.notes["reference_series"]["not_read"] == ["ssb", "nve"]
    assert [g["id"] for g in build.rows(own.GAP)][:2] == ["not-read-ssb", "not-read-nve"]


def test_with_no_source_at_all_there_is_no_table_and_the_notes_say_so(tmp_path: Path):
    build = built(tmp_path, power=[], held={"x": b""})
    assert not build.notes["reference_series"]["made"] and own.VALUES not in build.tables and failed(build) == []


def test_a_measured_year_that_is_not_over_is_a_fault(tmp_path: Path):
    build = built(tmp_path, power=[ssb_line("production", {"2026": 1})])
    assert any("still to come" in str(f) for f in failed(build))


def test_the_command_line_takes_the_file(tmp_path: Path):
    source = Path(entry.__file__).read_text("utf-8")
    assert '"--reference-series"' in source and "reuse_basis=None if terms[\"claimed\"] else OPEN_DOCUMENTS" in source
    run(tmp_path, AT, site=lambda: answers().__getitem__)
    first = step.records_sha256(tmp_path / FILE, "nve")
    run(tmp_path, "2026-12-29T06:00:00Z", site=lambda: answers().__getitem__)
    assert step.records_sha256(tmp_path / FILE, "nve") == first, "the same figures read on another day are the same input"


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to draw the page")
def test_the_page_says_what_is_a_forecast_whose_it_is_and_what_is_missing(served, tmp_path: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(served[0])))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp_path}", "--virtual-time-budget=20000", "--dump-dom", f"http://127.0.0.1:{server.server_port}/#simnorge/ressurser"],
                              capture_output=True, text=True, timeout=60)
    finally:
        server.shutdown()
    main = done.stdout[done.stdout.index('id="view"'):]
    page = main[:main.index("</main>")]
    said = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).replace("\u00a0", " ")
    assert "239,3 millioner Sm³ oljeekvivalenter i 2025. Lagt sammen blir Sokkeldirektoratets fire anslag 158,6 i 2035." in said and "Sokkeldirektoratet venter 158,6" not in said and "Vi har lagt dem sammen." in said and said.count("Stiplet: kildens anslag, lagt sammen av oss") == 1 and "NVE venter 189,5 TWh, og Statnett venter 179,9 TWh." in said
    assert "Alle anslagene er kildenes egne. Vi lager ingen." in said and "161,8 TWh i 2025 og brukte 139 TWh" in said, "SSB's GWh are shown as TWh"
    assert "NaN" not in said and "undefined" not in said and page.count("nr-ahead") > 20 and page.count("<figure") >= 7
    assert all(g["title"] in said for g in own.GAPS) and "lest 28.12.2026" in said
    assert 'data-head="Strøm laget i Norge (NVEs hovedanslag)"' in page, "on a phone each figure says whose it is"
