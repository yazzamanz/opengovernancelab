"""SSB connector (issue #41). No network: a small fake stands in for SSB and Klass."""

from __future__ import annotations

import json
from itertools import product
from urllib.parse import parse_qs, urlparse

import pytest

from public_services.http import SourceError
from ssb_pxweb import klass, population, pxweb
from ssb_pxweb.__main__ import MANIFEST_FILE, RECORDS_FILE, main, run_population

AGES = ["000", "001", "105+"]
YEARS = [str(y) for y in range(2026, 2033)]  # seven years: two requests
CONTENTS = {"Personer": "Hovedalternativet (MMMM)", "Personer1": "Lav nasjonal vekst (LLML)",
            "Personer2": "Høy nasjonal vekst (HHMH)", "Personer8": "Ingen flytting (MM00)"}
REGIONS = ["0", "31", "0301", "3101"]


def value(table, region, age, contents, year):
    """A number that is different for every cell, so a mix-up shows."""
    base = int(region) * 1000 + AGES.index(age) * 100 + (int(year) - 2026)
    return base if table == "07459" or year == "2026" else base + 10 * (list(CONTENTS).index(contents) + 1)


def dataset(table, label, dims):
    names = list(dims)
    return {
        "class": "dataset", "label": f"{table}: {label}", "updated": "2026-06-12T06:00:00Z",
        "id": names, "size": [len(dims[n]) for n in names],
        "dimension": {n: {"category": {"index": {c: i for i, c in enumerate(dims[n])},
                                       "label": {c: CONTENTS.get(c, c) for c in dims[n]}}} for n in names},
        "value": [value(table, *[dict(zip(names, key))[n] for n in ("Region", "Alder", "ContentsCode", "Tid")])
                  for key in product(*dims.values())],
    }


class FakeSources:
    def __init__(self, regions_07459=None, regions_14746=None, klass_codes=None):
        self.regions = {"07459": regions_07459 or REGIONS + ["0101"], "14746": regions_14746 or REGIONS}
        self.klass_codes = klass_codes or [("0301", "Oslo - Oslove"), ("3101", "Halden"), ("9999", "Uoppgitt")]
        self.calls: list[str] = []

    def __call__(self, url):
        self.calls.append(url)
        parsed = urlparse(url)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        if "/klass/" in url and "codesAt" in url:
            return {"codes": [{"code": c, "name": n} for c, n in self.klass_codes]}
        if "/klass/" in url:
            rows = [{"code": "0301", "name": "Oslo", "validFromInRequestedRange": "1925-01-01", "validToInRequestedRange": "2026-01-01"},
                    {"code": "0301", "name": "Oslo - Oslove", "validFromInRequestedRange": "2026-01-01", "validToInRequestedRange": "2026-01-02"},
                    {"code": "3101", "name": "Halden", "validFromInRequestedRange": "2024-01-01", "validToInRequestedRange": "2026-01-02"},
                    {"code": "9999", "name": "Uoppgitt", "validFromInRequestedRange": "1838-01-01", "validToInRequestedRange": "2026-01-02"}]
            return {"codes": [r for r in rows if r["code"] in dict(self.klass_codes)]}
        table = parsed.path.split("/tables/")[1].split("/")[0]
        if parsed.path.endswith("/metadata"):
            return dataset(table, "Framskrevet folkemengde", {"Region": self.regions[table], "Alder": AGES,
                                                             "ContentsCode": list(CONTENTS), "Tid": YEARS})
        assert query["valueCodes[Region]"] == "????" and query["valueCodes[Alder]"] == "*"
        regions = [r for r in self.regions[table] if len(r) == 4]
        return dataset(table, "data", {"Region": regions, "Alder": AGES,
                                       "ContentsCode": query["valueCodes[ContentsCode]"].split(","),
                                       "Tid": query["valueCodes[Tid]"].split(",")})


def test_data_url_keeps_codes_and_patterns():
    url = pxweb.data_url("14746", {"Region": "????", "Alder": ["000", "105+"], "Tid": ["2026"]})
    query = parse_qs(urlparse(url).query)
    assert query["valueCodes[Region]"] == ["????"]
    assert query["valueCodes[Alder]"] == ["000,105+"]
    assert query["outputFormat"] == ["json-stat2"]


def test_cells_follow_json_stat_order():
    data = dataset("14746", "x", {"Region": ["0301", "3101"], "Alder": AGES, "ContentsCode": ["Personer"], "Tid": ["2026", "2027"]})
    got = list(pxweb.cells(data))
    assert len(got) == 12
    assert got[0] == (("0301", "000", "Personer", "2026"), value("14746", "0301", "000", "Personer", "2026"))
    assert got[1][0] == ("0301", "000", "Personer", "2027")
    assert got[-1] == (("3101", "105+", "Personer", "2027"), value("14746", "3101", "105+", "Personer", "2027"))


@pytest.mark.parametrize("damage", [
    lambda d: d.update(value=d["value"][:-1]),
    lambda d: d.update(label="07459: other table"),
    lambda d: d.update({"class": "error"}),
    lambda d: d.update(value={"0": 1}),
    lambda d: d["dimension"]["Alder"]["category"]["index"].pop("001"),
])
def test_check_refuses_a_broken_answer(damage):
    data = dataset("14746", "x", {"Region": ["0301"], "Alder": AGES, "ContentsCode": ["Personer"], "Tid": ["2026"]})
    damage(data)
    with pytest.raises(SourceError):
        pxweb.check(data, "14746")


def test_kommuner_at_drops_unknown_and_takes_the_current_period():
    assert klass.kommuner_at("2026-01-01", FakeSources()) == [
        {"code": "0301", "name": "Oslo - Oslove", "valid_from": "2026-01-01"},
        {"code": "3101", "name": "Halden", "valid_from": "2024-01-01"},
    ]


def test_kommuner_at_fails_when_a_code_has_no_period():
    with pytest.raises(SourceError):
        klass.kommuner_at("2026-01-01", FakeSources(klass_codes=[("0301", "Oslo - Oslove"), ("4601", "Bergen")]))


def test_alternatives_come_from_the_table_labels():
    found = population.alternatives_in(FakeSources()("https://x/tables/14746/metadata"))
    assert found["LLML"] == {"contents_code": "Personer1", "label": "Lav nasjonal vekst (LLML)"}
    assert set(found) == {"MMMM", "LLML", "HHMH", "MM00"}


def test_build_puts_every_value_in_its_place():
    get = FakeSources()
    kommuner = klass.kommuner_at("2026-01-01", get)
    records, facts = population.build(kommuner, "2026", ["MMMM", "HHMH"], get, "2026-12-19T12:00:00Z")
    assert len(records) == 2 * 3
    assert len({r["id"] for r in records}) == len(records)
    by = {(r["region_code"], r["alternative"]): r for r in records}
    registered = by[("3101", None)]
    assert registered["series"] == "registered" and list(registered["years"]) == ["2026"]
    assert registered["years"]["2026"] == [value("07459", "3101", a, "Personer1", "2026") for a in AGES]
    high = by[("0301", "HHMH")]
    assert high["contents_code"] == "Personer2" and high["table"] == "ssb:table:14746"
    assert list(high["years"]) == YEARS
    for year in YEARS:
        assert high["years"][year] == [value("14746", "0301", a, "Personer2", year) for a in AGES]
    assert high["region_valid_from"] == "2026-01-01" and high["age_codes"] == AGES
    assert facts["cells_without_value"] == 0 and facts["kommuner"] == 2
    data_calls = [c for c in get.calls if "/tables/14746/data" in c]
    assert len(data_calls) == 2  # seven years, five per request


def test_build_refuses_an_unknown_alternative():
    get = FakeSources()
    with pytest.raises(SourceError):
        population.build(klass.kommuner_at("2026-01-01", get), "2026", ["XXXX"], get)


def test_run_writes_records_and_manifest(tmp_path):
    manifest = run_population(tmp_path, "2026-01-01", ["MMMM"], "2026-12-19T12:00:00Z", FakeSources())
    assert manifest["ok"] and manifest["records"] == 4 and manifest["failures"] == []
    lines = (tmp_path / RECORDS_FILE).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 4 and json.loads(lines[0])["provenance"]["retrieved_at"] == "2026-12-19T12:00:00Z"
    assert json.loads((tmp_path / MANIFEST_FILE).read_text())["licence"]["verified"] is False


def test_run_fails_when_a_table_lacks_a_kommune(tmp_path):
    manifest = run_population(tmp_path, "2026-01-01", ["MMMM"], None, FakeSources(regions_14746=["0", "0301"]))
    assert not manifest["ok"]
    assert manifest["failures"] == ["kommune_missing_in_projected_table"]
    assert manifest["kommuner_not_in_projected_table"] == ["3101"]


def test_cli_rejects_a_bad_date(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["population", "--out", "x", "--date", "2026-13-01"])
    assert stop.value.code == 2
