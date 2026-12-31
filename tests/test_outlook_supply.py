"""Water, mobile and broadband: the publisher's figures come through, missing data is never a zero, and a moved column stops the source."""

from __future__ import annotations

import copy
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

from kommune_outlook import common, supply

from node_script import run_node
from test_kommune_outlook import SHOWN
from test_rundskriv_comments_portal import needs_node

ROOT = Path(__file__).resolve().parents[1]
# Cut from the real answers of 2026-12-24: a few kommuner, the table on Nkom's page, and the sheets that are read.
FIXTURES = ROOT / "tests/fixtures/kommune_outlook"
REAL = json.loads((FIXTURES / "supply.json").read_text("utf-8"))
BOOKS = {n: (FIXTURES / f"supply_{n}.xlsx").read_bytes() for n in ("dekning", "mobildekning")}


@pytest.fixture
def read(monkeypatch):
    monkeypatch.setattr(supply, "KOMMUNER", len(REAL["klass"]["codes"]) - 1)

    def run(change=lambda real: None, books=BOOKS, today=date(2026, 12, 24)):
        real = copy.deepcopy(REAL)
        change(real)

        def get(address, data=None, headers=None):
            if address.startswith(supply.KLASS):
                return json.dumps(real["klass"]).encode()
            if address == supply.WATER:
                assert {"code": "AAR", "filter": "bottom", "values": ["5"]} in json.loads(data)["dimensions"]
                return json.dumps(real["water"]).encode()
            if address == supply.NKOM_PAGE:
                return real["nkom_page"].encode()
            return books["mobildekning" if "mobildekning" in address else "dekning"]
        return supply.read(get=get, today=today)
    return run


def cell(found: common.Found, measure: str, code: str, period: str = "2025") -> common.Row:
    return next(r for r in found.rows if (r.measure, r.region_code, r.period) == (measure, code, period))


def with_strings(book: bytes, old: str, new: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(book)) as was, zipfile.ZipFile(out, "w") as now:
        for name in was.namelist():
            body = was.read(name).decode()
            if name == "xl/sharedStrings.xml":
                assert old in body
                body = body.replace(old, new)
            now.writestr(name, body)
    return out.getvalue()


def test_the_publishers_figures(read):
    found = read()
    expected = {"fhi-water-steady": 94.8, "fhi-water-interrupted": 0, "fhi-water-clean": 94.8, "nkom-mobile-area": 76.3, "nkom-mobile-homes": 87.4, "nkom-fibre-homes": 79.1, "nkom-fast-homes": 89.2}
    assert {m.id: cell(found, m.id, "4032").value for m in found.measures} == expected
    assert cell(found, "nkom-mobile-area", "5610").value == 61.5
    assert found.notes["water"]["4032"]["2025"] == {"supply_not_known": 5.2, "tests_not_known": 5.2, "connected": 76.8}
    assert not [f for f in common.failures(found) if "no word of why" not in f]  # the fixture has only a few kommuner


def test_missing_is_never_zero(read):
    found = read()
    assert cell(found, "fhi-water-steady", "1508", "2021").mark == "Manglende data (Helsedirektoratet)"
    marked = {r.region_code for r in found.rows if r.mark == supply.TOO_LITTLE and r.period == "2025" and r.measure == "fhi-water-interrupted"}
    assert len(marked) == 1
    assert cell(found, "fhi-water-steady", marked.pop()).value is None


def test_two_kommuner_with_one_name_are_told_apart(read):
    found = read()
    assert cell(found, "nkom-fibre-homes", "3114").value == 89.5
    assert len({cell(found, "nkom-fibre-homes", c).value for c in ("3114", "3419")}) == 2
    assert len({cell(found, "nkom-mobile-homes", c).value for c in ("1515", "1818")}) == 2


def _swap_labels(real):
    label = real["water"]["dimension"]["NIVA"]["category"]["label"]
    label["1"], label["2"] = label["2"], label["1"]


def _group_off(real):
    real["water"]["value"] = [v / 2 if isinstance(v, (int, float)) else v for v in real["water"]["value"]]


@pytest.mark.parametrize("change", [
    _swap_labels, _group_off,
    lambda real: real["water"]["value"].pop(),
    lambda real: real["klass"]["codes"].pop(0),
    lambda real: real.update(nkom_page=real["nkom_page"].replace("Mobildekning 2025", "Mobil")),
])
def test_another_shape_stops_the_source(read, change):
    with pytest.raises(common.SourceError):
        read(change)


def test_old_years_stop_the_source(read):
    with pytest.raises(common.SourceError, match="other years"):
        read(today=date(2030, 1, 1))


@pytest.mark.parametrize("book, old, new", [("mobildekning", "Basis", "Utvidet"), ("mobildekning", "4G + 5G", "5G SA"), ("dekning", "Fiber<", "Kobber<"), ("dekning", "FYRESDAL", "FYRESDALEN")])
def test_a_moved_column_or_unknown_name_stops_the_source(read, book, old, new):
    with pytest.raises(common.SourceError):
        read(books={**BOOKS, book: with_strings(BOOKS[book], old, new)})


def test_the_country_and_the_sentences_of_the_regulation_come_with_the_figures(read):
    measures = {m.id: m for m in read().measures}
    assert dict(measures["fhi-water-steady"].country)["2025"] == 84.9 and not measures["nkom-mobile-area"].country
    assert [(t.kind, t.section or t.url) for m in measures.values() for t in m.ties] == [("law", "9"), ("law", "26"), ("advice", "https://nkom.no/sikkerhet-og-beredskap/forsterket-ekom")]


@needs_node
def test_the_page_says_what_is_not_known_and_never_that_the_network_works_without_power(read):
    found = read()
    little = next(r.region_code for r in found.rows if r.mark == supply.TOO_LITTLE and r.period == "2025" and r.measure == "fhi-water-steady")
    measures = [{**vars(m), "ties": [{**vars(t), "document_title": "Forskriften", "document_short_title": None, "section_id": "s", "section_number": t.section} for t in m.ties]} for m in found.measures]
    outlook = lambda code, **new: [{**m, "figures": [{**vars(r), **new.get(m["id"].replace("-", "_"), {})} for r in found.rows if (r.region_code, r.measure) == (code, m["id"])]} for m in measures]  # noqa: E731
    parts = "".join((ROOT / "site/portal/src" / name).read_text("utf-8") for name in ("prepared.js", "supply.js"))
    given = json.dumps([outlook("4032"), outlook(little), outlook("4032", fhi_water_steady={"value": 60}, fhi_water_interrupted={"value": 40}, fhi_water_clean={"value": None, "mark": supply.TOO_LITTLE}), []])
    fyresdal, unknown, cut, nothing = json.loads(run_node(SHOWN + parts + f"\nconsole.log(JSON.stringify({given}.map(o => {{ const n = supplyOf(o, 'Kommunen'); return n && flat(n); }})));", check=True, timeout=30).stdout)
    first = fyresdal.split("Alle tallene om vann")[0]
    assert "94.8 % av dem som får vann fra vannverk i Kommunen, hadde stabil vannforsyning i 2025." in first and "I hele landet var det 84.9 %" in first
    assert "For 5.2 % vet vi ikke hvor stabil vannforsyningen er" in first and "lange avbrudd" not in first and "23.7 % av arealet er uten mobildekning ute" in first
    assert "Forskriften sier: «Vannverkseieren skal sikre" in first.replace("§ 9 i ", "") and "Nkom<https://nkom.no/sikkerhet-og-beredskap/forsterket-ekom> skriver: «I kommuner med forsterket ekom" in first
    assert "Det finnes ikke nok tall til å si hvor stabil vannforsyningen er i Kommunen." in unknown and supply.TOO_LITTLE in unknown and "0 % av dem som får vann" not in unknown
    assert "Vi vet ikke hvor stabil vannforsyningen er" in unknown
    assert "Vi vet ikke om vannprøvene viser trygt vann" in cut
    assert "40 % får vann fra et vannverk med lange avbrudd" in cut and "vet vi ikke hvor stabil" not in cut
    for text in (fyresdal, unknown, cut):
        assert "Tallene om dekning svarer ikke på det." in text and "[Ikke validert]" in text and "undefined" not in text and "NaN" not in text and "null " not in text
    assert nothing is None
