"""Command line entry.

    python -m tvilling_pack make --out FOLDER [--before FOLDER] [--cache FOLDER] [--only NAME ...]
    python -m tvilling_pack read --out FOLDER [--address URL]

**make** asks every source and writes ``tvilling_pack.tar.gz``: ``pack.json`` and the page's own files, as ``ogl_publish.tvilling.pack`` reads them. A source that
cannot be read, or whose answer fails a check, stops nothing: what it gave last time is used again, with the day it was read, when it is at most ``OLD_DAYS`` days
old. Otherwise what it brings is not in the pack, and the page says that it is missing. ``pack.json`` names every source with its day.

**read** is what a build does: it fetches the pack that was made last, checks that it is whole and unpacks it, and asks no other site for anything.

Exit codes of make: 0 written; 1 not one source could be read, or a file is wrong; nothing is written. Exit codes of read: 0 the pack is there, or there is none yet or it
is too old (it says so); 1 it could not be fetched or is not whole.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
import time
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

from hazard_map import web as asked
from ogl_publish.tvilling.common import MAX_FILE_BYTES, TvillingError
from ogl_publish.tvilling.named import names_somebody
from ogl_publish.tvilling.pack import Pack

from . import __version__, energy, ks, land, life, nature, places, solutions, statistics
from .web import SourceError, Web, without_question

FILE = "tvilling_pack.tar.gz"
STORED = f"https://github.com/yazzamanz/opengovernancelab/releases/download/tvilling-pack/{FILE}"
OLD_DAYS = 95
NAME = re.compile(r"[a-z0-9-]+\.json")
AI = {"generated_by": [{"model": "Claude Opus", "version": "5.6"}], "written_on": "2026-12-28", "review_status": "unreviewed"}
MARKS = {"ks": {"file": "win.json", "part": "ks, sys", "from": "KS Digital", **AI}, "cables": {"file": "lag-kabel.json", "part": "links", "from": "NVE-RME og Store norske leksikon", **AI},
         "life": {"file": "life.json", "part": "neg", "from": "SSB", **AI, "written_on": "2026-12-29"}}  # which event of the page SSB's words belong to; the figures are SSB's

FLOW = {"Fraunhofer ISE": energy.ENERGY_CHARTS, "Statnett": energy.STATNETT}  # one of them gave the flow, and only that one is named as read

Made = tuple[dict[str, Any], dict[str, Any]]  # the page's files by name, and the parts of pack.json


def _source(publisher: str, title: str, url: str, licence: str | None = None) -> dict[str, Any]:
    return {"publisher": publisher, "title": title, "url": url, "licence": licence}


def _ssb(*tables: str) -> list[dict[str, Any]]:
    return [_source("SSB", f"Tabell {t}", statistics.STATBANK + t, "CC BY 4.0") for t in tables]


GEONORGE = "https://nedlasting.geonorge.no/geonorge/"
SOURCES: dict[str, list[dict[str, Any]]] = {
    "ages": [*_ssb("07459", "14746")], "money": _ssb("10942"), "administration": _ssb("12362"), "occupations": _ssb("11418", "09174"),
    "groups": [_source("SSB", "Standard for gruppering av kommuner etter folkemengde og økonomiske rammebetingelser", "https://www.ssb.no/klass/klassifikasjoner/112", "CC BY 4.0")],
    "names": [_source("SSB", "Standard for kommuneinndeling", "https://www.ssb.no/klass/klassifikasjoner/131", "CC BY 4.0")],
    "kretser": [_source("Kartverket", "Statistiske enheter grunnkretser", GEONORGE + "Basisdata/", "CC BY 4.0"), *_ssb("04362", "10826", "05854")],
    "base": [_source("Kartverket", "N1000 Kartdata", GEONORGE + "Basisdata/N1000Kartdata/", "CC BY 4.0"), _source("Natural Earth", "Land i 1:10 millioner (world-atlas 2.0.2)", "https://www.naturalearthdata.com/", "Public domain")],
    "places": [_source("Utdanningsdirektoratet", "Grunnskoler, videregående skoler og barnehager", GEONORGE + "Befolkning/"), _source("Brønnøysundregistrene", "Enhetsregisteret", places.REGISTER), _source("DSB", "Brannstasjoner og offentlige tilfluktsrom", GEONORGE + "Samfunnssikkerhet/")],
    "nve": [_source("NVE", "Vannkraft, vindkraft og nettanlegg", nature.NVE, "NLOD")],
    "series": [*_ssb("08307", "14489", "07326"), _source("Sokkeldirektoratet", "Produksjon på norsk sokkel", "https://factpages.sodir.no/", "NLOD")],
    "areas": [*_ssb("14091", "14092", "14093"), _source("NVE", "Nettområder", f"{nature.NVE}/Nettomraader/MapServer", "NLOD")],
    "fish": [_source("Fiskeridirektoratet", "Akvakultur og kystnære fiskeridata", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil", "NLOD")],
    "gear": [_source("Fiskeridirektoratet og BarentsWatch", "Faststående redskap", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil", "NLOD")],
    "rights": [_source("Direktoratet for mineralforvaltning", "Bergrettigheter", GEONORGE + "Geologi/Bergrettigheter/", "NLOD")],
    "minerals": [_source("NGU", "Mineralressurser; industrimineral, naturstein og metaller", nature.DATASET, "NLOD")],
    "oil": [_source("Sokkeldirektoratet", "Faktasider og faktakart", "https://factpages.sodir.no/", "NLOD")],
    "cables": [_source("Fraunhofer ISE", "Energy-Charts, målt flyt over grensene", "https://www.energy-charts.info/", "CC BY 4.0"), _source("Statnett", "Fysisk flyt over grensene", energy.STATNETT[1]), *[_source(s[0].split(",")[0], s[0], s[1]) for s in (energy.NVE_2025, energy.NVE_2021, energy.SNL)]],
    "life": [*_ssb(*life.TABLES), _source("SSB", "Negative livshendelser: hvem rammes mest?", life.ARTICLE, "CC BY 4.0")],
    "ks": [_source("KS Digital", "Tjenestene, og oversikt over avtaler og påkobling", ks.START)],
    "solutions": [_source("Digitaliseringsdirektoratet", "Altinns ressursregister", solutions.API), _source("Digitaliseringsdirektoratet", "Fellesløsninger", solutions.COMMON), _source("Brønnøysundregistrene", "Enhetsregisteret", solutions.ENHET_API)],
}


def jobs(web: Web, today: date) -> dict[str, Callable[[], Made]]:
    """Each source and what it brings. A job may read what another has fetched, through the same ``web``."""
    year = today.year
    lags = lambda content: ({f"lag-{name}.json": rows for name, rows in content.items()}, {})  # noqa: E731
    once: dict[str, Any] = {}

    def ages() -> dict[str, Any]:
        if "ages" not in once:
            once["ages"] = statistics.ages(web, year)
        return once["ages"]

    def kretser() -> Made:
        areas = land.kretser(web, year)
        bydeler, income = statistics.bydeler(web, land.bydel_shapes(areas, statistics.bydel_of_krets(web, year)), year)
        return {**{f"krets-{county}.json": kommuner for county, kommuner in land.krets_files(web, areas, year).items()}, "bydel2.json": income}, {"bydeler": bydeler}

    codes = lambda: list(ages()["kommuner"])  # noqa: E731
    return {
        "ages": lambda: ({}, {"ages": ages()}), "money": lambda: ({}, {"money_by_age": statistics.money_by_age(web)}), "administration": lambda: ({}, {"administration": statistics.administration(web, codes())}),
        "occupations": lambda: ({}, {"occupations": statistics.occupations(web)}),
        "groups": lambda: ({}, {"kostra_groups": statistics.kostra_groups(web, year)}), "names": lambda: ({}, {"earlier_names": statistics.earlier_names(web, codes(), year)}), "kretser": kretser,
        "base": lambda: ({"base.json": land.base(web, {code: sum(years[0]) for code, years in ages()["kommuner"].items()})}, {}),
        "places": lambda: lags(places.layers(web)), "nve": lambda: lags(nature.nve(web)), "series": lambda: ({"lag-ref.json": {"oil": energy.oil_series(energy.oil(web)["tot"], year), **statistics.electricity(web)}}, {}),
        "areas": lambda: lags({"zone": statistics.power_areas(web, web.features(f"{nature.NVE}/Nettomraader/MapServer/0", thin=800))}), "fish": lambda: lags(nature.fish(web)), "gear": lambda: lags({"gear": nature.gear(web)}),
        "rights": lambda: lags({"right": nature.mineral_rights(web)}), "minerals": lambda: lags(nature.minerals(web)),
        "oil": lambda: ({"oil.json": energy.oil(web)}, {}), "cables": lambda: lags({"kabel": energy.cables(web, today)}), "life": lambda: (life.journey(web), {}), "ks": lambda: ({}, {"ks": ks.both(web, today.isoformat())}), "solutions": lambda: ({"losninger.json": solutions.both(web)}, {}),
    }


def say(words: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {words}", file=sys.stderr, flush=True)


READ_SECONDS = 20.0  # a build waits this long for the next bytes of the pack, four times at most, and goes out without it then


def _compact(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _from_before(name: str, before: Path | None, today: date) -> tuple[Made, str, dict[str, str]] | None:
    """What a source gave last time, the day, and the editions it named, when it is not too old."""
    if before is None or not (before / "pack.json").is_file():
        return None
    old = json.loads((before / "pack.json").read_text("utf-8"))
    job = old.get("jobs", {}).get(name)
    if not job or (today - date.fromisoformat(job["read_on"])).days > OLD_DAYS:
        return None
    return ({file: json.loads((before / file).read_bytes()) for file in job["files"]}, {part: old["parts"][part] for part in job["parts"]}), job["read_on"], job.get("editions", {})


def make(out: Path, before: Path | None, web: Web, today: date, only: list[str] | None = None, refresh: list[str] | None = None) -> int:
    """``refresh`` reads these sources alone, and takes the rest as they stand in ``before``, each with the day it was read."""
    files: dict[str, bytes] = {}
    pack: dict[str, Any] = {"made_by": f"tvilling_pack {__version__}", "read_on": today.isoformat(), "jobs": {}, "sources": [], "parts": {}, "ai": [], "not_read": []}
    old: dict[str, Any] = {}
    if refresh:
        if before is None or not (before / "pack.json").is_file():
            print("error: there is no pack from before to put the new figures in. Nothing is written.", file=sys.stderr)
            return 1
        old = json.loads((before / "pack.json").read_text("utf-8"))
        pack["read_on"] = old["read_on"]  # the day of the whole reading
    for name, job in jobs(web, today).items():
        if only and name not in only:
            continue
        stands = bool(refresh) and name not in refresh
        if stands and name not in old["jobs"]:
            pack["not_read"] += [row for row in old["not_read"] if row["job"] == name]
            continue
        began, day = time.monotonic(), today.isoformat()
        web.editions.clear()
        try:
            if stands:
                if (kept := _from_before(name, before, today)) is None:
                    raise SourceError(f"what was read is more than {OLD_DAYS} days old")
                made, day, editions = kept
                pack["not_read"] += [row for row in old["not_read"] if row["job"] in (name, f"{name}, first source")]
            else:
                made = job()
                editions = dict(web.editions)
        except (SourceError, ValueError, KeyError, StopIteration, OSError) as error:  # an answer with another shape is a source that could not be read
            why = f"{type(error).__name__}: {without_question(str(error))[:500]}"
            say(f"{name} NOT READ: {why}")
            pack["not_read"].append({"job": name, "why": why})
            if (kept := _from_before(name, before, today)) is None:
                continue
            made, day, editions = kept
            say(f"{name}: what was read on {day} is used again")
        pack["not_read"] += [{"job": f"{name}, first source", "why": without_question(note)[:300]} for note in web.notes]
        web.notes.clear()
        content, parts = made
        for file in [file for file, value in content.items() if file.startswith("lag-") and names_somebody(f"tvilling/{file}", value)]:  # the pack is public too, and not only the page
            say(f"{file} LEFT OUT: it names somebody")
            pack["not_read"].append({"job": name, "why": f"{file} named somebody and was left out"})
            content = {other: value for other, value in content.items() if other != file}
        packed = {file: _compact(value) for file, value in content.items()}
        if large := [f"{file} is {len(data)} bytes" for file, data in packed.items() if len(data) > MAX_FILE_BYTES]:
            print(f"error: {'; '.join(large)}; the limit is {MAX_FILE_BYTES}. Nothing is written.", file=sys.stderr)
            return 1
        files.update(packed)
        pack["parts"].update(parts)
        pack["jobs"][name] = {"read_on": day, "files": sorted(packed), "parts": sorted(parts), **({"editions": editions} if editions else {})}
        # a source that stands is named as it was when it was read, and not by what the program asks for today
        known = {(source["publisher"], source["title"]) for source in old.get("sources", [])} if stands else None
        pack["sources"] += [{**source, "read_on": day} for source in SOURCES[name] if (known is None or (source["publisher"], source["title"]) in known) and (source["publisher"] not in FLOW or FLOW[source["publisher"]] == content.get("lag-kabel.json", {}).get("by", energy.ENERGY_CHARTS))]
        pack["ai"] += [MARKS[name]] if name in MARKS else []
        say(f"{name}: {len(packed)} files, {sum(map(len, packed.values())) // 1000} kB, {time.monotonic() - began:.0f} s")
    if not pack["jobs"]:
        print("error: not one source could be read. Nothing is written.", file=sys.stderr)
        return 1
    pack["checksums"] = {file: hashlib.sha256(data).hexdigest() for file, data in sorted(files.items())}
    files["pack.json"] = _compact(pack)
    out.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out / FILE, "w:gz") as archive:
        for file, data in sorted(files.items()):
            entry = tarfile.TarInfo(file)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    unpack((out / FILE).read_bytes(), out / "unpacked")  # what a build will do with it
    print(json.dumps({"read_on": pack["read_on"], "bytes": (out / FILE).stat().st_size, "files": len(files), "not_read": [row["job"] for row in pack["not_read"]]}, indent=2))
    return 0


def unpack(packed: bytes, out: Path) -> dict[str, Any]:
    """The files in ``out``. ValueError, and nothing in the folder, when the pack is not whole or holds anything but the files it names."""
    try:
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
            entries = archive.getmembers()
            if any(not entry.isfile() or not NAME.fullmatch(entry.name) or (entry.size > MAX_FILE_BYTES and entry.name != "pack.json") for entry in entries):
                raise ValueError("it holds something else than small files of JSON")
            files = {entry.name: archive.extractfile(entry).read() for entry in entries}  # type: ignore[union-attr]
        pack = json.loads(files["pack.json"])
        if pack["checksums"] != {name: hashlib.sha256(data).hexdigest() for name, data in files.items() if name != "pack.json"}:
            raise ValueError("a file is not the one it names")
        date.fromisoformat(pack["read_on"])
    except (tarfile.TarError, OSError, EOFError, KeyError, TypeError) as error:
        raise ValueError(f"{type(error).__name__}: {error}") from error
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):  # nothing from an earlier pack stands beside this one
        old.unlink()
    for name, data in files.items():
        (out / name).write_bytes(data)
    try:
        Pack(out)
    except TvillingError as error:
        raise ValueError(str(error)) from error
    return pack


def read(address: str, out: Path, today: date, fetch: Callable[[str], bytes] = lambda address: asked.fetch(address, timeout=READ_SECONDS)) -> int:
    for old in out.glob("*.json"):
        old.unlink()
    try:
        pack = unpack(fetch(address), out)
    except (SourceError, ValueError) as error:
        for half in out.glob("*.json"):
            half.unlink()
        if isinstance(error, SourceError) and isinstance(error.__cause__, HTTPError) and error.__cause__.code == 404:
            print(f"NO PACK YET at {address}: /tvilling/ goes out without it and says what is missing. The workflow tvilling-pack writes it.")
            return 0
        print(f"error: the stored pack could not be read: {error}", file=sys.stderr)
        return 1
    age = (today - date.fromisoformat(pack["read_on"])).days
    if age > OLD_DAYS:
        for old in out.glob("*.json"):
            old.unlink()
        print(f"TOO OLD: the pack is {age} days old and is left out. The workflow tvilling-pack has not run as it should.")
        return 0
    print(f"pack for /tvilling/: {len(pack['checksums'])} files, read {age} days ago")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tvilling_pack", description=(__doc__ or "").split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    maker = commands.add_parser("make", help="ask every source and write the pack")
    maker.add_argument("--out", type=Path, required=True)
    maker.add_argument("--before", type=Path, help="the folder the last pack was unpacked in; one that is not there is none")
    maker.add_argument("--cache", type=Path, help="keep every answer here, for work on the program")
    maker.add_argument("--only", nargs="*", choices=sorted(SOURCES), help="for work on the program: these sources alone")
    maker.add_argument("--refresh", nargs="+", choices=sorted(SOURCES), help="read these sources alone, and keep the rest from --before")
    reader = commands.add_parser("read", help="fetch the stored pack for a build")
    reader.add_argument("--out", type=Path, required=True)
    reader.add_argument("--address", default=STORED)
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date()
    if args.command == "read":
        return read(args.address, args.out, today)
    if args.refresh:
        energy.ENERGY_CHARTS_SECONDS = 1200  # a nightly reading does not wait an hour: Statnett is asked, and there is another night
    return make(args.out, args.before, Web(args.cache), today, args.only, args.refresh)


if __name__ == "__main__":
    raise SystemExit(main())
