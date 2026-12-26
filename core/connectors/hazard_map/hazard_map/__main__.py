"""Command line entry.

    python -m hazard_map make --out FOLDER [--before FILE] [--cache FOLDER] [--minutes N]
    python -m hazard_map read --out FOLDER [--address URL]

**make** is run by the workflow ``hazard-map``, once a week. It asks NVE, Kartverket, Udir, Brønnøysundregistrene, DSB,
Avinor, Bane NOR and Statens vegvesen, and writes one file,
``hazard_map.jsonl.gz``: a first line about the whole, one line for each kommune, and last what NVE's coarse maps answered, which the
next run is given with ``--before`` so that an answer less than ``OLD_COARSE`` days old for the same points is not asked for again.

**read** is run by ``scripts/netlify_build.sh``: it fetches the file the workflow keeps, checks that it is whole and not more than ``OLD_DAYS``
days old, and asks no other site for anything.

Exit codes of make: 0 written; 1 a check failed; 2 a source could not be read. Nothing is written for 1 and 2, so the file from before stands.
Exit codes of read: 0 the file is there, or there is none yet or it is too old (it says so); 1 it could not be fetched or is not whole.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Collection, Mapping, Sequence

from . import __version__, base, geo, infrastructure, registers, web, zones

STORED = "https://github.com/yazzamanz/opengovernancelab/releases/download/hazard-map/hazard_map.jsonl.gz"
FILE = "hazard_map.jsonl.gz"
OLD_DAYS = 35
OLD_COARSE = 60
COARSE_LEAST = 60  # minutes the coarse maps get, however long the rest took
MARGIN = 400.0
DRAWN = 8.0  # metres: how much a zone's line may be moved where it is drawn
HAZARDS = ("flood", "surge", "slide", "clay")
STATES = ("in", "beyond", "near", "coarse", "open", "unknown", "clear")
KINDS = ("school", "nursing_home", "hospital", "fire_station", "police", "town_hall", "airport")
LEAST = {"school": 2800, "nursing_home": 650, "hospital": 60, "fire_station": 550, "police": 150, "town_hall": 300, "airport": 38}  # fewer than this, and a source has not answered in full
LEAST_KM = {"rail": 3500, "road": 8000}
SOURCES = [
    {"id": "nve-flomsoner", "publisher": "NVE", "title": "Flomsoner", "url": "https://kartkatalog.geonorge.no/metadata/flomsoner/e95008fc-0945-4d66-8bc9-e50ab3f50401", "licence": "NLOD"},
    {"id": "nve-skred", "publisher": "NVE", "title": "Faresonekart for skred i bratt terreng", "url": "https://kartkatalog.geonorge.no/metadata/faresonekart-for-skred-i-bratt-terreng/d4a61153-3a21-4593-900c-1587b5b1c42d", "licence": "NLOD"},
    {"id": "nve-kvikkleire", "publisher": "NVE", "title": "Kvikkleire", "url": "https://kartkatalog.geonorge.no/metadata/kvikkleire/a29b905c-6aaa-4283-ae2c-d167624c08a8", "licence": "NLOD"},
    {"id": "nve-aktsomhet", "publisher": "NVE", "title": "Aktsomhetskart for flom, snøskred, steinsprang, jordskred og kvikkleire", "url": "https://www.nve.no/naturfare/utredning-av-naturfare/om-kart-og-kartlegging-av-naturfare/", "licence": "NLOD"},
    {"id": "kartverket-stormflo", "publisher": "Kartverket", "title": "Stormflo og havnivå", "url": "https://kartkatalog.geonorge.no/metadata/stormflo-og-havnivaa/fbb95c67-623f-430a-9fa5-9cfcea8366b3", "licence": "NLOD"},
    {"id": "kartverket-bygg", "publisher": "Kartverket", "title": "Matrikkelen, bygningspunkt", "url": "https://kartkatalog.geonorge.no/metadata/matrikkelen-bygningspunkt/24d7e9d1-87f6-45a0-b38e-3447f8d7f9a1", "licence": "CC BY 4.0"},
    {"id": "kartverket-n250", "publisher": "Kartverket", "title": "N250 Kartdata (bakgrunnskartet)", "url": "https://kartkatalog.geonorge.no/metadata/n250-kartdata/442cae64-b447-478d-b384-545bc1d9ab48", "licence": "CC BY 4.0"},
    {"id": "udir-nsr", "publisher": "Utdanningsdirektoratet", "title": "Nasjonalt skoleregister", "url": "https://nsr.udir.no/", "licence": None},
    {"id": "brreg", "publisher": "Brønnøysundregistrene", "title": "Enhetsregisteret, sykehjemstjenester", "url": "https://data.brreg.no/enhetsregisteret/oppslag/underenheter?naeringskode=87.102", "licence": "NLOD"},
    {"id": "brreg-sykehus", "publisher": "Brønnøysundregistrene", "title": "Enhetsregisteret, somatiske sykehus", "url": "https://data.brreg.no/enhetsregisteret/oppslag/underenheter?naeringskode=86.101", "licence": "NLOD"},
    {"id": "brreg-politi", "publisher": "Brønnøysundregistrene", "title": "Enhetsregisteret, politi", "url": "https://data.brreg.no/enhetsregisteret/oppslag/underenheter?naeringskode=84.240", "licence": "NLOD"},
    {"id": "brreg-kommuner", "publisher": "Brønnøysundregistrene", "title": "Enhetsregisteret, kommuner", "url": "https://data.brreg.no/enhetsregisteret/oppslag/enheter?organisasjonsform=KOMM", "licence": "NLOD"},
    {"id": "dsb-brannstasjoner", "publisher": "DSB", "title": "Brannstasjoner", "url": "https://kartkatalog.geonorge.no/metadata/brannstasjoner/0ccce81d-a72e-46ca-8bd9-57b362376485", "licence": "NLOD"},
    {"id": "avinor-lufthavn", "publisher": "Avinor", "title": "Lufthavn-punkt Avinor", "url": "https://kartkatalog.geonorge.no/metadata/lufthavn-punkt-avinor/22485273-dc0c-4484-a8be-357105d65689", "licence": None},
    {"id": "banenor-banenettverk", "publisher": "Bane NOR", "title": "Jernbane, banenettverk", "url": "https://kartkatalog.geonorge.no/metadata/jernbane-banenettverk/c3da3591-cded-4584-a4b1-bc61b7d1f4f2", "licence": "NLOD"},
    {"id": "vegvesen-nvdb", "publisher": "Statens vegvesen", "title": "Nasjonal vegdatabank, europaveier og riksveier", "url": "https://dataut.vegvesen.no/dataset/nasjonal-vegdatabank", "licence": "NLOD"},
    {"id": "nve-nettanlegg", "publisher": "NVE", "title": "Nettanlegg utbygd (bare antallet for hele landet)", "url": "https://kartkatalog.geonorge.no/metadata/nettanlegg-utbygd/9f71a24b-9997-409f-8e42-ce6f0c62e073", "licence": "NLOD"},
    {"id": "dsb-kritiske-funksjoner", "publisher": "DSB", "title": "Samfunnets kritiske funksjoner (2016)", "url": "https://www.dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/kiks-2_januar.pdf", "licence": None},
]


def judge_all(places: Sequence[dict[str, Any]], judge: zones.Judge, before: Mapping[str, Any], today: str, minutes: float, query: zones.Query = zones.ask,
              clock: Callable[[], float] = time.monotonic, say: Callable[[str], None] = lambda _: None, surge_missing: Collection[str] = ()) -> dict[str, Any]:
    """Set ``hazards`` on every place, and give back what the coarse maps have answered, with the day of each answer.

    ``surge_missing``: the counties whose storm surge could not be read. A place there is never said to be outside.
    """
    until = clock() + minutes * 60
    answers: dict[str, Any] = {}
    jobs = []
    for p in places:
        p["hazards"] = {}
        for hazard in HAZARDS:
            found, open_ = judge.zoned(hazard, p["kind"], p["points"])
            if hazard == "surge" and found["state"] != "in" and p["kommune"][:2] in surge_missing:
                found = {"state": "unknown"}
            p["hazards"][hazard] = found
            for name, at in (zones.COARSE.get(hazard, {}).items() if open_ else ()):
                key, points = f"{p['id']}/{name}", [[round(x), round(y)] for x, y in sorted(open_)]
                old = before.get(key)
                if old and old["points"] == points and (date.fromisoformat(today) - date.fromisoformat(old["on"])).days < OLD_COARSE:
                    answers[key] = old
                else:
                    jobs.append((key, at, points, old))
    # New ones first, then those asked longest ago: when the time is up, an old answer for the same points still stands.
    jobs.sort(key=lambda j: (j[3] is not None, (j[3] or {}).get("on", ""), j[0]))

    def one(job: Any) -> tuple[str, Any]:
        key, at, points, old = job
        said = zones.in_coarse(at, points, query) if clock() < until else None
        if said is not None:
            return key, {"in": said, "on": today, "points": points}
        return key, old if old and old["points"] == points else None
    with ThreadPoolExecutor(4) as pool:
        say(f"coarse maps: {len(jobs)} questions to ask, {len(answers)} answers kept from before")
        for n, (key, answer) in enumerate(pool.map(one, jobs), 1):
            if answer:
                answers[key] = answer
            if n % 2000 == 0:
                say(f"coarse maps: {n} of {len(jobs)} questions asked")
    for p in places:
        for hazard, maps in zones.COARSE.items():
            if p["hazards"][hazard]["state"] == "open":
                p["hazards"][hazard] = zones.with_coarse(p["hazards"][hazard], {name: (answers.get(f"{p['id']}/{name}") or {}).get("in") for name in maps})
    return answers


def tally(places: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """How many of each kind of place are in each state, for each hazard, how many are in a zone of any kind (and the pupils of
    those schools, as Udir has them), and how many stand where a coarse map says there can be danger and nobody has surveyed the place in full."""
    out: dict[str, Any] = {}
    for kind in KINDS:
        own = [p for p in places if p["kind"] == kind]
        inside = [p for p in own if any(h["state"] == "in" for h in p["hazards"].values())]
        out[kind] = {"all": len(own), "in_any": len(inside), "pupils_in": sum(p.get("pupils") or 0 for p in inside),
                     "not_surveyed": sum(any(h["state"] == "coarse" for h in p["hazards"].values()) for p in own),
                     "look_into": sum(not any(h["state"] == "in" for h in p["hazards"].values()) and any(h["state"] in ("near", "coarse", "beyond") for h in p["hazards"].values()) for p in own),
                     **{hazard: {state: n for state in STATES if (n := sum(p["hazards"][hazard]["state"] == state for p in own))} for hazard in HAZARDS}}
    return out


def whole_lines(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The rows of each railway line and road, added up over the kommuner it goes through."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        whole = out.setdefault((row["kind"], row["name"]), {"kind": row["kind"], "name": row["name"]})
        for key, value in row.items():
            if key not in ("kind", "name", "kommune"):
                whole[key] = whole.get(key, 0) + value
    return [out[key] for key in sorted(out)]


def assemble(whole: Mapping[str, Any], places: Sequence[Mapping[str, Any]], nve: Mapping[str, Any], surge: Mapping[str, Any], meta: Mapping[str, Any], lost: Sequence[Mapping[str, Any]] = (),
             network: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """The lines of the file: the whole country, and each kommune. ``network`` is what ``read_network`` gives: the railway and the main roads."""
    network = network or {"rows": [], "exposed": [], "rail": [], "power": None}
    drawn = zones.display({"flood": [*nve["flood"]["20"], *nve["flood"]["200"], *nve["flood"]["200k"]], "flood_rare": [*nve["flood"]["1000"], *nve["flood"]["1000k"]],
                           "slide": [r for rows in nve["slide"].values() for r in rows], "clay": nve["clay"], "surge": [r for rows in surge.values() for r in rows]}, DRAWN)
    mapped = zones.display({"flood": nve["flood_mapped"], "slide": nve["slide_mapped"]}, 25.0)
    of: dict[str, list[Mapping[str, Any]]] = {}
    for p in places:
        of.setdefault(p["kommune"], []).append(p)
    rows_of: dict[str, list[dict[str, Any]]] = {}
    for row in network["rows"]:
        rows_of.setdefault(row["kommune"], []).append({k: v for k, v in row.items() if k != "kommune"})
    exposed_of: dict[str, list[Any]] = {}
    for code, kind, hazard, line in network["exposed"]:
        exposed_of.setdefault(code, []).append((kind, hazard, line))
    lines = []
    for code, entry in sorted(whole["kommuner"].items()):
        own = of.get(code, [])
        box = geo.box_of([*entry["rings"], *[p["points"] for p in own]])
        box = (float(int(box[0] - MARGIN)), float(int(box[1] - MARGIN)), float(int(box[2] + MARGIN)), float(int(box[3] + MARGIN)))
        origin = (box[0], box[1])

        def cut(rows: Sequence[tuple[geo.Box, Any]]) -> list[list[list[int]]]:
            return [[geo.flat(r, origin) for r in rings] for at, rings in rows if geo.meet(at, box)]
        lines.append({"code": code, "name": entry["name"], "size": [round(box[2] - box[0]), round(box[3] - box[1])], "origin": [int(box[0]), int(box[1])], "outline": [geo.flat(r, origin) for r in entry["rings"]],
                      "base": {**base.of_kommune(whole, box), "rail": [geo.flat(line, origin) for at, line in network["rail"] if geo.meet(at, box)]},
                      "network": rows_of.get(code, []), "exposed": [[kind, hazard, geo.flat(line, origin)] for kind, hazard, line in exposed_of.get(code, [])], "zones": {name: cut(rows) for name, rows in drawn.items()}, "mapped": {name: cut(rows) for name, rows in mapped.items()},
                      "places": [{"id": p["id"], "kind": p["kind"], "name": p["name"], "others": p["others"], "pupils": p.get("pupils"), "from_building": p["from_building"], "at": [[round(x - box[0]), round(y - box[1])] for x, y in sorted(p["points"])],
                                  "hazards": p["hazards"]} for p in sorted(own, key=lambda p: (p["kind"], p["name"], p["id"]))], "tally": tally(own), "lost": [{"kind": p["kind"], "name": p["name"]} for p in lost if p["kommune"] == code],
                      "surge_missing": [gap for gap in meta.get("surge_missing", ()) if gap["county"] == code[:2]]})
    country = {**meta, "without_place": {kind: sum(p["kind"] == kind for p in lost) for kind in KINDS}, "tally": tally(places), "kommuner": [{"code": line["code"], "name": line["name"], "at": [line["origin"][0] + line["size"][0] // 2, line["origin"][1] + line["size"][1] // 2], "tally": line["tally"],
               "network_in": {kind: sum(row["any"] for row in line["network"] if row["kind"] == kind) for kind in infrastructure.LINES}} for line in lines],
               "network": whole_lines(network["rows"]), "power": network["power"],
               "exposed": [[hazard, geo.flat(geo.simplify(line, 60.0), (0, 0))] for _, _, hazard, line in network["exposed"] if len(line) > 1 and math.dist(line[0], line[-1]) > 200],
               "in_zone": [[round(p["points"][0][0]), round(p["points"][0][1]), p["kind"], p["kommune"], [h for h in HAZARDS if p["hazards"][h]["state"] == "in"]] for p in places if any(h["state"] == "in" for h in p["hazards"].values())],
               "outline": [geo.flat(r, (0, 0)) for entry in whole["kommuner"].values() for ring in entry["rings"] if (r := geo.simple_ring(ring, 1500.0)) and geo.area_of(r) > 2e7]}
    return [country, *lines]


def checks(lines: Sequence[Mapping[str, Any]], before: Mapping[str, Any] | None) -> list[str]:
    """What must hold before the file is kept. ``before`` is the first line of the file from last time."""
    country, kommuner = lines[0], lines[1:]
    wrong = []
    if len(kommuner) != 357:
        wrong.append(f"{len(kommuner)} kommuner, not 357")
    for kind, least in LEAST.items():
        if country["tally"][kind]["all"] < least:
            wrong.append(f"only {country['tally'][kind]['all']} of {kind}")
    if country["tally"]["school"]["in_any"] == 0 or any(not country["tally"]["school"][h].get("in") for h in HAZARDS if h != "surge" or not country.get("surge_missing")):
        wrong.append("a hazard with no school in any zone: the zones were not read")
    for kind, least_km in LEAST_KM.items():
        if (km := sum(row["metres"] for row in country["network"] if row["kind"] == kind) / 1000) < least_km:
            wrong.append(f"only {km:.0f} km of {kind}")
    if not country["power"] or country["power"]["all"] < 1000:
        wrong.append("the transformer stations were not read")
    everyone = sum(country["tally"][k]["all"] for k in KINDS)
    silent = sum(country["tally"][k][h].get("unknown", 0) for k in KINDS for h in zones.COARSE)
    if silent > everyone * 0.1:
        wrong.append(f"the coarse maps did not answer {silent} times")
    if len({p["id"] for line in kommuner for p in line["places"]}) != everyone:
        wrong.append("a place is in no kommune on the map, or in two")
    if before:
        for kind in (k for k in KINDS if k in before["tally"]):  # a file from before a kind was added has nothing to say of it
            for name in ("all", "in_any"):
                now, had = country["tally"][kind][name], before["tally"][kind][name]
                if now < had * 0.8 and had - now > 3:  # of the kinds there are few of, one or two can go without anything being wrong
                    wrong.append(f"{kind} {name}: {now}, and {had} last time")
    return wrong


def read_network(whole: Mapping[str, Any], nve: Mapping[str, Any], cache: Path | None) -> dict[str, Any]:
    where = infrastructure.Kommuner(whole)
    rail, roads = infrastructure.railway(where, cache=cache), infrastructure.main_roads(cache=cache)
    rows, exposed = infrastructure.held([*rail, *roads], nve, where)
    thin = base.joined([(None, "rail", row["line"]) for row in rail])
    return {"rows": rows, "exposed": exposed, "rail": [(at, line) for at, _, line in thin], "power": infrastructure.power_stations(nve, cache=cache)}


def pack(lines: Sequence[Mapping[str, Any]], answers: Mapping[str, Any]) -> bytes:
    body = "".join(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n" for line in [*lines, {"coarse": answers}])
    return gzip.compress(body.encode("utf-8"), 9, mtime=0)


def unpack(packed: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The lines about the country and each kommune, and the coarse answers. ValueError when the file is not whole or is something else."""
    try:
        lines = [json.loads(line) for line in gzip.decompress(packed).decode("utf-8").splitlines()]
        date.fromisoformat(lines[0]["read_on"])
        if len(lines[0]["kommuner"]) != len(lines) - 2 or any("places" not in line for line in lines[1:-1]):
            raise ValueError("it does not have one line for each kommune")
        return lines[:-1], lines[-1]["coarse"]
    except (OSError, EOFError, zlib.error, KeyError, IndexError, TypeError, UnicodeDecodeError) as error:
        raise ValueError(f"{type(error).__name__}: {error}") from error


def make(out: Path, before: Path | None, cache: Path | None, minutes: float, today: str) -> int:
    def say(words: str) -> None:
        print(f"[{time.strftime('%H:%M:%S')}] {words}", file=sys.stderr, flush=True)
    started = time.monotonic()
    first, answers = (None, {})
    if before and before.is_file():
        lines, answers = unpack(before.read_bytes())
        first = lines[0]
    schools, lost_schools = web.again(registers.schools)
    say(f"{len(schools)} schools, {len(lost_schools)} without a place")
    homes, lost_homes = web.again(registers.nursing_homes)
    say(f"{len(homes)} nursing homes, {len(lost_homes)} addresses not found")
    whole = base.read(cache)
    where = infrastructure.Kommuner(whole)
    halls, lost_halls = web.again(infrastructure.town_halls)
    hospitals, lost_hospitals = web.again(infrastructure.hospitals)
    police, lost_police = web.again(infrastructure.police_stations)
    fire, airports = infrastructure.fire_stations(where, cache=cache), infrastructure.airports(where, cache=cache)
    say(f"{len(hospitals)} hospitals, {len(fire)} fire stations, {len(police)} police stations, {len(halls)} town halls, {len(airports)} airports; {len(lost_halls) + len(lost_hospitals) + len(lost_police)} addresses not found")
    stock = registers.buildings([t for lists in registers.TYPES.values() for types in lists for t in types], cache=cache)
    places = [*schools, *homes, *hospitals, *fire, *police, *halls, *airports]
    alone = registers.give_buildings(places, stock)
    say(f"{len(stock)} buildings, {alone} of them near no school or nursing home in the registers; {len(whole['kommuner'])} kommuner")
    nve = zones.read_nve(cache=cache)
    surge, surge_missing = zones.read_surge([p for place in places for p in place["points"]], web.again(base.county_names), today)
    say(f"zones read; {sum(map(len, surge.values()))} storm surge areas hold a building")
    for gap in surge_missing:
        say(f"STORM SURGE NOT READ for {gap['name']}: {gap['reason']}")
    network = read_network(whole, nve, cache)
    say(f"railway and roads: {len(network['exposed'])} stretches in a zone")
    # Last, since it is the only step that can stop half way: what is not asked today is asked next week.
    known = judge_all(places, zones.Judge(nve, surge), answers, today, max(COARSE_LEAST, minutes - (time.monotonic() - started) / 60), say=say, surge_missing={gap["county"] for gap in surge_missing})
    meta = {"read_on": today, "made_by": f"hazard_map {__version__}", "sources": SOURCES, "near_metres": zones.NEAR, "reach_metres": registers.REACH, "drawn_metres": DRAWN,
            "buildings_alone": alone, "surge_missing": surge_missing}
    lines = assemble(whole, places, nve, surge, meta, [*lost_schools, *lost_homes, *lost_hospitals, *lost_police, *lost_halls], network)
    if wrong := checks(lines, first):
        print("error: " + "; ".join(wrong) + ". Nothing is written.", file=sys.stderr)
        return 1
    packed = pack(lines, known)
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).write_bytes(packed)
    print(json.dumps({"read_on": today, "bytes": len(packed), "tally": lines[0]["tally"]}, indent=2))
    return 0


def read(address: str, out: Path, today: str, fetch: Callable[[str], bytes] | None = None) -> int:
    out.mkdir(parents=True, exist_ok=True)
    (out / FILE).unlink(missing_ok=True)  # nothing from an earlier build is taken for this one
    try:
        packed = fetch(address) if fetch else web.fetch(address)
        lines, _ = unpack(packed)
    except (web.SourceError, ValueError) as error:
        if isinstance(error, web.SourceError) and isinstance(error.__cause__, urllib.error.HTTPError) and error.__cause__.code == 404:
            print(f"NO HAZARD MAP YET at {address}: the site goes out without it. The workflow hazard-map writes it.")
            return 0
        print(f"error: the stored hazard map could not be read: {error}", file=sys.stderr)
        return 1
    age = (date.fromisoformat(today) - date.fromisoformat(lines[0]["read_on"])).days
    if age > OLD_DAYS:
        print(f"TOO OLD: the hazard map is {age} days old and is left out. The workflow hazard-map has not run as it should.")
        return 0
    (out / FILE).write_bytes(packed)
    print(f"hazard map: {len(lines) - 1} kommuner, read {age} days ago")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hazard_map", description=(__doc__ or "").split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    maker = commands.add_parser("make", help="ask every source and write the file")
    maker.add_argument("--out", type=Path, required=True)
    maker.add_argument("--before", type=Path, help="the file from last time; one that is not there is none")
    maker.add_argument("--cache", type=Path, help="keep the large answers here, for work on the program")
    maker.add_argument("--minutes", type=float, default=90, help="ask the coarse maps nothing new this long after the start; they always get an hour")
    reader = commands.add_parser("read", help="fetch the stored file for a build")
    reader.add_argument("--out", type=Path, required=True)
    reader.add_argument("--address", default=STORED)
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date().isoformat()
    if args.command == "read":
        return read(args.address, args.out, today)
    try:
        return make(args.out, args.before, args.cache, args.minutes, today)
    except (web.SourceError, ValueError) as error:
        print(f"error: {error}. Nothing is written.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
