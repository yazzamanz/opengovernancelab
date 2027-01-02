"""SSB connector (issue #41). No network: a small fake stands in for SSB and Klass."""

from __future__ import annotations

import hashlib
import inspect
import io
import json
import re
import time
import urllib.error
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from itertools import product
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from public_services import http, last_good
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
    def __init__(self, regions_07459=None, regions_14746=None, klass_codes=None, registered_years=None):
        self.regions = {"07459": regions_07459 or REGIONS + ["0101"], "14746": regions_14746 or REGIONS}
        self.years = {"07459": registered_years or YEARS, "14746": YEARS}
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
                                                             "ContentsCode": list(CONTENTS), "Tid": self.years[table]})
        assert query["valueCodes[Region]"] == "????" and query["valueCodes[Alder]"] == "*"
        if missing := [y for y in query["valueCodes[Tid]"].split(",") if y not in self.years[table]]:
            raise SourceError(f"SSB table {table}: HTTP 400 for valueCodes[Tid]={','.join(missing)}")  # as SSB answers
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


def test_registered_year_is_the_newest_the_table_has_early_in_the_year(tmp_path, capsys):
    """On 1 January SSB has not yet published this year's population: the year before is read, and named."""
    get = FakeSources(registered_years=["2023", "2024", "2025"])
    manifest = run_population(tmp_path, "2026-01-01", ["MMMM"], "2026-01-01T06:00:00Z", get)
    assert manifest["ok"] and manifest["reference_year"] == "2025" and manifest["klass_date"] == "2026-01-01"
    registered = [json.loads(line) for line in (tmp_path / RECORDS_FILE).read_text(encoding="utf-8").splitlines()]
    assert {tuple(r["years"]) for r in registered if r["series"] == "registered"} == {("2025",)}
    assert "registered population of 1 January 2025" in capsys.readouterr().err
    assert any("codesAt" in c and "2026-01-01" in c for c in get.calls)  # the kommune set is still today's


def test_registered_year_is_never_later_than_asked():
    meta = FakeSources(registered_years=["2025", "2026", "2027"])("https://x/tables/07459/metadata")
    assert population.newest_year(meta, "2026", "07459") == "2026"
    with pytest.raises(SourceError):
        population.newest_year(meta, "2024", "07459")


def test_mutant_asking_for_this_year_fails(tmp_path, monkeypatch):
    """Ask for the year of --date, whose default is date.today().year, and the run breaks as it did on 1 January 2027."""
    monkeypatch.setattr(population, "newest_year", lambda metadata, at_most, table: at_most)
    with pytest.raises(SourceError, match="HTTP 400"):
        run_population(tmp_path, "2026-01-01", ["MMMM"], None, FakeSources(registered_years=["2024", "2025"]))


def test_cli_rejects_a_bad_date(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["population", "--out", "x", "--date", "2026-13-01"])
    assert stop.value.code == 2


# --- when SSB cannot be read (issue #547) ------------------------------------------------------------------------------------

def _http(code):
    return urllib.error.HTTPError("https://data.ssb.no/x", code, "x", {}, None)


@pytest.fixture
def ssb(monkeypatch):
    """SSB as the connector asks it: ``ssb(answers)`` gives the addresses asked for and the waits. An answer is a status or a body."""
    defaults = http.get_json.__defaults__

    def start(answers):
        asked, waits = [], []

        def opener(request, timeout):
            asked.append(request.full_url)
            answer = answers(request.full_url, len(asked))
            if isinstance(answer, int):
                raise _http(answer)
            return io.BytesIO(json.dumps(answer).encode())

        monkeypatch.setattr(http.get_json, "__defaults__", tuple(opener if d is http._default_opener else waits.append if d is time.sleep else d for d in defaults))
        monkeypatch.setattr(http, "_default_opener", opener)  # what the paced questions of the commands go through
        return asked, waits
    return start


TABLE = pxweb.data_url("12364", {"KOKkommuneregion0000": "*"})


def test_a_400_is_asked_once_more_and_the_answer_is_used(ssb):
    asked, waits = ssb(lambda url, n: 400 if n == 1 else {"a": 1})
    assert pxweb.ask(TABLE) == {"a": 1} and len(asked) == 2 and waits == [15.0]


def test_a_second_400_is_an_error_that_names_the_table_and_the_status(ssb):
    asked, waits = ssb(lambda url, n: 400)
    with pytest.raises(SourceError, match="SSB table 12364: HTTP 400"):
        pxweb.ask(TABLE)
    assert len(asked) == 2 and waits == [15.0]


@pytest.mark.parametrize("code", [401, 403])
def test_a_refusal_is_never_asked_again(ssb, code):
    asked, waits = ssb(lambda url, n: code)
    with pytest.raises(http.Refused, match=f"HTTP {code}"):
        pxweb.ask(TABLE)
    assert len(asked) == 1 and waits == []


def _days_ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _totals(tmp_path, monkeypatch, answer, name, *more):
    """One run of ``function-totals``. ``answer`` stands in for what the run gives: an error, or None for a good run."""
    from ssb_pxweb import __main__ as entry

    def run(out, retrieved_at=None, get=None):
        if answer:
            raise answer
        body = json.dumps({"id": "a", "provenance": {"retrieved_at": retrieved_at}}).encode() + b"\n"
        out.mkdir(parents=True, exist_ok=True)
        (out / entry.TOTALS_FILE).write_bytes(body)
        manifest = {"ok": True, "retrieved_at": retrieved_at, "outputs": {entry.TOTALS_FILE: {"sha256": hashlib.sha256(body).hexdigest()}}}
        (out / entry.TOTALS_MANIFEST).write_text(json.dumps(manifest))
        return manifest
    monkeypatch.setattr(entry, "run_function_totals", run)
    return entry.main(["function-totals", "--out", str(tmp_path / name), "--last-good", str(tmp_path / "kept"), *more]), tmp_path / name


def test_the_figures_of_the_last_good_run_are_used_when_ssb_cannot_be_read(tmp_path, monkeypatch, capsys):
    assert _totals(tmp_path, monkeypatch, None, "first", "--retrieved-at", _days_ago(3))[0] == 0
    assert "[figures]" not in capsys.readouterr().out
    code, second = _totals(tmp_path, monkeypatch, SourceError("SSB table 12367: HTTP 400 from https://data.ssb.no/x"), "second")
    said = capsys.readouterr().out
    assert code == 0 and f"as it was read on {_days_ago(3)[:10]} is used: SSB table 12367: HTTP 400" in said
    assert {f.name: f.read_bytes() for f in second.iterdir()} == {f.name: f.read_bytes() for f in (tmp_path / "first").iterdir()}


@pytest.mark.parametrize("days, error", [(15, SourceError("HTTP 400")), (None, SourceError("HTTP 400")), (1, http.Refused("HTTP 403"))])
def test_old_figures_none_at_all_or_a_refusal_stop_the_run(tmp_path, monkeypatch, capsys, days, error):
    if days is not None:
        _totals(tmp_path, monkeypatch, None, "first", "--retrieved-at", _days_ago(days))
    code, second = _totals(tmp_path, monkeypatch, error, "second")
    assert code == 2 and not second.exists() and capsys.readouterr().err.startswith("error: HTTP 40")


def test_figures_for_another_set_of_kommuner_do_not_stand_in(tmp_path):
    kept, body = tmp_path / "kept", b"{}\n"
    kept.mkdir()
    (kept / "r").write_bytes(body)
    (kept / "m").write_text(json.dumps({"ok": True, "retrieved_at": "2026-12-30T00:00:00Z", "klass_date": "2026-01-01", "outputs": {"r": {"sha256": hashlib.sha256(body).hexdigest()}}}))
    with pytest.raises(last_good.NoLastGood, match="klass_date"):
        last_good.use(kept, tmp_path / "out", "r", "m", date(2027, 1, 2), {"klass_date": "2027-01-01"})
    assert last_good.use(kept, tmp_path / "out", "r", "m", date(2026, 12, 31), {"klass_date": "2026-01-01"})["ok"]


def test_every_command_the_build_asks_ssb_with_can_use_the_last_good_run():
    from ssb_pxweb import __main__ as entry
    script = (Path(__file__).resolve().parents[1] / "scripts" / "netlify_build.sh").read_text("utf-8")
    asked = re.findall(r'-m ssb_pxweb (\S+) --out "\$SSBDIR" \$\{STORE:\+--last-good "\$STORE/ssb"\}', script)
    assert asked == ['"$1"', "state-services"] and script.count("-m ssb_pxweb ") == len(asked)
    once = re.findall(r"^ +ssb_once ([a-z-]+) (\S+) \|\| return 1$", script, re.M)  # the one place that asks for the other five (issue #951)
    assert sorted([*(command for command, _ in once), "state-services"]) == sorted(entry.KEPT) and all(entry.KEPT[command][0] == file for command, file in once)


def test_every_run_asks_ssb_through_the_connectors_own_way_of_asking():
    from ssb_pxweb import __main__ as entry
    runs = [getattr(entry, name) for name in dir(entry) if name.startswith("run_")]
    assert len(runs) >= 7 and all(inspect.signature(run).parameters["get"].default is pxweb.ask for run in runs)


@pytest.mark.parametrize("command, table", [("accounts", "12143"), ("accounts", "12364"), ("function-totals", "12367"), ("function-totals", "12368"), ("function-totals", "12005")])
def test_a_400_on_one_table_is_asked_once_more_and_then_the_last_good_file_is_used(tmp_path, monkeypatch, capsys, ssb, command, table):
    """Through the command itself. What is made of SSB's answers is not the point here, so that part is a stand-in."""
    from ssb_pxweb import __main__ as entry
    records, manifest = entry.KEPT[command]
    monkeypatch.setattr(entry.together, "wanted", lambda: [])   # each question by itself; the joined ones are in test_ssb_together.py
    monkeypatch.setattr(entry.klass, "kommuner_at", lambda on, get: {"0301": "Oslo"})
    monkeypatch.setattr(entry.klass, "earlier_numbers", lambda on, since, get: {})
    monkeypatch.setattr(pxweb, "check", lambda dataset, number: None)
    monkeypatch.setattr(entry.accounts, "function_totals", lambda dataset, url, at, number, country: [{"id": f"{number}:{n}", "year": "2025"} for n in range(entry.FEWEST_FUNCTIONS)])

    monkeypatch.setattr(entry.accounts, "function_spending", lambda dataset, kommuner, at: [{"id": f"functions:{code}"} for code in kommuner])
    monkeypatch.setattr(entry.topics, "read", lambda kommuner, get, at, earlier: ([{"id": f"topics:{code}"} for code in kommuner], []))

    def read(retrieved_at, get):
        get(pxweb.data_url("12005", {}))   # one of the counts of people in a service, which go in the same file
        return [{"id": "ssb:count:a", "table": "12005", "year": "2025", "provenance": {"table_updated": "2026-12-01"}}]
    monkeypatch.setattr(entry.counts, "read", read)
    monkeypatch.setattr(entry.life_events, "read", lambda retrieved_at, get: [{"id": "ssb:life-event-count:a", "type": "life_event_count", "table": "12005", "year": "2025", "provenance": {"table_updated": "2026-12-01"}}])
    monkeypatch.setattr(entry.breakdown, "read", lambda retrieved_at, get: [{"id": f"parts:{n}", "read": "use"} for n in range(entry.FEWEST_FUNCTIONS)])

    def build(kommuner, tables, get, retrieved_at, earlier=None):
        for number in tables:
            get(pxweb.data_url(number, {}))
        return [{"id": "a"}], {"tables": {}}
    monkeypatch.setattr(entry.users, "build", build)
    monkeypatch.setattr(entry.production, "build", lambda kommuner, get, retrieved_at: ([], {}))

    def run(name, *more):
        return entry.main([command, "--out", str(tmp_path / name), "--last-good", str(tmp_path / "kept"), *more])

    ssb(lambda url, n: {"updated": "2026-12-01"})
    assert run("first", "--retrieved-at", _days_ago(2)) == 0
    capsys.readouterr()
    times = Counter()

    def once(url, n):
        times[f"/{table}/" in url] += 1
        return 400 if f"/{table}/" in url and times[True] == 1 else {"updated": "2026-12-01"}
    ssb(once)
    assert run("second") == 0 and times[True] == 2 and "[figures]" not in capsys.readouterr().out   # the answer to the second try is used

    asked, waits = ssb(lambda url, n: 400 if f"/{table}/" in url else {"updated": "2026-12-01"})
    (tmp_path / "kept" / manifest).write_bytes((tmp_path / "first" / manifest).read_bytes())
    (tmp_path / "kept" / records).write_bytes((tmp_path / "first" / records).read_bytes())
    assert run("third") == 0
    said = capsys.readouterr().out
    assert f"as it was read on {_days_ago(2)[:10]} is used: SSB table {table}: HTTP 400" in said
    assert sum(f"/{table}/" in url for url in asked) == 2 and waits == [15.0]
    assert (tmp_path / "third" / manifest).read_bytes() == (tmp_path / "first" / manifest).read_bytes()
