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
import urllib.request
import zipfile
from copy import deepcopy
from dataclasses import replace
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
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
from reference_series import common, dirmin, fiskeridir, norskpetroleum, nve, statnett
from reference_series.__main__ import FILE, MANIFEST, SOURCES, run
from reference_series.common import AGENT, FORECAST, MEASURED, Series, Site, failures, sheets
from ssb_pxweb import reference

from test_bill_remarks import failed
from test_hazard_map import CHROME, Quiet
from test_portal_reader import run_reader
from test_publish import get, make_build

ROOT = Path(__file__).resolve().parents[1]
CUTS = ROOT / "tests" / "fixtures" / "reference_series"
FISH, DUG = (json.loads((CUTS / name).read_text("utf-8")) for name in ("fiskeridir.json", "dirmin.json"))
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


DUG_AT = "https://dirmin.no/arkiv/harde_fakta_2025_figurer_og_tabeller_til_deling.zip"


def dug(tables: dict[str, list[str]] = DUG) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as book:
        for name, lines in tables.items():
            book.writestr(f"Figurer2025_csv/{name} 2025.csv", "\ufeff" + "\r\n".join(lines))
    return held.getvalue()


def fish(tables: dict[str, dict] = FISH) -> dict[str, bytes]:
    """The statistics bank's answers: a table's address alone gives its variables, and the same address with a question its figures."""
    held = {}
    for table, name in ((fiskeridir.FARMED, "farmed"), (fiskeridir.CATCH[0], "until_1999"), (fiskeridir.CATCH[1], "from_2000")):
        address, more = fiskeridir.BANK + quote(table), [] if name == "farmed" else ["Redskap"]
        held[address] = json.dumps({"variables": [{"code": c} for c in [*tables[name]["id"], *more]]}).encode()
        held[address + "?"] = json.dumps(tables[name]).encode()
    return {**held, fiskeridir.TERMS: f"<html><p>{fiskeridir.LICENCE_WORDS}.</p></html>".encode()}


class Held(dict):
    """What the sites answer. A question sent to an address is kept in ``asked``."""

    def __init__(self, *held) -> None:
        super().__init__(*held)
        self.asked: list[dict] = []

    def __call__(self, address: str, question: dict | None = None) -> bytes:
        if question:
            self.asked.append(question)
        return self[address + ("?" if question else "")]


def answers() -> Held:
    return Held({
        **fish(), dirmin.PAGE: f'<html><a href="{DUG_AT}">her</a></html>'.encode(), DUG_AT: dug(),
        norskpetroleum.PRODUCTION: (CUTS / "production.html").read_bytes(), norskpetroleum.INCOME: (CUTS / "income.html").read_bytes(), norskpetroleum.COSTS: (CUTS / "costs.html").read_bytes(), norskpetroleum.TERMS: TERMS.encode(),
        nve.START: '<html><a href="/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/langsiktig-kraftmarkedsanalyse-2023/">a</a><a href="/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/langsiktig-kraftmarkedsanalyse-2025/">b</a></html>'.encode(),
        NVE_AT: b'<html><h1>Langsiktig kraftmarkedsanalyse 2025</h1><a href="/media/2/tall-bak-figurer.xlsx">x</a><a href="/media/1/vedlegg-nves-langsiktige-kraftmarkedsanalyse-2025.xlsx">y</a></html>', NVE_BOOK: workbook(BOOKS["nve"]),
        statnett.PAGE: '<html><a href="/globalassets/lma/nokkeltall-langsiktig-markedsanalyse-2026-2060.xlsx">Nøkkeltall Langsiktig markedsanalyse 2026-2060 (770 KB)</a><a href="/globalassets/lma/nokkeltall-langsiktig-markedsanalyse-2024-2050.xlsx">old</a></html>'.encode(),
        STATNETT_BOOK: workbook(BOOKS["statnett"])})


def of(found) -> dict[str, Series]:
    assert failures(found) == []
    return {s.id: s for s in found.series}


def at(series: Series, year: int) -> tuple[float, str]:
    return next((v, kind) for y, v, kind in series.values if y == year)


def changed(address: str, old: str, new: str) -> Held:
    held = answers()
    assert old.encode() in held[address]
    return Held({**held, address: held[address].replace(old.encode(), new.encode())})


# ---- what each source says -----------------------------------------------------------------------------------------------------------------


def test_oil_and_gas_is_history_to_the_last_year_the_directorate_calls_history_and_its_forecast_after():
    series = of(norskpetroleum.read(answers()))
    total = series["oil-gas-total"]
    assert at(total, 2025) == (239.3, MEASURED) and at(total, 2026)[1] == FORECAST and at(total, 2035) == (158.6, FORECAST) and "Vi har lagt dem sammen" in total.summed
    assert at(total, 2035)[0] == round(sum(at(series[f"oil-gas-ahead-{key}"], 2035)[0] for _, key, _ in norskpetroleum.PARTS), 1)
    assert at(series["oil-gas-oil"], 1970) == (0, MEASURED) and at(series["oil-gas-oil"], 2025) == (106.8, MEASURED) and at(series["oil-gas-gas"], 2030) == (107.8, FORECAST)
    assert series["oil-gas-gas"].values[0][0] == 1971, "a year with no bar is left out and is not nought"
    assert all(s.summed is None for i, s in series.items() if i != "oil-gas-total")


def test_the_costs_are_history_and_forecast_as_the_heading_says_and_the_price_year_is_in_the_unit():
    invested = of(norskpetroleum.read(answers()))["oil-gas-investments"]
    assert at(invested, 2024) == (225.1, MEASURED) and at(invested, 2025) == (246.4, FORECAST) and invested.unit == "milliarder kroner, 2026-priser"


def test_the_states_income_and_the_forecast_of_it_are_two_series_since_their_prices_differ():
    series = of(norskpetroleum.read(answers()))
    was, ahead = series["oil-gas-state-income"], series["oil-gas-state-income-ahead"]
    assert at(was, 2022) == (1498.1, MEASURED) and was.unit == "milliarder kroner, 2027-priser" and was.values[-1][0] == 2025
    assert ahead.values == ((2026, 776.8, FORECAST), (2027, 568.4, FORECAST)) and ahead.unit == "milliarder kroner, priser det året" and ahead.edition == "Prop. 28 S (2026-2027) og Nasjonalbudsjettet 2027"


def test_the_licence_is_verified_only_when_the_publisher_says_it_in_this_run():
    assert (norskpetroleum.read(answers()).licence, norskpetroleum.read(answers()).licence_verified) == ("NLOD", True)
    silent = norskpetroleum.read(Held({**answers(), norskpetroleum.TERMS: b"<html><p>Ta kontakt.</p></html>"}))
    assert (silent.licence, silent.licence_verified) == (None, False)
    assert not any(m.read(answers()).licence_verified for m in (nve, statnett))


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
        norskpetroleum.read(changed(address, old, new))


def test_a_year_that_is_both_history_and_forecast_is_not_read():
    with pytest.raises(SourceError, match="both history and forecast"):
        norskpetroleum.read(changed(norskpetroleum.INCOME, "<strong>2026</strong>", "<strong>2025</strong>"))


@pytest.mark.parametrize("values, wrong", [(((2024, 1, MEASURED), (2025, 2, FORECAST), (2026, 3, MEASURED)), "a measured year after a forecast"), (((2025, 1, MEASURED), (2024, 2, MEASURED)), "years"), (((2025, 1, MEASURED), (2025, 2, FORECAST)), "years"),
                                           (((2025, float("nan"), MEASURED),), "a figure or its kind"), (((2025, 1, "guess"),), "a figure or its kind")])
def test_a_series_whose_years_or_kinds_do_not_hold_is_a_fault(values, wrong):
    good = nve.read(answers())
    assert failures(good) == [] and failures(replace(good, series=(replace(good.series[0], values=values),))) == [f"nve-production: {wrong}"]


def test_nve_gives_its_base_case_from_the_newest_analysis_and_none_of_the_start_year():
    series = of(nve.read(answers()))
    assert [y for y, _, _ in series["nve-production"].values] == [2030, 2035, 2040, 2050] and at(series["nve-production"], 2050) == (205, FORECAST) and at(series["nve-use"], 2050) == (189.54, FORECAST)
    assert at(series["nve-sea-wind"], 2030) == (0, FORECAST) and {s.edition for s in series.values()} == {"Langsiktig kraftmarkedsanalyse 2025"} and {k for s in series.values() for _, _, k in s.values} == {FORECAST}


def test_statnett_gives_its_middle_course_and_three_others_for_what_is_used():
    series = of(statnett.read(answers()))
    assert at(series["statnett-use"], 2060) == (184.9, FORECAST) and at(series["statnett-production"], 2050) == (184.7, FORECAST) and series["statnett-use"].scenario == "Medium"
    assert [at(series[f"statnett-use-{key}"], 2050)[0] for key in ("low", "high-surplus", "high-deficit")] == [159.8, 200, 210] and at(series["statnett-data-centres"], 2035) == (17, FORECAST)


@pytest.mark.parametrize("source, book, sheet, row, cell", [(nve, NVE_BOOK, "Produksjon i Norden", 0, "A"), (nve, NVE_BOOK, "Forbruk i Norden", 1, "K"), (statnett, STATNETT_BOOK, "Forbruk og produksjon Norden", 2, "B"), (statnett, STATNETT_BOOK, "Norsk forbruk", 37, "B")])
def test_a_workbook_with_another_shape_is_not_read(source, book, sheet, row, cell):
    tables = json.loads(json.dumps(BOOKS["nve" if source is nve else "statnett"]))
    tables[sheet][row][cell] = "Noe annet"
    with pytest.raises(SourceError):
        source.read(Held({**answers(), book: workbook(tables)}))


def test_what_is_not_a_workbook_or_lacks_the_sheet_is_a_source_that_could_not_be_read():
    for body, wanted in ((b"<html>", "a"), (workbook({"a": [{"A": 1.0}]}), "b")):
        with pytest.raises(SourceError):
            sheets(body, (wanted,))


def test_farmed_fish_has_the_directorates_figures_and_the_licence_it_states():
    found = fiskeridir.read(answers())
    series = of(found)
    assert at(series["farmed-salmon"], 1994) == (204685, MEASURED) and at(series["farmed-salmon"], 2025) == (1754557, MEASURED) and at(series["farmed-trout-value"], 2025)[0] == 6669785 and "priser det året" in series["farmed-salmon-value"].note
    assert (found.licence, found.licence_verified) == ("NLOD", True) and not fiskeridir.read(Held({**answers(), fiskeridir.TERMS: b"<html><p>Hei</p></html>"})).licence_verified


def test_the_catch_is_without_seaweed_which_the_source_only_has_from_2011_and_a_species_that_is_split_is_added_up():
    held = answers()
    series = of(fiskeridir.read(held))
    from_2000 = {k: v for k, v in zip([(y, s, m) for y in range(2000, 2014) for s in FISH["from_2000"]["dimension"]["Art"]["category"]["index"] for m in ("value", "tonnes")], FISH["from_2000"]["value"])}
    weed = [s for _, s, _ in from_2000 if s.startswith("09")]
    assert sum(from_2000[2013, s, "tonnes"] for s in set(weed)) > 100_000 and at(series["catch"], 2013)[0] == pytest.approx(sum(v for (y, s, m), v in from_2000.items() if (y, m) == (2013, "tonnes") and s not in weed), abs=.1)
    assert series["catch-seaweed"].values[0][0] == 2011 and "fra 2011" in series["catch"].summed
    assert at(series["catch-herring"], 2013)[0] == pytest.approx(from_2000[2013, "0102001 Norsk vårgytende sild", "tonnes"] + from_2000[2013, "0103004 Nordsjøsild", "tonnes"], abs=.1)
    assert series["catch-herring"].summed and series["catch-cod"].summed is None and [y for y, _, _ in series["catch-cod"].values] == list(range(1998, 2014))
    catch = [q for q in held.asked if any(v["code"] == "Fangstår" for v in q["query"])]
    assert len(catch) == 2 and all({"code": "Fartøynasjon", "selection": {"filter": "item", "values": ["NORGE"]}} in q["query"] and "Redskap" not in [v["code"] for v in q["query"]] for q in catch), "Norwegian vessels, all gear"


def test_seaweed_is_out_of_the_value_too_and_one_number_with_two_names_is_added_up():
    tables = deepcopy(FISH)
    index = tables["from_2000"]["dimension"]["Art"]["category"]["index"]
    before = of(fiskeridir.read(Held({**answers(), **fish(tables)})))
    names = [f"0201001 Torsk, {n}" if name == "0104001 Makrell" else name for n, name in enumerate(sorted(index, key=index.get))]   # mackerel becomes a second name of the number of cod
    tables["from_2000"]["dimension"]["Art"]["category"]["index"] = {name: n for n, name in enumerate(names)}
    after = of(fiskeridir.read(Held({**answers(), **fish(tables)})))
    assert at(after["catch-cod"], 2013)[0] == pytest.approx(at(before["catch-cod"], 2013)[0] + at(before["catch-mackerel"], 2013)[0], abs=.2) and at(after["catch"], 2013) == at(before["catch"], 2013)
    held, order = FISH["from_2000"], sorted(index, key=index.get)
    value = lambda n: held["value"][13 * len(order) * 2 + n * 2]   # noqa: E731  2013, kroner
    assert at(before["catch-value"], 2013)[0] == pytest.approx(sum(value(n) for n, name in enumerate(order) if not name.startswith("09")), abs=.1) and sum(value(n) for n, name in enumerate(order) if name.startswith("09")) > 10_000


def test_a_second_table_of_catch_with_no_years_of_its_own_is_not_read():
    tables = deepcopy(FISH)
    tables["from_2000"]["dimension"]["Fangstår"]["category"]["index"], tables["from_2000"]["value"] = {}, []
    with pytest.raises(SourceError, match="no years of its own"):
        fiskeridir.read(Held({**answers(), **fish(tables)}))

@pytest.mark.parametrize("table, change", [("from_2000", lambda t: t["value"].pop()), ("from_2000", lambda t: t["dimension"]["Fangstår"]["category"].update(index={str(y): n for n, y in enumerate(range(2001, 2015))})),
                                           ("from_2000", lambda t: t["dimension"]["Fangstår"]["category"].update(index={str(y): n for n, y in enumerate(range(1999, 2013))})), ("farmed", lambda t: t["dimension"]["Art"]["category"].update(index={"Hummer": 0, "Krabbe": 1}))])
def test_tables_of_fish_with_a_gap_an_overlap_or_other_names_are_not_read(table, change):
    tables = deepcopy(FISH)
    change(tables[table])
    with pytest.raises(SourceError):
        fiskeridir.read(Held({**answers(), **fish(tables)}))


def test_minerals_are_what_was_sold_in_the_last_ten_years_and_sand_is_never_nought_in_2016():
    series = of(dirmin.read(answers()))
    assert at(series["minerals-value"], 2025) == (13864, MEASURED) and at(series["minerals-value-building"], 2016)[0] == 6012 and series["minerals-value"].edition == "Harde fakta 2025"
    assert at(series["minerals-sold-building"], 2016)[0] == 85 and at(series["minerals-sold-building"], 2025)[0] == 79.3 and "2016" in series["minerals-sold-building"].summed
    assert not any(v == 0 for s in series.values() for _, v, _ in s.values)


@pytest.mark.parametrize("name, old, new", [("Figur 2 - Salgsverdi mineralgrupper", "Målt i millioner kr", "Målt i tusen kr"), ("Figur 5 - Byggeråstoff", "Solgt sand/grus", "Solgt pukk"), ("Figur 8 - Industrimineral", "2016", "16"), ("Figur 9 - Metallisk malm", "Målt i millioner tonn", "Målt i tonn")])
def test_a_file_of_minerals_that_says_something_else_is_not_read(name, old, new):
    lines = [line.replace(old, new) for line in DUG[name]]
    if name.startswith("Figur 8"):
        lines[1] = ";a;b"
    with pytest.raises((SourceError, KeyError)):
        dirmin.read(Held({**answers(), DUG_AT: dug({**DUG, name: lines})}))


def test_rock_and_sand_of_different_years_and_a_figure_with_another_heading_are_not_read():
    name = "Figur 5 - Byggeråstoff"
    fewer = [line.rsplit(";", 1)[0] + ";" if line.startswith("Solgt sand/grus") else line for line in DUG[name]]
    for lines, says in ((fewer, "not of the same years"), (["Noe annet", *DUG[name][1:]], "the heading is")):
        with pytest.raises(SourceError, match=says):
            dirmin.read(Held({**answers(), DUG_AT: dug({**DUG, name: lines})}))


def test_a_link_to_a_third_site_is_never_followed():
    tree = common.page(b'<html><a href="https://example.org/harde_fakta_2025_figurer.zip">x</a></html>')
    with pytest.raises(SourceError, match="another site"):
        common.link_to(tree, dirmin.PAGE, r"/harde_fakta_", dirmin.FILES)
    assert common.link_to(common.page(b'<html><a href="https://dirmin.no/harde_fakta_2025">x</a></html>'), dirmin.PAGE, r"/harde_fakta_", dirmin.FILES)[0] == "https://dirmin.no/harde_fakta_2025"


def test_ssbs_farmed_fish_stands_with_fish_farming_and_its_power_with_electricity():
    sector = {s["id"]: s["sector"] for s in own.ssb_series([ssb_line("salmon", {"1976": 1431}), ssb_line("trout", {"1976": 1}), ssb_line("wind", {"2025": 1})])}
    assert sector == {"ssb-salmon": "fish_farming", "ssb-trout": "fish_farming", "ssb-wind": "electricity"}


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


def test_a_front_page_in_place_of_robots_means_none_only_for_the_site_that_is_known_to_do_so():
    front = (200, b"<html><title>PX-Web - Velg tabell</title></html>")
    ask, _, _ = site(front)
    assert ask("https://statistikkbanken.fiskeridir.no/a") == b"side"
    for robots, address in ((front, "https://www.nve.no/a"), ((200, b"<html>Are you a robot?</html>"), "https://statistikkbanken.fiskeridir.no/a")):
        ask, asked, _ = site(robots)
        with pytest.raises(SourceError):
            ask(address)
        assert len(asked) == 1


def test_a_question_is_sent_as_json_to_the_address_it_is_for(monkeypatch):
    sent = []
    monkeypatch.setattr(common.http, "same_site_opener", lambda: lambda request, timeout: sent.append(request))
    common._asking({"query": ["Fartøynasjon"]})(urllib.request.Request("https://example.org/t", headers={"User-Agent": AGENT}), 5)
    assert json.loads(sent[0].data) == {"query": ["Fartøynasjon"]} and sent[0].get_method() == "POST" and sent[0].get_header("User-agent") == AGENT and sent[0].get_header("Content-type") == "application/json"


# ---- the file ----------------------------------------------------------------------------------------------------------------------------


def lines(folder: Path) -> list[dict]:
    return [json.loads(line) for line in (folder / FILE).read_text("utf-8").splitlines()]


def test_a_source_that_cannot_be_read_is_named_with_why_and_takes_nothing_else_with_it(tmp_path: Path):
    without = {k: v for k, v in answers().items() if k != STATNETT_BOOK}
    manifest = run(tmp_path, AT, site=lambda: Held(without))
    held = {r["source"]: r for r in lines(tmp_path) if r["type"] == "reference_source"}
    assert not manifest["ok"] and list(manifest["missed"]) == ["statnett"] and not held["statnett"]["read"] and held["nve"]["read"] and not any(r["source"] == "statnett" for r in lines(tmp_path) if r["type"] == "reference_series")


def test_nothing_read_leaves_no_file_not_even_an_older_one(tmp_path: Path):
    assert run(tmp_path, AT, site=lambda: answers())["ok"] and (tmp_path / FILE).exists()
    assert len(run(tmp_path, AT, site=lambda: Held())["missed"]) == len(SOURCES) and not (tmp_path / FILE).exists()


def test_what_was_read_today_is_kept_for_the_rest_of_the_day(tmp_path: Path):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import same_day
    run(tmp_path / "read", AT, site=lambda: answers())
    same_day.keep(tmp_path / "store", tmp_path / "read", [""], AT[:10], "reference-series")
    same_day.take(tmp_path / "store", tmp_path / "again", [""], AT[:10], "reference-series")
    assert (tmp_path / "again" / FILE).read_bytes() == (tmp_path / "read" / FILE).read_bytes() and (tmp_path / "again" / MANIFEST).exists()


def test_ssb_gives_a_line_for_each_kind_of_power_each_user_and_each_farmed_fish_and_a_gap_stays_a_gap():
    def ssb(url: str) -> dict:
        table = url.split("/tables/")[1].split("/")[0]
        by, lines, unit, asked = next((by, lines, unit, asked) for name, by, lines, unit, asked in reference.QUESTIONS if name == table)
        codes = list(lines.values())
        dims = {**{k: v for k, v in asked.items() if k != "Tid"}, "Tid": ["2025M11", "2025M12"] if table in (reference.AREA_MADE, reference.AREA_USED) else ["1950", "2025"]}
        return {"class": "dataset", "label": f"{table}: prøve", "updated": "2026-05-08T06:00:00Z", "id": list(dims), "size": [len(v) for v in dims.values()], "value": [None if n % 2 == 0 else n for n in range(2 * len(codes))],
                "dimension": {k: {"category": {"index": {c: i for i, c in enumerate(v)}, "label": {c: c for c in v}, **({"unit": {c: {"base": unit} for c in v}} if k == "ContentsCode" else {})}} for k, v in dims.items()}}
    found = {r["line"]: r for r in reference.read(AT, ssb)}
    assert set(found) == set(own.FROM_SSB) | set(own.BY_AREA) and found["production"]["years"] == {"1950": None, "2025": 1} and found["used-no5"]["months"] == {"2025M11": None, "2025M12": 9} and "years" not in found["made-no1"] and found["water"]["years"]["2025"] == 3 and found["households"]["table"] == "14489" and (found["salmon"]["unit"], found["salmon"]["table"]) == ("tonn", "07326")
    assert [v["year"] for v in own.ssb_series(found.values())[0]["values"]] == [2025], "a year with no figure is no year"


def test_a_year_of_a_price_area_is_its_twelve_months_added_up_and_only_when_ssb_has_all_twelve():
    full = dict(zip(MONTHS, MADE_NO1))
    assert own.whole_years(full) == [(2024, 21590049), (2025, 19660192)], "2026 has only January"
    assert own.whole_years({**full, "2024M07": None}) == [(2025, 19660192)], "a month with no figure is never nought"
    assert own.whole_years({k: v for k, v in full.items() if k != "2025M03"}) == [(2024, 21590049)]


def test_a_line_of_both_years_and_months_is_not_read():
    def ssb(url: str) -> dict:
        table = url.split("/tables/")[1].split("/")[0]
        by, lines, unit, asked = next((by, lines, unit, asked) for name, by, lines, unit, asked in reference.QUESTIONS if name == table)
        dims = {**{k: v for k, v in asked.items() if k != "Tid"}, "Tid": ["2025", "2025M12"]}
        return {"class": "dataset", "label": f"{table}: prøve", "updated": "2026-12-15T07:00:00Z", "id": list(dims), "size": [len(v) for v in dims.values()], "value": [1] * (2 * len(lines)),
                "dimension": {k: {"category": {"index": {c: i for i, c in enumerate(v)}, "label": {c: c for c in v}, **({"unit": {c: {"base": unit} for c in v}} if k == "ContentsCode" else {})}} for k, v in dims.items()}}
    with pytest.raises(SourceError, match="years and months in one line"):
        reference.read(AT, ssb)


# ---- the build ---------------------------------------------------------------------------------------------------------------------------


def ssb_line(line: str, years: dict[str, float | None]) -> dict:
    return {"type": "reference_line", "line": line, "table": "08307", "unit": "GWh", "years": years, "provenance": {"source_url": "https://data.ssb.no/api/pxwebapi/v2/tables/08307/data", "table_updated": "2026-05-08T06:00:00Z", "retrieved_at": AT}}


FARMED = [{**ssb_line(line, years), "unit": "tonn", "table": "07326"} for line, years in (("salmon", {"1990": 145990, "1991": None, "1992": 124137, "1993": 155580, "1994": 202460}),
                                                                                            ("trout", {"1990": 3795, "1991": None, "1992": 6582, "1993": 8351, "1994": 14368}))]   # SSB's own, table 07326: 1991 is empty there
MONTHS = [f"{y}M{m:02d}" for y in (2024, 2025) for m in range(1, 13)] + ["2026M01"]
# SSB's own, tables 14093 and 14092, Sørøst-Norge (NO1), MWh, read on 29 December 2026
MADE_NO1 = [1521757, 1378519, 1596816, 1629768, 1942488, 2011312, 2061422, 1902192, 2063663, 2074524, 1728917, 1678671, 1771856, 1657423, 1813539, 1682855, 1309492, 1364044, 1424727, 1407636, 1622569, 1809737, 1914195, 1882119, 1802596]
USED_NO1 = [4400339, 3632813, 3271754, 2754523, 1993430, 1967393, 1740503, 1942356, 2134658, 2659783, 3243277, 3652900, 4009742, 3509004, 3193139, 2415834, 2194597, 1950588, 1774844, 1940678, 2097933, 2683956, 3185319, 3458430, 4417239]
AREA = [{**{k: v for k, v in ssb_line(line, {}).items() if k != "years"}, "unit": "MWh", "table": table, "months": dict(zip(MONTHS, figures))} for line, table, figures in (("made-no1", "14093", MADE_NO1), ("used-no1", "14092", USED_NO1))]
POWER = [*FARMED, *AREA, ssb_line("production", {"1950": 16924, "2024": 157136, "2025": 161793}), ssb_line("use", {"1950": 16924, "2024": 138697, "2025": 138993}), ssb_line("wind", {"1950": None, "2025": 13899})]   # SSB's own, table 08307


def built(folder: Path, power: list[dict] = POWER, held: dict[str, bytes] | None = None):
    build = make_build(folder)
    (folder / "state.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in power), "utf-8")
    run(folder, AT, site=lambda: Held(held or answers()))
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
    assert {g["sector"] for g in data["not_here"]} == set(own.SECTORS) and {s["sector"] for s in data["series"]} == set(own.SECTORS) and all(g["text"] and g["url"].startswith("https://") for g in data["not_here"])
    wind = next(s for s in data["series"] if s["id"] == "ssb-wind")
    assert wind["values"] == [{"year": 2025, "value": 13899, "kind": "measured"}]


def test_a_source_that_was_not_read_is_named_and_the_build_stands(tmp_path: Path):
    build = built(tmp_path, power=[], held={k: v for k, v in answers().items() if k != NVE_BOOK})
    assert failed(build) == [] and build.notes["reference_series"]["not_read"] == ["ssb", "nve"] and "fiskeridir" not in build.notes["reference_series"]["not_read"]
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
    run(tmp_path, AT, site=lambda: answers())
    first = step.records_sha256(tmp_path / FILE, "nve")
    run(tmp_path, "2026-12-29T06:00:00Z", site=lambda: answers())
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
    assert "NaN" not in said and "undefined" not in said and page.count("nr-ahead") > 20 and page.count("<figure") >= 13
    assert "1 754,6 tusen tonn solgt i 2025, mot 204,7 i 1994." in said and "solgt for 13,9 milliarder kroner i 2025." in said
    assert "Fangst fra norske fartøy, uten tang og tare: " in said and said.count("Tang og tare er trukket fra av oss.") == 2, "what we took away is said where the figure stands"
    assert said.count("Årene før 1994 er fra Statistisk sentralbyrå, og resten fra Fiskeridirektoratet.") == 1 and "Oppdrettslaks, solgt og Regnbueørret fra oppdrett, solgt: SSB sluttet" in said
    assert said.count("Alle tallene, også tall som ikke er i bildet") == 3, "farmed fish, catch and minerals have no forecast, and none is promised"
    assert said.count("Laks og Regnbueørret: Statistisk sentralbyrå har ikke tall for 1991, så linjen er brutt der.") == 1, "both breaks in the line are said"
    assert "Strøm i Sørøst-Norge (NO1)" in said and "Strøm i Vest-Norge (NO5)" not in said and said.count("Vi har lagt sammen SSBs tall for hver måned.") == 1 and "tabell 14093, oppdatert 08.05.2026" in said and "Laget: 21,6 i 2024, 19,7 i 2025. Brukt: 33,4 i 2024, 32,4 i 2025" in page
    fish = segments(page, "Fisk fra oppdrett")
    assert (1992, 1993) in fish and (1994, 1995) in fish and (1993, 1994) not in fish and (1990, 1992) not in fish, "no line joins SSB's last year to the directorate's first, or over the empty year"
    assert all(g["title"] in said for g in own.GAPS) and "lest 28.12.2026" in said
    assert 'data-head="Strøm laget i Norge (NVEs hovedanslag)"' in page, "on a phone each figure says whose it is"


def segments(page: str, title: str) -> set[tuple[int, int]]:
    """The years each drawn piece of line in the picture called ``title`` joins, read back from where the years stand under it."""
    figure = page[page.index(f"<figcaption>{title}"):]
    figure = figure[:figure.index("</figure>")]
    (x1, y1), (x2, y2) = [(float(x), int(y)) for x, y in re.findall(r'<text x="([\d.]+)" y="224"[^>]*>(\d{4})</text>', figure)][::-1][:2]
    year = lambda x: round(y1 + (float(x) - x1) / (x2 - x1) * (y2 - y1))  # noqa: E731
    return {(year(a), year(b)) for a, b in re.findall(r'<path d="M([\d.]+) [\d.]+L([\d.]+) [\d.]+" class="nr-line', figure)}
