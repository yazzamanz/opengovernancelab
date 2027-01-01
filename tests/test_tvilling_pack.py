"""The connector tvilling_pack (issue #1153): shapes, what each source's answer is read as, and a pack that is whole or is not used. No test asks a site."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tarfile
import time
import zipfile
from datetime import UTC, date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from typing import Any
from urllib.error import HTTPError

import pytest
import yaml

from ogl_publish import privacy
from ogl_publish.tvilling import named
from ogl_publish.tvilling.common import Files, Source
from ogl_publish.tvilling.pack import FILES, PARTS, Pack
from tvilling_pack import __main__ as program
from tvilling_pack import energy, ks, nature, places, shape, statistics
from tvilling_pack import web as web_module
from tvilling_pack.web import Patience, SourceError, Web, blocks

TODAY = date(2026, 12, 28)
ROOT = Path(__file__).resolve().parents[1]


class Answers(Web):
    """Gives what a test has written down, by a part of the address."""

    def __init__(self, answers: dict[str, Any]) -> None:
        super().__init__(None)
        self.answers = answers

    def bytes(self, address: str, timeout: float = 120.0, headers: dict[str, str] | None = None, patience: Patience | None = None) -> bytes:
        found = next((answer for part, answer in self.answers.items() if part in address), None)
        if found is None:
            raise SourceError(f"no answer for {address}")
        return found if isinstance(found, bytes) else json.dumps(found).encode()


# --- shapes

def points(numbers: list[int]) -> list[tuple[int, int]]:
    x, y = numbers[:2]
    out = [(x, y)]
    for dx, dy in zip(numbers[2::2], numbers[3::2]):
        x, y = x + dx, y + dy
        out.append((x, y))
    return out


def test_a_ring_is_closed_and_a_small_one_is_left_out():
    square = [(0, 0), (100, 0), (100, 100), (0, 100), (0, 0)]
    assert points(shape.ring(square, 5)) == square and shape.ring(square, 5, least=20_000) is None


def test_a_narrow_area_is_not_thinned_away():
    """On a map a place that is gone looks like a place that never was."""
    assert shape.ring([(0, 0), (1000, 0), (1000, 90), (0, 90), (0, 0)], 260, least=30_000) is not None


def test_the_side_two_areas_share_is_no_border():
    left, right = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)], [(10, 0), (20, 0), (20, 10), (10, 10), (10, 0)]
    (border,) = shape.outline([left, right])
    assert set(border) == {(0, 0), (10, 0), (20, 0), (20, 10), (10, 10), (0, 10)} and not any({a, b} == {(10, 0), (10, 10)} for a, b in zip(border, border[1:]))


def test_pieces_of_a_road_are_joined_and_a_crossing_is_not_passed():
    assert shape.joined([[(0, 0), (1, 0)], [(2, 0), (1, 0)]]) == [[(0, 0), (1, 0), (2, 0)]]
    assert len(shape.joined([[(0, 0), (1, 0)], [(1, 0), (2, 0)], [(1, 0), (1, 5)]])) == 3


def test_neighbours_still_meet_after_thinning():
    bend = [(10, y) if y % 2 else (11, y) for y in range(1, 10)]
    left = [[(0, 0), (10, 0), *bend, (10, 10), (0, 10), (0, 0)]]
    right = [[(10, 0), (20, 0), (20, 10), (10, 10), *bend[::-1], (10, 0)]]
    above = [[(0, 10), (10, 10), (20, 10), (20, 20), (0, 20), (0, 10)]]
    below = [[(0, -9), (20, -9), (20, 0), (10, 0), (0, 0), (0, -9)]]
    thin = shape.thin_together([left, right, above, below], 3)
    assert set(thin[0][0]) & set(thin[1][0]) == {(10, 0), (10, 10)} and not set(bend) & (set(thin[0][0]) | set(thin[1][0]))


# --- sources

def ssb(table: str, **axes: list[str]) -> dict[str, Any]:
    size = [len(codes) for codes in axes.values()]
    count = 1
    for n in size:
        count *= n
    return {"class": "dataset", "label": f"{table}: x", "id": list(axes), "size": size, "value": list(range(count)), "dimension": {name: {"category": {"index": {c: i for i, c in enumerate(codes)}, "label": {}}} for name, codes in axes.items()}}


def test_money_by_age_has_the_edges_of_ssb():
    web = Answers({"10942": ssb("10942", HovedLikning=["25", "31"], Alder=["17+", "17-24", "80+"], ContentsCode=["GjAlle"], Tid=["2025"])})
    assert statistics.money_by_age(web) == {"tax": {"year": 2025, "ages": [[17, 24, 1], [80, None, 2]]}, "pen": {"year": 2025, "ages": [[17, 24, 4], [80, None, 5]]}}


def test_the_money_of_the_bydeler_says_which_years_it_is_for():
    """The page puts no year on it by itself: a year SSB has not published yet would get another year's name."""
    kinds = ["MedianBtoInnt", "MedianGjeld", "MedianBtoFormue"]
    web = Answers({"10826/metadata": {"dimension": {"Region": {"category": {"label": {"030101a": "Gamle Oslo"}}}}},
                   "10826": ssb("10826", Region=["030101a"], Alder=["010", "085"], ContentsCode=["Personer"], Tid=["2016", "2017"]),
                   "05854": ssb("05854", Region=["030101a"], Alder=["999D"], ContentsCode=kinds, Tid=["2015", "2016"])})
    _, money = statistics.bydeler(web, {"030101": [[0, 0]]}, 2017)
    assert money == {"years": ["2015", "2016"], "of": {"030101a": [[0, 1], [2, 3], [4, 5]]}}


def test_the_electricity_says_which_month_it_begins_with_and_which_year_a_share_is_from(monkeypatch: pytest.MonkeyPatch):
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    seconds = [start + 900 * i for i in range(2 * energy.QUARTERS_A_WEEK)]
    empty = {"unix_seconds": [], "countries": []}
    monkeypatch.setattr(energy, "FLOWS", "https://flows.example/cbpf")
    web = Answers({"start=2026-01-01": {"unix_seconds": seconds, "countries": [{"name": link["api"], "data": [-1.0] * len(seconds)} for link in energy.LINKS]}, "cbpf": empty})
    said = energy.cables(web, date(2026, 1, 14))
    months = said["links"][0]["m"]
    assert said["m0"] == "2015-01" and len(months) == 12 * 12 and months.index([1344.0 / 4, 0.0]) == 11 * 12  # January 2026, eleven years after the first month
    assert all((link["av"] is None) == (link["av_y"] is None) for link in said["links"])
    assert said["by"] == energy.ENERGY_CHARTS


@pytest.mark.parametrize(("days", "since"), [(366, None), (300, "2025-01-01")])
def test_a_share_of_the_time_is_for_a_year_only_when_there_is_a_year(days: int, since: str | None):
    seconds = [int(datetime(2024, 12, 31, 23, tzinfo=UTC).timestamp()) + 900 * at for at in range(days * 96)]
    assert energy._layer(energy.STATNETT, seconds, {link["id"]: [0.1] * len(seconds) for link in energy.LINKS}, 2025)["since"] == since


def test_a_kostra_grouping_without_its_kommuner_is_passed_over():
    """SSB published the groups of 2026 before the table of which kommuner they hold."""
    table = {"name": "KOSTRA - kommunegruppering 2020 - Kommuneinndeling 2026", "_links": {"self": {"href": "https://ssb/correspondencetables/9"}}}
    web = Answers({"classifications/112": {"versions": [{"id": 1, "validFrom": "2020-01-01"}, {"id": 2, "validFrom": "2026-01-01"}]},
                   "versions/2": {"name": "ny", "correspondenceTables": [], "classificationItems": []},
                   "versions/1": {"name": "gammel", "correspondenceTables": [table], "classificationItems": [{"code": "EKG12", "name": "Gruppe 12", "notes": "Store\n"}]},
                   "correspondencetables/9": {"correspondenceMaps": [{"sourceCode": "EKG12", "targetCode": "1103"}]}})
    assert statistics.kostra_groups(web, 2026) == {"version": "gammel, kommuner i 2026", "of": {"1103": 12}, "names": {12: "Store"}}


def test_an_old_name_leads_to_the_kommuner_of_today_through_every_change():
    changes = [{"oldCode": "1624", "oldName": "Rissa", "newCode": "5023"}, {"oldCode": "5023", "oldName": "Rissa", "newCode": "5054"}, {"oldCode": "9", "oldName": "Borte", "newCode": "8"}]
    assert statistics.earlier_names(Answers({"changes": {"codeChanges": changes}}), ["5054"], 2026) == {"Rissa": ["5054"]}


def kindergarten(name: str, kind: str = "OrdinærBarnehage", owner: str = "Privat", number: str = "2") -> list[Any]:
    """Number 1 is one person's, number 2 a company's. The names are made up."""
    fields = {"barnehagenavn": name, "barnehagetype": kind, "kommunenummer": "0301", "antallBarn": "4", "antallAnsatte": "1", "eierforhold": owner, "organisasjonsnummer": number}
    return places._kindergarten("".join(f"<app:{k}>{v}</app:{k}>" for k, v in fields.items()), 1234, 5678, {"2"})


FAMILY, HIDDEN = "Familiebarnehage", ["Barnehage", 1200, 5700, "0301", None, None, "Barnehage", "Privat"]


@pytest.mark.parametrize("row", [kindergarten("Kari Hansens familiebarnehage", FAMILY), kindergarten("Solstua familiebarnehage")])
def test_a_family_barnehage_has_no_name_and_no_count_and_no_exact_place(row: list[Any]):
    assert row == [FAMILY, 1200, 5700, "0301", None, None, FAMILY, "Privat"]


@pytest.mark.parametrize("row", [
    kindergarten("Solstua v/ Kari Hansen"), kindergarten("Kari Hansen ENK"), kindergarten("Solstua barnehage Kari Hansen"), kindergarten("Lille natur og gårdsbarnehage Kari Marie Hansen"),
    kindergarten("Solstua barnehage Kari Hansen AS"), kindergarten("Kari Hansen"),  # by the words
    kindergarten("Solstua barnehage", number="1"), kindergarten("Solstua barnehage Zxyra Qvalle", number="1"),  # by the register, whatever the words are
    kindergarten("Solstua barnehage", number="9")])  # the register does not know it
def test_a_barnehage_one_person_owns_is_shown_without_name_count_and_exact_place(row: list[Any]):
    """QA, 29 December 2026: the register writes the owner's name after the barnehage's. The names are made up."""
    assert row == HIDDEN


@pytest.mark.parametrize("row", [kindergarten("Barnas Have V/ Færder kommune"), kindergarten("Ole Brumm barnehage AS"), kindergarten("Ole Brumm barnehage", owner="Offentlig", number="9"), kindergarten("Preg barnehager Tau AS")])
def test_an_ordinary_barnehage_keeps_its_name(row: list[Any]):
    assert row[1:3] == [1234, 5678] and row[4:6] == [4, 1] and row[0] != "Barnehage"


def test_who_owns_a_barnehage_is_asked_of_the_register():
    units = [{"organisasjonsnummer": "11", "overordnetEnhet": "21"}, {"organisasjonsnummer": "12", "overordnetEnhet": "22"}, {"organisasjonsnummer": "13", "overordnetEnhet": "23"}]
    owners = [{"organisasjonsnummer": n, "organisasjonsform": {"kode": k}} for n, k in (("21", "ENK"), ("22", "AS"), ("14", "SA"))] + [{"organisasjonsnummer": "16", "organisasjonsform": None}]
    rules = {"robots.txt": b"User-agent: *\nCrawl-delay: 10\n"}
    web = Answers({**rules, "/underenheter": {"_embedded": {"underenheter": units}, "page": {}}, "/enheter": {"_embedded": {"enheter": owners}, "page": {}}})
    assert places.owned_by_a_company(web, {"11", "12", "13", "14", "15", "16"}) == {"12", "14"}  # 13: an owner the register does not know. 15: not in it at all. 16: no form
    assert web.pauses["data.brreg.no"] == 10.0
    with pytest.raises(SourceError, match="something else"):
        places.owned_by_a_company(Answers({**rules, "enhet": {"feil": "x"}}), {"11"})


@pytest.mark.parametrize(("text", "said"), [
    *((text, "Tilfluktsrom") for text in ("Kari Hansen/ Solveien 92", "Kari Hansen 12", "Skolen / Kari Hansen 4", "Kari Hansen Storgata 4", "Zxyra Qvalle 12", "Zxyra Qvabakken 12", "Lokalet - Kari Hansen")),
    *((text, text) for text in ("Ole Bulls plass 1", "Skolen /Kari Hansens gate 4", "Tilfluktsrom", "Nedre Storgate 3", "Øvre Torv 1", "Solveien 92", "RØROS SKOLE", "Krapfoss skole"))])
def test_an_address_keeps_the_street_and_not_who_is_there(text: str, said: str):
    assert named.address(text) == said


@pytest.mark.parametrize(("name", "layer", "stopped"), [
    ("lag-bhg.json", [["Solstua barnehage Kari Hansen", 1, 1, "0301", 4, 1, "Barnehage", "Privat"]], True), ("lag-bhg.json", [["Ole Brumm barnehage AS", 1, 1, "0301", 4, 1, "Barnehage", "Privat"]], False),
    ("lag-tilf.json", [["Kari Hansen/ Solveien 92", 1, 1, 50]], True), ("lag-tilf.json", [["Kari Hansen 12", 1, 1, 50]], True), ("lag-tilf.json", [["Ole Bulls plass 1", 1, 1, 50]], False), ("lag-skole.json", [["Solvika skole", 1, 1, "Kari Hansen"]], True),
    ("lag-farm.json", [["Solvika", 1, 1, "Kari Hansen"]], True), ("lag-kabel.json", {"links": [{"note": "saksbehandler Kari Hansen"}]}, True), ("lag-skole.json", [["Ole Vig videregående skole", 1, 1]], False)])
def test_a_layer_that_names_somebody_is_stopped_before_it_is_published(tmp_path: Path, name: str, layer: Any, stopped: bool):
    path = tmp_path / name
    path.write_text(json.dumps(layer), "utf-8")
    found = [fault for fault in privacy.file_faults(path, f"tvilling/{name}") if "somebody's name" in fault]
    assert len(found) == stopped and not any("Hansen" in fault for fault in found)


def test_the_species_are_read_however_the_field_is_spelled():
    row = {"art_norsk_1": "615 BRISLING", "tidsstart_1": "AUG", "tidsstopp_1": "DES", "art_norsk2": "1022 TORSK", "tidsstart2": "JAN", "tidsslutt2": None}
    assert nature._species(row) == [("Brisling", "AUG", "DES"), ("Torsk", "JAN", None)]


# --- a server that does not behave

class Fake:
    """A web server on this machine. ``answers`` has, by path, what it says each time it is asked; the last is said for ever. A number is a status, ``None`` cuts the line, ``...`` says nothing, b"trickle" says a little all the time, and b"cut" promises more than it says."""

    def __init__(self, answers: dict[str, list[Any]]) -> None:
        self.asked: list[str] = []
        self.answers = answers
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path = self.path.partition("?")[0]
                fake.asked.append(self.path)
                said = fake.answers.get(path, [404])
                answer = said.pop(0) if len(said) > 1 else said[0]
                if answer is None:
                    return self.connection.shutdown(2)
                if answer is ...:
                    return fake.quiet.wait(4) and None
                self.send_response(answer if isinstance(answer, int) else 200)
                if answer == b"cut":
                    self.send_header("Content-Length", "10")
                self.end_headers()
                if answer == b"trickle":
                    for _ in range(80):  # four seconds
                        if fake.quiet.wait(0.05):
                            break
                        self.wfile.write(b" ")
                        self.wfile.flush()
                    return
                if not isinstance(answer, int):
                    self.wfile.write(answer if isinstance(answer, bytes) else json.dumps(answer).encode())

            def log_message(self, *_: Any) -> None:
                pass
        self.quiet = Event()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        Thread(target=self.server.serve_forever, daemon=True).start()

    def __enter__(self) -> "Fake":
        return self

    def __exit__(self, *_: Any) -> None:
        self.quiet.set()
        self.server.shutdown()
        self.server.server_close()


class Clock:
    """Time that goes on only while somebody waits. A program that would wait for ever is stopped after three hours of it."""

    def __init__(self) -> None:
        self.now, self.waits = 1000.0, []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        if seconds:
            self.waits.append(seconds)
            self.now += seconds
        assert self.now < 1000 + 3 * 3600, f"still asking after {self.waits}"


@pytest.fixture(autouse=True)
def nobody_outside(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test asks a real source: what a test has not put in the place of one is not there."""
    for name in ("FLOWS", "STATNETT_DATA"):
        monkeypatch.setattr(energy, name, "http://127.0.0.1:9/nothing")


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    for module in (web_module, energy):
        monkeypatch.setattr(module, "time", clock)
    monkeypatch.setattr(web_module.asked.again, "__defaults__", (clock.sleep,))  # the way the other sources take, which this one must not
    return clock


def ask(fake: Fake, clock: Any, seconds: float = 3600, timeout: float = 5) -> Any:
    """By the way the program takes: ``Web.json``."""
    return Web().json(f"{fake.address}/a", patience=Patience(until=clock.monotonic() + seconds, timeout=timeout))


def test_a_source_that_is_away_is_asked_again_with_growing_waits(clock: Clock):
    with Fake({"/a": [503, None, 429, 504, 502, 500, 503, {"n": 1}]}) as fake:
        assert ask(fake, clock) == {"n": 1}
    assert clock.waits == [30, 60, 120, 300, 600, 600, 600] and len(fake.asked) == 8


def test_a_source_that_stays_away_is_given_up_when_the_time_is_out(clock: Clock):
    with Fake({"/a": [503]}) as fake, pytest.raises(SourceError, match="503"):
        ask(fake, clock)
    assert sum(clock.waits) <= 3600 and len(fake.asked) == len(clock.waits) + 1 == 10  # no wait that would end after the time, and nobody else who asks again


@pytest.mark.parametrize("status", [403, 404])
def test_a_refusal_is_not_asked_for_again(clock: Clock, status: int):
    with Fake({"/a": [status]}) as fake, pytest.raises(SourceError, match=str(status)):
        ask(fake, clock)
    assert len(fake.asked) == 1 and clock.waits == []


@pytest.mark.parametrize("said", [..., b"trickle"])
def test_an_answer_that_never_ends_is_given_up(said: Any):
    """On the real clock: a server that says nothing, and one that says a little all the time."""
    began = time.monotonic()
    with Fake({"/a": [said]}) as fake, pytest.raises(SourceError, match="TimeoutError"):
        ask(fake, time, seconds=1, timeout=0.3)
    assert time.monotonic() - began < 3 and len(fake.asked) == 1


def test_an_answer_that_is_cut_short_is_no_answer(clock: Clock):
    with Fake({"/a": [b"cut", {"n": 1}]}) as fake:
        assert ask(fake, clock) == {"n": 1} and clock.waits == [30]


def test_a_patient_answer_is_kept_for_work_on_the_program(clock: Clock, tmp_path: Path):
    with Fake({"/a": [503, {"n": 1}, {"n": 2}]}) as fake:
        web, patience = Web(tmp_path), Patience(until=clock.now + 3600)
        assert [web.json(f"{fake.address}/a", patience=patience) for _ in range(2)] == [{"n": 1}, {"n": 1}] and len(fake.asked) == 2


def flows() -> dict[str, Any]:
    start = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp())
    seconds = [start + 900 * i for i in range(2 * energy.QUARTERS_A_WEEK)]
    return {"unix_seconds": seconds, "countries": [{"name": link["api"], "data": [-1.0] * len(seconds)} for link in energy.LINKS]}


def test_energy_charts_is_waited_for(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(energy, "FIRST_YEAR", 2026)
    with Fake({"/cbpf": [None, 504, flows()]}) as fake:
        monkeypatch.setattr(energy, "FLOWS", f"{fake.address}/cbpf")
        assert len(energy.cables(Web(), date(2026, 1, 14))["links"]) == len(energy.LINKS)
    assert clock.waits == [30, 60]


def test_the_hour_is_for_all_the_years_together(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    """A source that fails and comes back every year must not hold the run past the time a workflow has: then there is no pack at all."""
    with Fake({"/cbpf": [answer for _ in range(12) for answer in (503, 503, 503, 503, flows())]}) as fake:
        monkeypatch.setattr(energy, "FLOWS", f"{fake.address}/cbpf")
        with pytest.raises(SourceError):
            energy._energy_charts(Web(), date(2026, 1, 14))
    assert sum(clock.waits) <= energy.ENERGY_CHARTS_SECONDS and len({asked for asked in fake.asked}) == 8  # 510 seconds of waiting for each year: the eighth is given up


def statnett(days: int = 40, leave_out: tuple[tuple[str, str], int] | None = None) -> list[dict[str, Any]]:
    """MW for each quarter of an hour since 27 January 2026, as Statnett writes it: out of the first area is positive. Some rows are between other countries, and one border is written the other way."""
    start, rows = int(datetime(2026, 1, 26, 23, tzinfo=UTC).timestamp()), []
    pairs = [pair for borders in energy.BORDERS.values() for pair in borders if pair != ("NO2", "DK1")] + [("DK1", "NO2"), ("DK1", "SE3")]
    for at in range(days * 96):
        for pair in pairs:
            if (pair, at) != leave_out:
                rows.append({"OutAreaElspotId": pair[0], "InAreaElspotId": pair[1], "Value": -100.0 if pair[0] == "DK1" else 100.0, "MeasureDate": 1000.0 * (start + 900 * at), "TimestampUpdated": 0.0})
    return rows


UPDATED = "/restapi/PhysicalFlow/GetTranFlowUpdatedSince"


@pytest.mark.parametrize(("said", "times"), [(401, 1), (403, 1), (429, 3), (500, 3), (503, 3), (None, 3), (b"<!DOCTYPE html><title>Just a moment...</title>", 1), (b"User-agent: *\nDisallow: /data", 1)])
def test_a_robots_txt_that_cannot_be_read_or_says_no_closes_the_site(clock: Clock, monkeypatch: pytest.MonkeyPatch, said: Any, times: int):
    with Fake({"/robots.txt": [said], UPDATED: [statnett()]}) as fake:
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        with pytest.raises(SourceError):
            Web().robots(fake.address, "/data")
        assert fake.asked == ["/robots.txt"] * times
        if said != b"User-agent: *\nDisallow: /data":
            with pytest.raises(SourceError):
                energy._statnett(Web(), date(2026, 3, 8))
    assert set(fake.asked) == {"/robots.txt"}  # and nothing else was asked for


def test_a_robots_txt_that_says_nothing_at_all_closes_the_site(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(web_module, "Patience", lambda until, timeout, waits: Patience(until=time.monotonic() + 0.4, timeout=0.2, waits=(1,)))
    with Fake({"/robots.txt": [...]}) as fake, pytest.raises(SourceError, match="TimeoutError"):
        Web().robots(fake.address, "/data")
    assert fake.asked == ["/robots.txt"]


@pytest.mark.parametrize("said", [404, 410, b"", b"User-agent: *\nCrawl-delay: 7\nDisallow: /other"])
def test_a_site_without_rules_for_the_path_is_open(clock: Clock, said: Any):
    with Fake({"/robots.txt": [said]}) as fake:
        web = Web()
        web.robots(fake.address, "/data")
    assert fake.asked == ["/robots.txt"] and [pause for host, pause in web.pauses.items() if host != "data.ssb.no"] == [7.0 if said and said not in (404, 410) else 0.0]


def test_the_pack_says_when_the_first_source_gave_nothing(clock: Clock, monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    with Fake({"/cbpf": [403], UPDATED: [statnett(), 403]}) as fake:
        monkeypatch.setattr(energy, "FLOWS", f"{fake.address}/cbpf")
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        for name in ("a", "b"):
            program.make(tmp_path / name, tmp_path / "a" / "unpacked", Web(), date(2026, 3, 8), only=["cables"])
    first, second = (json.loads((tmp_path / name / "unpacked" / "pack.json").read_text("utf-8")) for name in ("a", "b"))
    assert [row["job"] for row in first["not_read"]] == ["cables, first source"] and "Energy-Charts" in first["not_read"][0]["why"]
    (both,) = second["not_read"]
    assert both["job"] == "cables" and "Energy-Charts" in both["why"] and "Statnett" in both["why"] and "?country" not in both["why"]
    assert "Statnett" in {source["publisher"] for source in second["sources"]}  # what was read the last time, with its own source


def test_statnett_is_asked_when_energy_charts_does_not_answer(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    with Fake({"/cbpf": [503], UPDATED: [None, statnett()]}) as fake:
        monkeypatch.setattr(energy, "FLOWS", f"{fake.address}/cbpf")
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        said = energy.cables(Web(), date(2026, 3, 8))
    by = {link["id"]: link for link in said["links"]}
    assert said["by"] == energy.STATNETT and said["since"] == "2026-01-27" and said["m0"] == "2026-01"
    assert {name: link["now"] for name, link in by.items()} == {"dk": 100, "nl": 100, "de": 100, "gb": 100, "fi": 100, "se": 400}  # out of Norway, and four borders to Sweden
    assert by["se"]["m"][:2] == [None, [400 * 24 * 28 / 1000, 0.0]] and len(by["se"]["m"]) == 12  # January was under way when the figures begin
    assert by["se"]["h"] == [400] * 168 and (by["se"]["ut"], by["se"]["inn"], by["se"]["top"]) == (100, 0, [400, -400])
    asked = [path for path in fake.asked if "cbpf" not in path]
    assert asked == ["/robots.txt", *[f"{UPDATED}?UpdatedSince=2024-12-31T23:00:00Z"] * 2]


def test_statnett_is_not_asked_when_energy_charts_answers(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(energy, "FIRST_YEAR", 2026)
    with Fake({"/cbpf": [flows()], UPDATED: [statnett()]}) as fake:
        monkeypatch.setattr(energy, "FLOWS", f"{fake.address}/cbpf")
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        assert energy.cables(Web(), date(2026, 1, 14))["by"] == energy.ENERGY_CHARTS
    assert len(fake.asked) == 1


def test_a_country_has_no_figure_when_one_of_its_borders_has_none(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    """Three of the four lines to Sweden are not the flow to Sweden: the quarter before, which has all four, is shown."""
    with Fake({UPDATED: [statnett(leave_out=(("NO3", "SE2"), 40 * 96 - 1))]}) as fake:
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        by = {link["id"]: link["now"] for link in energy._statnett(Web(), date(2026, 3, 8))["links"]}
    assert by["se"] == 400 and by["fi"] == 100


def test_a_figure_for_an_hour_holds_for_the_whole_hour(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    """Statnett has one figure an hour for Sweden until September 2025. Counted as a quarter it made the flow four times too small."""
    hourly = [row for row in statnett() if row["InAreaElspotId"][:2] != "SE" or row["MeasureDate"] % 3_600_000 == 0 or row["MeasureDate"] > 1000 * datetime(2026, 3, 1, tzinfo=UTC).timestamp()]
    with Fake({UPDATED: [hourly]}) as fake:
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        by = {link["id"]: link["m"][1] for link in energy._statnett(Web(), date(2026, 3, 8))["links"]}
    assert by["se"] == [400 * 24 * 28 / 1000, 0.0] and by["fi"] == [100 * 24 * 28 / 1000, 0.0]


def test_a_month_with_a_hole_in_it_has_no_sum(clock: Clock, monkeypatch: pytest.MonkeyPatch):
    gone = [1000 * datetime(2026, 2, day, tzinfo=UTC).timestamp() for day in (10, 12)]
    with Fake({UPDATED: [[row for row in statnett() if row["InAreaElspotId"] != "FI" or not gone[0] < row["MeasureDate"] < gone[1]]]}) as fake:
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        by = {link["id"]: link["m"][1] for link in energy._statnett(Web(), date(2026, 3, 8))["links"]}
    assert by["fi"] is None and by["de"] is not None


@pytest.mark.parametrize("said", [403, {"Message": "gone"}, [], statnett(3), b'[{"OutAreaElspotId":"NO2"'])
def test_an_answer_from_statnett_that_is_no_flow_is_not_used(clock: Clock, monkeypatch: pytest.MonkeyPatch, said: Any):
    with Fake({UPDATED: [said]}) as fake, pytest.raises(SourceError):
        monkeypatch.setattr(energy, "STATNETT_DATA", fake.address)
        energy._statnett(Web(), date(2026, 3, 8))


@pytest.mark.parametrize(("by", "named"), [(energy.ENERGY_CHARTS, "Fraunhofer ISE"), (energy.STATNETT, "Statnett"), (None, "Fraunhofer ISE")])  # None: a pack from before the layer said it
def test_only_the_source_that_gave_the_flow_is_named_as_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, by: list[str] | None, named: str):
    jobs(monkeypatch, cables=({"lag-kabel.json": {**({"by": by} if by else {}), "links": []}}, {}))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 0
    names = {source["publisher"] for source in json.loads((tmp_path / "a" / "unpacked" / "pack.json").read_text("utf-8"))["sources"]}
    assert names & {"Fraunhofer ISE", "Statnett"} == {named} and "NVE-RME" in names


def test_nothing_is_asked_when_the_time_is_out(clock: Clock):
    with Fake({"/a": [{"n": 1}]}) as fake, pytest.raises(SourceError, match="time for this source is out"):
        ask(fake, clock, seconds=0)
    assert fake.asked == []


def test_oil_series_stops_at_the_last_year_that_is_over():
    made = {str(year): [0, 0, 0, 0, year - 2000.0] for year in range(2020, 2027)}
    said = energy.oil_series(made, 2026)
    assert (said["y"], said["last"], said["v"][-1]) == (2020, 2025, 25.0)
    with pytest.raises(SourceError, match="without a figure"):
        energy.oil_series({k: v for k, v in made.items() if k != "2022"}, 2026)


def workbook(rows: list[list[Any]]) -> bytes:
    text = sorted({c for row in rows for c in row if isinstance(c, str)})
    cell = lambda c, r, v: "" if v is None else f'<c r="{chr(65 + c)}{r}" t="s"><v>{text.index(v)}</v></c>' if isinstance(v, str) else f'<c r="{chr(65 + c)}{r}"><v>{v}</v></c>'  # noqa: E731
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr("xl/workbook.xml", f'<workbook {main} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="A" r:id="r1"/></sheets></workbook>')
        book.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
        book.writestr("xl/sharedStrings.xml", f"<sst {main}>" + "".join(f"<si><t>{t}</t></si>" for t in text) + "</sst>")
        book.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData>" + "".join(f'<row r="{r}">' + "".join(cell(c, r, v) for c, v in enumerate(row)) + "</row>" for r, row in enumerate(rows, 1)) + "</sheetData></worksheet>")
    return out.getvalue()


HEAD = ["Kommune-nummer", "Barnehage", "SFO/AKS", "Egenandel praktisk bistand", "Egenandel langtidsopphold institusjon", "Formuesgrunnlag for eiendomsskatt"]


def test_what_a_kommune_has_told_ks_is_read_by_the_heading():
    how = [None, *["Påkoblingsmåte"] * 5]
    web = Answers({"Oversikt": workbook([HEAD, [None], how, [301.0, "Visma Flyt Barnehage", "IST", None, "KS Fiks", "noe annet"], ["1103", "Vigilo", None, None, None, None], ["Sum", "Vigilo"]])})
    said = {row["title"]: (row["kommuner"], row["for"]) for row in ks.systems(web)}
    assert said == {"Visma Flyt Barnehage": (["0301"], ["barnehage"]), "IST Barnehage": (["0301"], ["SFO"]), "Vigilo": (["1103"], ["barnehage"]), "Fiks skatte- og inntektsopplysninger": (["0301"], ["sykehjem"])}


def test_an_overview_with_other_columns_is_not_guessed_at():
    with pytest.raises(SourceError, match="other columns"):
        ks.systems(Answers({"Oversikt": workbook([["Kommune-nummer", "Skole"], [None], [None, "Påkoblingsmåte"]])}))


def test_a_description_that_is_cut_ends_with_a_whole_sentence():
    assert ks._whole_sentences("Fiks", "Fiks gir innsyn. Tjenesten er lag…") == "Fiks gir innsyn."
    assert ks._whole_sentences("Fiks", "En lang setning uten slutt…").endswith(" …")


def test_blocks_reads_each_feature_of_a_name():
    text = '<app:Bane gml:id="a"><app:x>1</app:x></app:Bane><app:Banen gml:id="b"></app:Banen><app:Bane gml:id="c"></app:Bane>'
    assert len(list(blocks(text.encode(), "Bane"))) == 2


# --- the pack

def jobs(monkeypatch: pytest.MonkeyPatch, **made: Any) -> None:
    def of(content: Any) -> Any:
        def run() -> Any:
            if isinstance(content, Exception):
                raise content
            return content
        return run
    monkeypatch.setattr(program, "jobs", lambda web, today: {name: of(content) for name, content in made.items()})


def test_every_source_brings_only_what_the_page_reads_and_together_they_bring_all():
    names = set(program.jobs(Web(), TODAY))
    assert names == set(program.SOURCES) and set(program.MARKS) <= names


def test_a_pack_is_made_and_read_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=({"oil.json": {"f": []}}, {}), groups=({}, {"kostra_groups": {"of": {}}}), ks=({}, {"ks": {"catalogue": []}}))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 0
    packed = (tmp_path / "a" / program.FILE).read_bytes()
    assert program.read("x", tmp_path / "b", TODAY, lambda address: packed) == 0
    pack = Pack(tmp_path / "b")
    assert pack.names == ["oil.json"] and set(pack.parts) == {"kostra_groups", "ks"} and pack.read_on == "2026-12-28"
    assert {source["publisher"] for source in pack.sources} == {"Sokkeldirektoratet", "SSB", "KS Digital"} and all(source["url"] and source["read_on"] for source in pack.sources)
    assert [(mark["review_status"], bool(mark["generated_by"])) for mark in pack.ai] == [("unreviewed", True)]


def test_a_source_that_fails_is_missing_the_first_time_and_kept_with_its_day_after_that(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=({"oil.json": {"f": [1]}}, {}), groups=SourceError("down"))
    assert program.make(tmp_path / "a", None, Web(), date(2026, 11, 28)) == 0
    before = tmp_path / "a" / "unpacked"
    assert [row["job"] for row in json.loads((before / "pack.json").read_text())["not_read"]] == ["groups"]
    jobs(monkeypatch, oil=SourceError("down"), groups=({}, {"kostra_groups": {}}))
    assert program.make(tmp_path / "b", before, Web(), TODAY) == 0
    said = json.loads((tmp_path / "b" / "unpacked" / "pack.json").read_text())
    assert said["jobs"]["oil"]["read_on"] == "2026-11-28" and {s["publisher"]: s["read_on"] for s in said["sources"]}["Sokkeldirektoratet"] == "2026-11-28"
    pack = Pack(tmp_path / "b" / "unpacked")
    assert said["read_on"] == "2026-12-28" and pack.read_on == "2026-11-28" and pack.file_days == {"oil.json": "2026-11-28"}  # no figure looks newer than it is
    assert program.make(tmp_path / "c", before, Web(), date(2027, 6, 1)) == 0  # then it is too old to be used again
    assert "oil" not in json.loads((tmp_path / "c" / "unpacked" / "pack.json").read_text())["jobs"]


def test_a_layer_that_names_somebody_is_not_in_the_public_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=({"lag-farm.json": [["Solvika", 1, 1, "Kari Hansen"]], "lag-wind.json": [["Solvika", 1, 1]]}, {}))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 0
    said = (tmp_path / "a" / "unpacked" / "pack.json").read_text("utf-8")
    assert sorted(p.name for p in (tmp_path / "a" / "unpacked").iterdir()) == ["lag-wind.json", "pack.json"] and "lag-farm.json named somebody" in said and "Hansen" not in said
    assert json.loads(said)["jobs"]["oil"]["files"] == ["lag-wind.json"]


def test_what_was_asked_is_not_in_the_public_pack_nor_the_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    jobs(monkeypatch, oil=SourceError("https://register.example/enheter?organisasjonsnummer=123456789%2C987654321 could not be read"), ks=({}, {"ks": {}}))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 0
    told = capsys.readouterr()
    assert "123456789" not in (tmp_path / "a" / "unpacked" / "pack.json").read_text("utf-8") + told.out + told.err and "register.example" in told.err


def test_nothing_is_written_when_no_source_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    jobs(monkeypatch, oil=SourceError("down"))
    assert program.make(tmp_path / "a", None, Web(), TODAY) == 1 and not (tmp_path / "a").exists()


def archive(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    return out.getvalue()


@pytest.mark.parametrize("files", [
    {"../out.json": b"{}"}, {"a/b.json": b"{}"}, {"script.js": b""}, {"oil.json": b"{}"},
    {"pack.json": json.dumps({"read_on": "2026-12-28", "checksums": {"oil.json": "0"}}).encode(), "oil.json": b"{}"},
])
def test_a_pack_that_is_not_what_it_should_be_is_not_unpacked(tmp_path: Path, files: dict[str, bytes]):
    assert program.read("x", tmp_path / "b", TODAY, lambda address: archive(files)) == 1
    assert not list(tmp_path.rglob("*.js*"))


def test_an_old_pack_and_one_that_is_not_made_yet_are_no_error_and_leave_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    jobs(monkeypatch, oil=({"oil.json": {}}, {}))
    program.make(tmp_path / "a", None, Web(), date(2026, 1, 1))
    packed = (tmp_path / "a" / program.FILE).read_bytes()
    assert program.read("x", tmp_path / "b", TODAY, lambda address: packed) == 0 and "TOO OLD" in capsys.readouterr().out and not list((tmp_path / "b").glob("*"))

    def gone(address: str) -> bytes:
        raise SourceError("gone") from HTTPError(address, 404, "Not Found", None, None)  # type: ignore[arg-type]
    assert program.read("x", tmp_path / "c", TODAY, gone) == 0 and "NO PACK YET" in capsys.readouterr().out


def test_the_export_adds_what_the_build_has(tmp_path: Path):
    (tmp_path / "pack").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "pack" / "pack.json").write_text("{}")
    (tmp_path / "pack" / "oil.json").write_text('{"f":[]}')
    (tmp_path / "pack" / "lag-ref.json").write_text('{"oil":{"y":2024,"v":[1,2],"last":2025},"farm":{"y":1976,"v":[]}}')
    (tmp_path / "data" / "state_budget.json").write_text('{"balance":[{"year":2027,"petroleum_income":603606900000}]}')
    (tmp_path / "data" / "simulator.json").write_text('{"base_year":2026,"oil":{"forecast":[3,4]}}')
    Pack(tmp_path / "pack").copy(Files(tmp_path / "t"), Source(tmp_path))
    assert json.loads((tmp_path / "t" / "oil.json").read_text()) == {"f": [], "money": {"2027": 603.6}}
    assert json.loads((tmp_path / "t" / "lag-ref.json").read_text())["oil"]["v"] == [1, 2, 3, 4]


def test_what_a_full_run_brings_is_what_the_page_lists():
    """The jobs name their files here, so that a new one is not forgotten in the list the page reads its words from."""
    brought = {"base.json", "krets-*.json", "bydel2.json", "oil.json", "life.json", "folk30.json", "qol.json", "losninger.json", *(f"lag-{name}.json" for name in ("kabel", "ref", "hydro", "wind", "grid", "zone", "farm", "area", "fish", "gear", "spawn", "dep", "min", "right", "skole", "bhg", "brann", "tilf"))}
    assert brought == set(FILES) and set(PARTS) == {"ages", "money_by_age", "administration", "bydeler", "kostra_groups", "earlier_names", "ks", "occupations"}


# --- the build script

def test_a_night_without_the_pack_still_publishes(tmp_path: Path):
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    part = script[script.index('step "the pack for /tvilling/ from the monthly job"'):script.index("# Has the new build quietly lost something")]
    run = 'set -euo pipefail\nstep() { :; }\n' + part + 'echo "ARGS" ${surfaces[@]+"${surfaces[@]}"}\n'
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": "false"}
    without = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert without.returncode == 0 and without.stdout.splitlines() == ["NO PACK FOR /tvilling/ in this build.", "ARGS"]
    (tmp_path / "tvilling-pack").mkdir()
    (tmp_path / "tvilling-pack" / "pack.json").write_text("{}", "utf-8")
    given = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0 and given.stdout.splitlines() == [f"ARGS --tvilling-pack {tmp_path}/tvilling-pack"]
    (export,) = [line for line in script.splitlines() if "-m ogl_publish export" in line]
    assert '${surfaces[@]+"${surfaces[@]}"}' in export


def test_the_workflow_reads_other_sites_without_a_token_that_can_write():
    flow = yaml.safe_load((ROOT / ".github/workflows/tvilling-pack.yml").read_text("utf-8"))
    make, keep = flow["jobs"]["make"], flow["jobs"]["keep"]
    assert flow["permissions"] == {"contents": "read"} and "permissions" not in make and "env" not in make and keep["permissions"] == {"contents": "write"}
    assert "default_branch" in make["if"] and keep["needs"] == "make" and not any("actions/checkout" in s.get("uses", "") for s in keep["steps"])
    assert all(re.search(r"@[0-9a-f]{40}$", s["uses"]) for s in make["steps"] + keep["steps"] if "uses" in s)
    assert keep["env"]["TAG"] == "tvilling-pack" and program.STORED.endswith(f"/tvilling-pack/{program.FILE}") and flow[True]["schedule"] == [{"cron": "11 1 * * *"}, {"cron": "41 3 3 * *"}]


def test_the_price_areas_say_which_months_and_what_is_lost_in_the_grid(monkeypatch):
    """What an area makes and uses leaves out what is lost in the grid. SSB has that for the whole country, and the file carries it beside the areas."""
    months, loss = ["2025M12"] + [f"2026M{m:02}" for m in range(1, 12)], 600_000
    asked = {"14093": lambda s: {(a, "ProdTotal", m): 2_000_000 for a in s["Prisomraade"] for m in months},
             "14092": lambda s: {(a, c, "ForbrukTotal", m): None if c == "2.1" else 1_500_000 for a in s["Prisomraade"] for c in s["Forbrukargruppe"] for m in months},
             "14091": lambda s: {(c, "Kraft", m): loss for c in s["Produk2"] for m in months}}
    web = Answers({})
    monkeypatch.setattr(web, "ssb", lambda table, **selection: asked[table](selection))
    square = {"attributes": {"budomr": "NO 1"}, "geometry": {"rings": [[[0, 0], [0, 90_000], [90_000, 90_000], [90_000, 0], [0, 0]]]}}
    said = statistics.power_areas(web, [square])
    assert (said["to"], said["loss"]) == ("2026-11", 7.2)
    assert said["area"][0][:3] == ["Sørøst-Norge", 24.0, 18.0] and said["area"][0][3][-1][1] is None
    asked["14091"] = lambda s: {("6", "Kraft", m): loss for m in ["2025M11", *months[:-1]]}
    with pytest.raises(SourceError, match="14091"):
        statistics.power_areas(web, [square])


def test_a_nightly_reading_takes_the_flows_anew_and_keeps_the_rest_as_it_stood(tmp_path: Path, monkeypatch):
    jobs(monkeypatch, cables=({"lag-kabel.json": {"by": energy.STATNETT, "links": [], "t": "old"}}, {}), oil=({"oil.json": {"f": []}}, {}), ks=SourceError("out"))
    assert program.make(tmp_path / "a", None, Web(), date(2026, 12, 3)) == 0
    before = tmp_path / "a" / "unpacked"
    jobs(monkeypatch, cables=({"lag-kabel.json": {"by": energy.STATNETT, "links": [], "t": "new"}}, {}), oil=AssertionError("asked"), ks=AssertionError("asked"))
    monkeypatch.setitem(program.SOURCES, "oil", [*program.SOURCES["oil"], program._source("SSB", "a table added since", "https://www.ssb.no/")])
    assert program.make(tmp_path / "b", before, Web(), date(2026, 12, 9), refresh=["cables"]) == 0
    after = tmp_path / "b" / "unpacked"
    pack = json.loads((after / "pack.json").read_text("utf-8"))
    assert {name: job["read_on"] for name, job in pack["jobs"].items()} == {"cables": "2026-12-09", "oil": "2026-12-03"} and pack["read_on"] == "2026-12-03"
    assert json.loads((after / "lag-kabel.json").read_bytes())["t"] == "new" and (after / "oil.json").read_bytes() == (before / "oil.json").read_bytes()
    assert {source["read_on"] for source in pack["sources"] if source["publisher"] == "Sokkeldirektoratet"} == {"2026-12-03"} and "a table added since" not in str(pack["sources"])
    assert [row["job"] for row in pack["not_read"]] == ["ks"], "what was missing is still said to be"
    assert program.make(tmp_path / "c", tmp_path / "none", Web(), TODAY, refresh=["cables"]) == 1 and not (tmp_path / "c").exists(), "a pack of the flows alone never takes the place of the whole"


def test_every_link_at_zero_at_once_is_a_source_that_is_out():
    seconds = [int(datetime(2025, 1, 1, tzinfo=UTC).timestamp()) + 900 * at for at in range(96 * 9)]
    flows = {link["id"]: [-1.0] * len(seconds) for link in energy.LINKS}
    for flow in flows.values():
        flow[-60:-52] = [0.0] * 8
        flow[-4:] = [0.0] * 4
    flows["nl"][-5] = 0.0  # one cable can stand still
    said = energy._layer(energy.STATNETT, seconds, flows, 2025)
    links = {link["id"]: link for link in said["links"]}
    assert datetime.fromisoformat(said["t"]).timestamp() == seconds[-5] and links["dk"]["now"] == 1000 and links["nl"]["now"] == 0
    assert links["dk"]["h"].count(None) == 2 and 0 not in links["dk"]["h"] and flows["dk"][-1] == 0.0


def test_the_newest_figures_are_the_newest_that_every_link_has():
    seconds = [int(datetime(2025, 1, 1, tzinfo=UTC).timestamp()) + 900 * at for at in range(96 * 9)]
    flows: dict[str, list[float | None]] = {link["id"]: [-1.0] * len(seconds) for link in energy.LINKS}
    flows["de"][-2:] = [None, None]
    said = energy._layer(energy.STATNETT, seconds, flows, 2025)
    assert datetime.fromisoformat(said["t"]).timestamp() == seconds[-3] and all(link["now"] == 1000 for link in said["links"])
    flows["de"][-60:] = [None] * 60  # away for most of a day: the others are not held back
    said = energy._layer(energy.STATNETT, seconds, flows, 2025)
    assert datetime.fromisoformat(said["t"]).timestamp() == seconds[-1] and [link["id"] for link in said["links"] if link["now"] is None] == ["de"]
