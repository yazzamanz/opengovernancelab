"""The connector hazard_map: schools and nursing homes held against the zones for flood, landslide, quick clay and storm surge.

Two mistakes would be dangerous and are held here: that a place nobody has mapped is told as safe, and that a source which
did not answer is told as an answer.
"""

from __future__ import annotations

import functools
import gzip
import html
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path

from urllib.parse import quote

import pytest
import yaml

from hazard_map import geo, infrastructure, registers, web, zones
from hazard_map.__main__ import FILE, HAZARDS, STORED, assemble, checks, judge_all, pack, read, tally, unpack
from ogl_publish.export import ExportError, _hazard_files, _Writer, export
from ogl_publish.store import load
from test_kommune_brief import with_briefs
from test_persona_workbenches import alternatives
from test_portal_layout import CHROME, Quiet

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(web, "WAITS", (0.0, 0.0))   # a source that fails in a test is not waited for


def square(x: float, y: float, side: float) -> list:
    return [[(x, y), (x + side, y), (x + side, y + side), (x, y + side), (x, y)]]


NVE = {
    "flood": {"20": [(square(0, 0, 100), {})], "200": [(square(0, 0, 200), {})], "200k": [(square(0, 0, 210), {})], "1000": [(square(0, 0, 400), {})], "1000k": [(square(0, 0, 410), {})]},
    "flood_mapped": [(square(-1000, -1000, 3000), {"levels": {"20", "200", "200k", "1000", "1000k"}, "url": "https://example.no/flom.pdf", "name": "Prøveelva"}), (square(5000, 0, 1000), {"levels": {"20"}, "url": None, "name": "Bekken"})],
    "slide": {"100": [], "1000": [], "5000": [(square(0, 1500, 100), {})]}, "slide_mapped": [(square(-1000, -1000, 3000), {"levels": {"100", "1000", "5000"}, "url": None})],
    "clay": [(square(600, 600, 100), {"level": "Høy", "url": None})], "clay_safe": [(square(800, 800, 100), {"url": None})],
}
SURGE = {"200": [(square(0, 0, 50), {})], "200k": [], "1000": [], "1000k": []}


def place(id: str, *points: tuple[float, float], kind: str = "school", kommune: str = "4032") -> dict:
    return {"id": id, "kind": kind, "name": id, "kommune": kommune, "place": points[0], "points": list(points), "others": 0, "pupils": 10 if kind == "school" else None, "from_building": True}


def judged(*places: dict, coarse=lambda address, fields: {"count": 0}) -> tuple[list[dict], dict]:
    return list(places), judge_all(places, zones.Judge(NVE, SURGE), {}, "2026-12-26", 1, coarse)


def test_a_place_is_in_the_zone_its_yardstick_asks_about_and_the_most_frequent_event_is_named():
    (school, home, inner), _ = judged(place("skole", (300, 300)), place("hjem", (300, 300), kind="nursing_home"), place("flere", (10, 10), (150, 150), (350, 350)))
    assert school["hazards"]["flood"] == {"state": "beyond", "level": "1000", "points": 1, "url": "https://example.no/flom.pdf"}   # a new school must stand a 200 year flood
    assert home["hazards"]["flood"]["state"] == "in" and home["hazards"]["flood"]["level"] == "1000"   # and a new nursing home one of 1000 years
    assert (inner["hazards"]["flood"]["level"], inner["hazards"]["flood"]["points"], inner["hazards"]["surge"]["state"]) == ("20", 2, "in")


def test_a_place_just_outside_is_near_and_says_how_far():
    (p,), _ = judged(place("nær", (440, 100), kind="nursing_home"))
    assert p["hazards"]["flood"]["state"] == "near" and p["hazards"]["flood"]["metres"] == 30


def test_only_a_place_mapped_for_as_rare_an_event_as_asked_is_clear():
    (mapped, half, never), asked = judged(place("kartlagt", (1000, 1000)), place("halvt", (5500, 500)), place("aldri", (90000, 90000)))
    assert mapped["hazards"]["flood"]["state"] == mapped["hazards"]["slide"]["state"] == "clear"
    assert half["hazards"]["flood"] == {"state": "open", "partly": True} and never["hazards"]["flood"]["state"] == never["hazards"]["slide"]["state"] == "open"
    assert "kartlagt/flom" not in asked and asked["aldri/flom"]["in"] is False   # what is mapped is not asked for in the coarse maps


def test_quick_clay_is_never_ruled_out_but_where_nve_has_found_it_safe():
    (zone, safe, other), _ = judged(place("sone", (650, 650)), place("trygg", (850, 850)), place("annet", (1000, 1000)))
    assert [p["hazards"]["clay"]["state"] for p in (zone, safe, other)] == ["in", "clear", "open"] and zone["hazards"]["clay"]["level"] == "Høy"


def test_the_coarse_maps_say_look_into_and_a_map_that_did_not_answer_is_never_a_no():
    def answer(address: str, fields: dict) -> dict:
        if "SnoskredAktsomhet" in address:
            return {"count": 2}
        if "Flomaktsomhet" in address:
            raise web.SourceError("down")
        return {"count": 0}
    (p,), kept = judged(place("aldri", (90000, 90000)), coarse=answer)
    assert p["hazards"]["slide"] == {"state": "coarse", "maps": ["snoskred"]} and p["hazards"]["flood"]["state"] == "unknown" and "aldri/flom" not in kept


def test_an_old_answer_is_used_for_the_same_points_only_and_stands_when_the_time_is_up():
    asked = []

    def answer(address: str, fields: dict) -> dict:
        asked.append(address)
        return {"count": 1}
    old = {"p/flom": {"in": False, "on": "2026-12-20", "points": [[90000, 90000]]}, "p/kvikkleire": {"in": True, "on": "2026-12-20", "points": [[1, 1]]}, "p/snoskred": {"in": True, "on": "2026-01-01", "points": [[90000, 90000]]}}
    p = place("p", (90000, 90000))
    known = judge_all([p], zones.Judge(NVE, SURGE), old, "2026-12-26", 1, answer)
    assert not any("Flomaktsomhet" in a for a in asked) and any("Kvikkleireskred" in a for a in asked) and any("Snoskred" in a for a in asked) and known["p/flom"]["on"] == "2026-12-20"
    known = judge_all([p], zones.Judge(NVE, SURGE), old, "2026-12-26", 0, answer)
    assert known["p/snoskred"]["on"] == "2026-01-01" and "p/kvikkleire" not in known and p["hazards"]["clay"]["state"] == "unknown"


def test_a_layer_that_comes_back_with_fewer_areas_than_it_has_is_an_error():
    with pytest.raises(web.SourceError, match="has 2 areas and 1 came"):
        zones.layer("Flomsoner2", 17, "objectid", lambda address, fields: {"count": 2} if fields.get("returnCountOnly") else {"features": [{"attributes": {}, "geometry": {"rings": []}}]})


def test_the_place_is_worked_out_as_kartverket_does_it():
    # What https://ws.geonorge.no/transformering/v1/transformer answered for this place in Bergen on 26 December 2026.
    assert registers.utm33(60.39299, 5.32415) == pytest.approx((-31977.5369, 6734371.7982), abs=0.001)


def test_an_address_with_two_numbers_or_only_lettered_entrances_is_found():
    asked = []

    def get(address: str) -> dict:
        asked.append(address)
        return {"adresser": [{"representasjonspunkt": {"lat": 60.0, "lon": 15.0}}] if "adressenavn" in address or "Hoveveien%202&" in address else []}
    assert registers.at_address(get, "Schweigaards gate 34", "0301")[0] == pytest.approx(500000) and len(asked) == 2
    assert registers.at_address(get, "Hoveveien 2-4", "1108") and registers.at_address(get, None, "0301") is None


def test_a_kitchen_a_laundry_and_an_office_are_not_nursing_homes():
    names = ["SOLBAKKEN SYKEHJEM", "BYEN KOMMUNE SENTRALKJØKKEN", "BYEN KOMMUNE VASKERI", "BYEN KOMMUNE TJENESTEKONTORET", "OMSORG AS ADMINISTRASJON", "STABÆKTUNET SYKEHJEM"]
    units = [{"organisasjonsnummer": str(i), "navn": n, "naeringskode1": {"kode": registers.NURSING_CODE}, "beliggenhetsadresse": {"kommunenummer": "4032"}} for i, n in enumerate(names)]
    homes, lost = registers.nursing_homes(lambda url: {"_embedded": {"underenheter": units}, "page": {"totalPages": 1}})
    assert not homes and [p["name"] for p in lost] == ["Solbakken sykehjem", "Stabæktunet sykehjem"]


def test_buildings_go_to_the_nearest_place_of_their_kind_and_without_one_the_address_is_used_and_said():
    a, b, home = ({**place(name, at, kind=kind), "place": at} for name, at, kind in (("a", (0.0, 0.0), "school"), ("b", (400.0, 0.0), "school"), ("hjem", (0.0, 0.0), "nursing_home")))
    left = registers.give_buildings([a, b, home], [{"type": "613", "place": (100.0, 0.0)}, {"type": "619", "place": (90.0, 0.0)}, {"type": "613", "place": (5000.0, 0.0)}])
    assert a["points"] == [(100.0, 0.0)] and a["from_building"] and b["points"] == [(400.0, 0.0)] and not b["from_building"] and not home["from_building"] and left == 1


def file_of(places: list[dict], network: dict | None = None) -> list[dict]:
    whole = {"kommuner": {"4032": {"name": "Fyresdal", "rings": square(-2000, -2000, 9000)}}, "sea": [], "lakes": [], "built": [], "roads": [], "names": [(10.0, 10.0, 1, "Prøvebygda")]}
    return assemble(whole, places, NVE, SURGE, {"read_on": "2026-12-26", "sources": [], "near_metres": 50}, [{"kind": "nursing_home", "name": "Hjemmet uten adresse", "kommune": "4032"}], network)


def test_the_file_counts_each_place_once_and_can_be_read_again():
    places, answers = judged(place("a", (10, 10)), place("b", (1000, 1000)), place("c", (300, 300), kind="nursing_home"))
    lines = file_of(places)
    t = lines[0]["tally"]
    assert (t["school"]["all"], t["school"]["in_any"], t["school"]["pupils_in"], t["nursing_home"]["in_any"]) == (2, 1, 10, 1)
    assert all(sum(t[k][h].values()) == t[k]["all"] for k in t for h in HAZARDS) and tally(places) == t
    assert unpack(pack(lines, answers)) == (json.loads(json.dumps(lines)), answers)
    first = lines[1]["zones"]["flood"][0][0]   # the first point and the steps from it give the ring back
    assert first[0] + lines[1]["origin"][0] in (0, 100, 200, 210) and len(first) % 2 == 0
    with pytest.raises(ValueError):
        unpack(gzip.compress(b'{"read_on": "2026-12-26"}\n'))


def test_a_run_that_lost_a_source_is_not_kept():
    places, _ = judged(place("a", (90000, 90000)))
    said = "; ".join(checks(file_of(places), {"tally": {k: {"all": 5000, "in_any": 100} for k in ("school", "nursing_home")}}))
    assert "1 kommuner, not 357" in said and "the zones were not read" in said and "school all: 1, and 5000 last time" in said


def test_a_build_leaves_out_what_is_missing_or_too_old_and_stops_on_a_broken_file(tmp_path: Path, capsys):
    lines, answers = file_of(judged(place("a", (10, 10)))[0]), {}
    packed = pack(lines, answers)
    assert read("https://example.no/x", tmp_path, "2026-12-30", lambda a: packed) == 0 and (tmp_path / FILE).read_bytes() == packed
    assert read("https://example.no/x", tmp_path, "2027-03-01", lambda a: packed) == 0 and not (tmp_path / FILE).exists() and "TOO OLD" in capsys.readouterr().out
    assert read("https://example.no/x", tmp_path, "2026-12-30", lambda a: packed[:50]) == 1

    def missing(address: str) -> bytes:
        raise web.SourceError("no") from urllib.error.HTTPError(address, 404, "Not Found", None, None)
    assert read("https://example.no/x", tmp_path, "2026-12-30", missing) == 0 and "NO HAZARD MAP YET" in capsys.readouterr().out


def test_the_export_writes_a_file_for_the_country_and_one_for_each_kommune(tmp_path: Path):
    lines = file_of(judged(place("a", (10, 10)))[0])
    (tmp_path / FILE).write_bytes(pack(lines, {"secret of the connector": 1}))
    _hazard_files(tmp_path / FILE, _Writer(tmp_path / "dist"))
    country, one = (json.loads((tmp_path / "dist/data" / name).read_text("utf-8")) for name in ("farekart.json", "farekart/4032.json"))
    assert country["kommuner"][0]["name"] == one["name"] == "Fyresdal" and one["read_on"] == country["read_on"] == "2026-12-26" and "coarse" not in country
    assert sorted(p.name for p in (tmp_path / "dist/data").rglob("*.json")) == ["4032.json", "farekart.json"]
    (tmp_path / FILE).write_bytes(pack(lines[:1], {}))
    with pytest.raises(ExportError):
        _hazard_files(tmp_path / FILE, _Writer(tmp_path / "other"))


# ---- critical infrastructure (issue #820) ----

LAND = {"kommuner": {"4032": {"name": "Fyresdal", "rings": square(-2000, -2000, 9000)}}}


def line(kind: str, name: str, *points: tuple[float, float], medium: str | None = None) -> dict:
    return {"kind": kind, "name": name, "kommune": "4032" if kind == "road" else None, "medium": medium, "line": list(points)}


def network_of(*lines: dict) -> dict:
    rows, exposed = infrastructure.held(lines, NVE, infrastructure.Kommuner(LAND))
    return {"rows": rows, "exposed": exposed, "rail": [(geo.box_of([row["line"]]), row["line"]) for row in lines if row["kind"] == "rail"], "power": {"all": 7, "flood": 2, "slide": 0, "clay": 1, "in_any": 3}}


def test_the_metres_of_a_line_in_a_zone_are_counted_without_the_tunnels_and_what_is_not_mapped_is_known():
    made = network_of(line("rail", "Prøvebanen", (-500, 100), (1500, 100)), line("rail", "Prøvebanen", (1500, 100), (1600, 100), medium="U"), line("road", "E1", (3000, 3000), (4000, 3000)))
    rail, road = made["rows"]
    assert (rail["kommune"], rail["metres"], rail["tunnel"], rail["flood"], rail["any"]) == ("4032", 2100, 100, 210, 210)   # the 200 year flood with the climate of 2100, and not the one of 1000 years
    assert rail["flood_mapped"] == 2000 and road["flood_mapped"] == 0 and road["any"] == 0
    ((code, kind, hazard, drawn),) = made["exposed"]
    assert (code, kind, hazard) == ("4032", "rail", "flood") and drawn[0][0] == pytest.approx(0, abs=10) and drawn[-1][0] == pytest.approx(210, abs=10)


def test_quick_answers_for_many_places_in_a_box_are_the_same_as_the_slow_ones():
    rings = [square(0, 0, 100)[0], square(20, 20, 30)[0], [(150, 0), (300, 80), (160, 190)]]
    box = (10.0, 10.0, 250.0, 120.0)
    sides = geo.facing(rings, box)
    assert all(geo.crossed((x, y), sides) == geo.inside((x, y), rings) for x in range(10, 251, 7) for y in range(10, 121, 7))


def test_nothing_about_one_transformer_station_leaves_the_connector(tmp_path: Path):
    at = "".join(f'<wfs:member><app:EL_Transformatorstasjon xmlns:app="x"><app:navn>HEMMELIG {i}</app:navn><gml:pos>{x} {x}</gml:pos></app:EL_Transformatorstasjon></wfs:member>' for i, x in enumerate((50, 650, 3000)))
    body = f'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2">{at}</wfs:FeatureCollection>'.encode()
    counts = infrastructure.power_stations(NVE, lambda address, timeout: body)
    assert counts == {"all": 3, "flood": 1, "slide": 0, "clay": 1, "in_any": 2}
    lines = file_of([], {**network_of(), "power": counts})
    assert lines[0]["power"] == counts and "power" not in lines[1] and "HEMMELIG" not in json.dumps(lines)


def test_nobody_who_is_registered_under_their_own_name_is_taken_for_a_hospital_or_the_police():
    names = ["KARI OG OLA NORDMANN", "BYEN SYKEHUS HF SOMATIKK", "BYEN SYKEHUS HF ADMINISTRASJON", "OSLO UNIVERSITETSSYKEHUS HF FORSKNINGSVEIEN", "SYKEHUSINNKJØP HF BYEN", "BYEN POLITISTASJON", "POLITIETS FELLESTJENESTER BYEN POLITISTASJON", "NAMSFOGDEN I BYEN"]

    def get(url: str) -> dict:
        code = "86.101" if "86.101" in url else "84.240"
        return {"_embedded": {"underenheter": [{"organisasjonsnummer": str(i), "navn": n, "naeringskode1": {"kode": code}, "beliggenhetsadresse": {"kommunenummer": "4032"}} for i, n in enumerate(names)]}, "page": {"totalPages": 1}}
    assert [p["name"] for p in infrastructure.hospitals(get)[1]] == ["Byen sykehus HF"] and [p["name"] for p in infrastructure.police_stations(get)[1]] == ["Byen politistasjon"]


def test_a_piece_of_railway_belongs_to_its_line():
    assert [infrastructure.rail_name(n) for n in ("Rørosbanen spor mot Solørbanen", "Østfoldbanen vestre linje spor mot østre linje", "Flåmsbana", "Oslo S mot Follobanen", None)] == ["Rørosbanen", "Østfoldbanen vestre linje", "Flåmsbana", "Spor ved Oslo S og Alnabru", "Andre spor"]


def surge_file(*areas: tuple[str, str, float], end: str = "</gml:FeatureCollection>") -> bytes:
    """A file as Kartverket makes them: level, id and how far east the area goes."""
    return ("<gml:FeatureCollection>" + "".join(f'\n<gml:featureMember>\n<app:{layer} gml:id="id{name}">\n<app:lokalId>{name}</app:lokalId><gml:posList srsDimension="2">0 -1 {side} -1 {side} 1 0 1 0 -1</gml:posList></app:{layer}>\n</gml:featureMember>'
                                                      for layer, name, side in areas) + "\n" + end).encode()


def test_only_the_storm_surge_areas_that_hold_a_place_are_kept_and_the_levels_not_used_are_passed_over():
    now, later = zones.SURGE_LAYERS["200"], zones.SURGE_LAYERS["1000k"]
    whole = surge_file((now, "a", 2), (now, "b", 0.2), ("Stormflo20År_KlimaÅrNå", "c", 9), (later, "d", 5), ("Dekningsområde", "e", 9))

    class Drip(io.BytesIO):   # what comes from the zip file is cut anywhere, also in the middle of a mark
        def read(self, size: int = -1) -> bytes:
            return super().read(7)
    for stream in (io.BytesIO(whole), Drip(whole)):
        found = zones.surge_in(stream, [(1.0, 0.0), (4.0, 0.0), (30.0, 0.0)])
        assert {level: list(rows) for level, rows in found.items()} == {"200": ["a"], "200k": [], "1000": [], "1000k": ["d"]}
        assert found["200"]["a"] == [[(0.0, -1.0), (2.0, -1.0), (2.0, 1.0), (0.0, 1.0), (0.0, -1.0)]]


def test_a_storm_surge_file_that_is_cut_short_or_made_in_another_way_is_an_error():
    layer = zones.SURGE_LAYERS["200"]
    for broken in (surge_file((layer, "a", 2), end=""), b"<html></html>", surge_file((layer, "a", 2)).replace(b"lokalId", b"id"), surge_file((layer, "a", 2)).replace(b"posList", b"pos")):
        with pytest.raises(web.SourceError):
            zones.surge_in(io.BytesIO(broken), [(1.0, 0.0)])


def read_counties(read, counties=("31", "32"), waited=None):
    return zones.read_surge([(0.0, 0.0)], {code: f"Fylke {code}" for code in counties}, "2026-12-26", read, ThreadPoolExecutor, (waited if waited is not None else []).append)


def test_an_area_in_two_counties_keeps_both_parts_and_a_layer_that_is_gone_makes_storm_surge_unknown_everywhere():
    part = {level: {"a": [square(0, 0, 5)[0]]} for level in zones.SURGE_LAYERS}
    found, missing = read_counties(lambda job: part)
    assert all(len(rows) == 2 for rows in found.values()) and missing == []
    found, missing = read_counties(lambda job: {**part, "200k": {}})
    assert not any(found.values()) and [m["county"] for m in missing] == ["31", "32"] and "200k" in missing[0]["reason"]


def test_a_county_that_cannot_be_read_is_tried_again_and_then_named_and_the_others_are_kept():
    part, asked, waited = {level: {"a": [square(0, 0, 5)[0]]} for level in zones.SURGE_LAYERS}, [], []

    def read(job):
        asked.append(job[0])
        if job[0] == "46" or (job[0] == "32" and asked.count("32") == 1):
            raise zipfile.BadZipFile("cut short") if job[0] == "46" else web.SourceError("Connection refused")
        return part
    found, missing = read_counties(read, ("31", "32", "46"), waited)
    assert sorted(asked) == ["31", "32", "32", "46", "46"] and waited == [0, 60]
    assert all(len(rows) == 2 for rows in found.values())
    assert missing == [{"county": "46", "name": "Fylke 46", "reason": "BadZipFile: cut short", "on": "2026-12-26"}]


def test_a_place_in_a_county_whose_storm_surge_was_not_read_is_unknown_and_never_clear():
    here, other, hit = place("Skolen", (3000, 3000), kommune="4601"), place("Skolen i et annet fylke", (3000, 3000)), place("Skolen i sonen", (10, 10), kommune="4601")
    judge_all([here, other, hit], zones.Judge(NVE, SURGE), {}, "2026-12-26", 1, lambda *_: {"count": 0}, surge_missing={"46"})
    assert [p["hazards"]["surge"]["state"] for p in (here, other, hit)] == ["unknown", "clear", "in"]
    assert here["hazards"]["flood"]["state"] == other["hazards"]["flood"]["state"] != "unknown"


def test_a_run_without_storm_surge_for_a_county_is_kept_and_one_without_any_zones_is_not():
    lines = file_of(judged(place("Skolen", (3000, 3000)))[0])
    said = "a hazard with no school in any zone"
    lines[0]["tally"]["school"] = {**lines[0]["tally"]["school"], "in_any": 1, "flood": {"in": 1}, "slide": {"in": 1}, "clay": {"in": 1}, "surge": {"unknown": 1}}
    assert any(said in w for w in checks(lines, None))
    lines[0]["surge_missing"] = [{"county": "40", "name": "Telemark", "reason": "x", "on": "2026-12-26"}]
    assert not any(said in w or "coarse maps" in w for w in checks(lines, None))


def test_a_source_that_is_down_for_some_minutes_does_not_stop_the_run():
    waited, answers = [], [web.SourceError("504 Gateway Timeout"), web.SourceError("504 Gateway Timeout"), b"<airports/>"]

    def get() -> bytes:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    assert web.kept(None, "airports.gml", get) == b"<airports/>"
    answers[:] = [web.SourceError("504 Gateway Timeout"), b"<airports/>"]
    assert web.again(get, waited.append) == b"<airports/>" and len(waited) == 1
    answers[:] = [web.SourceError("gone")] * 4
    with pytest.raises(web.SourceError, match="gone"):   # and one that stays away does
        web.again(get)
    assert len(answers) == 1


def test_an_answer_that_breaks_off_half_way_is_asked_for_again(monkeypatch):
    class Answer(io.BytesIO):
        def read(self, *_):
            body = parts.pop(0)
            if body is None:
                raise http.client.IncompleteRead(b"half")
            return body
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda request, timeout: Answer())
    waited, parts = [], [None, b"whole"]
    assert web.fetch("https://example.org/roads", sleep=waited.append) == b"whole" and len(waited) == 1
    parts[:] = [None] * web.TRIES
    with pytest.raises(web.SourceError, match="IncompleteRead"):
        web.fetch("https://example.org/roads", sleep=waited.append)


def test_a_large_file_that_breaks_off_is_fetched_again(tmp_path: Path, monkeypatch):
    class Answer(io.BytesIO):
        headers = {"Content-Length": "10"}
    answers = [Answer(b"12345"), Answer(b"1234567890")]
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_, **__: answers.pop(0))
    web.save("https://example.org/file", tmp_path / "file", sleep=lambda _: None)
    assert (tmp_path / "file").read_bytes() == b"1234567890" and not answers


def test_what_must_work_in_a_crisis_is_held_against_the_rarer_flood_and_a_town_hall_is_an_office():
    (fire, hall), _ = judged(place("brann", (300, 300), kind="fire_station"), place("rådhus", (300, 300), kind="town_hall"))
    assert (fire["hazards"]["flood"]["state"], hall["hazards"]["flood"]["state"]) == ("in", "beyond")


POWER_LAW = re.search(r'const POWER_LAW = \["([^"]+)", "([^"]+)"\]', (ROOT / "site/portal/src/hazardmap.js").read_text("utf-8")).groups()


def test_a_ring_is_thinned_and_cut_without_losing_what_is_inside():
    ring = square(0, 0, 100)[0]
    assert geo.inside((50, 50), [ring]) and not geo.inside((150, 50), [ring])
    assert geo.area_of(geo.clip_ring(ring, (50.0, 0.0, 200.0, 200.0))) == pytest.approx(5000)


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to draw the page")
def test_the_page_never_tells_a_place_nobody_has_mapped_as_safe_and_says_so_when_there_is_no_map(tmp_path: Path):
    lines = file_of(judged(place("Skolen i sonen", (10, 10)), place("Skolen ingen har kartlagt", (3000, 3000)), place("Prøve brannstasjon", (20, 20), kind="fire_station"))[0], network_of(line("rail", "Prøvebanen", (-500, 100), (1500, 100)), line("road", "E1", (3000, 3000), (4000, 3000))))
    (tmp_path / FILE).write_bytes(pack(lines, {}))
    export(load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal", hazard_map=tmp_path / FILE)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def shown(address: str) -> str:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tempfile.mkdtemp(dir=tmp_path)}", "--virtual-time-budget=20000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/#{address}"], capture_output=True, text=True, timeout=60)
        main = done.stdout[done.stdout.index('id="view"'):]
        return main[:main.index("</main>")]

    def words(address: str) -> str:
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", shown(address))))
    try:
        one, country = words("farekart/4032"), words("farekart")
        kept = {name: (tmp_path / "dist/data" / name).read_text("utf-8") for name in ("farekart.json", "farekart/4032.json")}
        for name, text in kept.items():   # Telemark's storm surge could not be read
            gap = {**json.loads(text), "surge_missing": [{"county": "40", "name": "Telemark", "reason": "BadZipFile", "on": "2026-12-26"}]}
            for p in gap.get("places", []):
                p["hazards"]["surge"] = {"state": "unknown"}
            (tmp_path / "dist/data" / name).write_text(json.dumps(gap), "utf-8")
        gap_one, gap_country = words("farekart/4032"), words("farekart")
        for name, text in kept.items():
            (tmp_path / "dist/data" / name).write_text(text, "utf-8")
        page = tmp_path / "dist/index.html"
        page.write_text(page.read_text("utf-8").replace(POWER_LAW[0], "section:2001-01-01-1:paragraf-1").replace(POWER_LAW[1], "Loven skal sikre prøving."), "utf-8")
        with_law = shown("farekart")
        for name in ("farekart.json", "farekart/4032.json"):   # the file from the last run before the infrastructure was read
            kept = json.loads((tmp_path / "dist/data" / name).read_text("utf-8"))
            (tmp_path / "dist/data" / name).write_text(json.dumps({k: v for k, v in kept.items() if k not in ("network", "exposed", "power")}), "utf-8")
        old, old_country = words("farekart/4032"), words("farekart")
        for name in ("farekart.json", "farekart/4032.json"):
            (tmp_path / "dist/data" / name).unlink()
        without = words("farekart")
    finally:
        server.shutdown()
        server.server_close()
    assert "1 skole i Fyresdal ligger i en faresone for flom og stormflo." in one and "«Ikke kartlagt» betyr ikke trygt." in one and "«I sone» er ikke et bevis på fare." in one
    assert "Vi fant ingen fare på kartene (1)" in one and "Det betyr ikke at stedet er trygt." in one and "Ikke kartlagt nøye for flom og skred" in one
    assert "1 av 2 er ikke kartlagt nøye for både flom og skred, så vi vet ikke om det er trygt." in one
    assert one.count("Forslag fra KI") >= 2 and "Ikke validert" in one and "Taler for" in one and "Taler mot" in one
    assert "1 skole og 0 sykehjem i Norge ligger i en faresone." in country and "«Ikke kartlagt» betyr ikke trygt." in country
    assert "Mangler på kartet" in one and "Hjemmet uten adresse (sykehjem)" in one and "1 skoler og sykehjem og 0 politistasjoner, rådhus og sykehus er ikke med" in country
    assert "Viktig infrastruktur: 1 brannstasjon og 0,2 km jernbane ligger i en kartlagt faresone." in one and "Vei og jernbane i faresoner" in one and "tallene er et minstemål" in one
    assert "Kraftforsyning 3 av 7 transformatorstasjoner Vi sier ikke hvilke eller hvor." in country and "Elektroniske kommunikasjonsnett og -tjenester Vises ikke." in country and "Hva de nasjonale risikoanalysene sier Dette er DSBs egne ord." in country
    assert "Grunnen er energiloven § 9-3." in country and POWER_LAW[1] not in country   # a section the build does not have is neither linked nor quoted
    assert 'href="#section/section%3A2001-01-01-1%3Aparagraf-1"' in with_law and "sier: «Loven skal sikre prøving.»" in html.unescape(with_law)
    said = with_law[with_law.index("Hva de nasjonale risikoanalysene sier"):].split("</section>")[0]
    assert said.count("<blockquote") == 5 == len(re.findall(r'href="https://[^"]*dsb\.no/[^"]*\.pdf#page=\d+"', said)) and re.sub(r"<blockquote.*?</blockquote>|<h3>.*?</h3>|<[^>]+>", "", said) == "Hva de nasjonale risikoanalysene sierDette er DSBs egne ord."
    assert "1 skole i Fyresdal ligger i en faresone" in old and "Viktig infrastruktur" not in old + old_country and "1 skole og 0 sykehjem i Norge" in old_country
    assert gap_one.count("Stormflo kunne ikke leses for Telemark (26.12.2026).") == 2 and gap_country.count("Stormflo kunne ikke leses for Telemark (26.12.2026).") == 2   # in the summary, and next to the layer
    assert gap_one.count("Stormflo: ikke kjent") == 3 and "Stormflo kunne ikke leses" not in one + country and "Stormflo: ikke kjent" not in one
    assert "Farekartet er ikke med på siden akkurat nå." in without and "ligger i en faresone" not in without


@pytest.mark.skipif(CHROME is None and not os.environ.get("CI"), reason="Chrome or Chromium is needed to copy the note")
def test_the_short_note_of_the_hazard_map_says_what_stands_on_the_page(tmp_path: Path):
    """Issue #1098: the note held only the names of AI's two blocks."""
    lines = file_of(judged(place("Skolen i sonen", (10, 10)))[0], network_of(line("rail", "Prøvebanen", (-500, 100), (1500, 100))))
    (tmp_path / FILE).write_bytes(pack(lines, {}))
    export(load(with_briefs(tmp_path, *alternatives()).write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", ROOT / "site" / "portal", hazard_map=tmp_path / FILE)
    shutil.copy(ROOT / "tests" / "portal_short_note_run.html", tmp_path / "dist" / "run.html")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        pages = quote(json.dumps({"one": "farekart/4032", "country": "farekart"}))
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={tmp_path / 'profile'}", "--virtual-time-budget=90000",
                               "--dump-dom", f"http://127.0.0.1:{server.server_port}/run.html#{pages}"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    out = json.loads(html.unescape(re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S).group(1)))
    assert "error" not in out, out["error"]
    one, country = out["one"]["short"], out["country"]["short"]
    assert "1 skole i Fyresdal ligger i en faresone" in one and "«Ikke kartlagt» betyr ikke trygt." in one and "Dette må kommunen ta stilling til:" in one
    assert "1 skole og 0 sykehjem i Norge ligger i en faresone." in country and "Dette må hver kommune ta stilling til:" in country
    assert "Vis på kartet" not in one and "Vis steder i sone for" not in country   # the map and its choices are not text


def test_a_night_without_the_hazard_map_still_publishes(tmp_path: Path):
    script = (ROOT / "scripts/netlify_build.sh").read_text("utf-8")
    part = script[script.index('step "the hazard map from the weekly job"'):script.index("# What the new surfaces at /tvilling/ show")]
    run = 'set -euo pipefail\nstep() { :; }\n' + part + 'echo "ARGS" ${hazards[@]+"${hazards[@]}"}\n'
    env = {"PATH": os.environ["PATH"], "WORK": str(tmp_path), "PYTHON": "false"}
    without = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert without.returncode == 0 and without.stdout.splitlines() == ["NO HAZARD MAP in this build.", "ARGS"]
    (tmp_path / "hazard-map").mkdir()
    (tmp_path / "hazard-map" / FILE).write_bytes(b"x")
    given = subprocess.run(["bash", "-c", run], env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0 and given.stdout.splitlines() == [f"ARGS --hazard-map {tmp_path}/hazard-map/{FILE}"]


def test_the_workflow_reads_other_sites_without_a_token_that_can_write():
    flow = yaml.safe_load((ROOT / ".github/workflows/hazard-map.yml").read_text("utf-8"))
    assert flow["permissions"] == {"contents": "read"} and "permissions" not in flow["jobs"]["make"] and flow["jobs"]["keep"]["permissions"] == {"contents": "write"}
    assert "default_branch" in flow["jobs"]["make"]["if"] and flow["jobs"]["keep"]["needs"] == "make" and not any("actions/checkout" in s.get("uses", "") for s in flow["jobs"]["keep"]["steps"])
    steps = flow["jobs"]["make"]["steps"] + flow["jobs"]["keep"]["steps"]
    assert all(re.search(r"@[0-9a-f]{40}$", s["uses"]) for s in steps if "uses" in s) and f"/hazard-map/{FILE}" in STORED
