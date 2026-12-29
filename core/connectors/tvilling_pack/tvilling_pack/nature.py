"""Power stations and the grid (NVE), fish farms and fishing (Fiskeridirektoratet), and minerals (Direktoratet for mineralforvaltning and NGU)."""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote
from xml.etree import ElementTree

from ogl_publish.tvilling.maps import utm33

from .shape import line, points, rings, table
from .web import SourceError, Web

NVE = "https://kart.nve.no/enterprise/rest/services"
FISH = "https://gis.fiskeridir.no/server/rest/services"
COAST = f"{FISH}/Yggdrasil/{quote('Kystnære_fiskeridata')}/MapServer"
GEAR = f"{FISH}/Yggdrasil/{quote('Faststående_redskap_klikkbar')}/MapServer/0"
RIGHTS = "https://nedlasting.geonorge.no/geonorge/Geologi/Bergrettigheter/GeoJSON/Geologi_0000_Norge_25833_Bergrettigheter_GeoJSON.zip"
NGU = "https://geo.ngu.no"
UNITS = {"TN": "tonn", "DA": "dekar", "STK": "stk.", "KG": "kg", "M3": "m³", "M2": "m²"}
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAI", "JUN", "JUL", "AUG", "SEP", "OKT", "NOV", "DES")
SQUARE, BLOCK = 50_000, 200_000  # metres
SEA = (-1_000_000, 6_200_000, 1_600_000, 9_400_000)


def _at(feature: dict[str, Any]) -> tuple[int, int]:
    return round(feature["geometry"]["x"]), round(feature["geometry"]["y"])


def _year(milliseconds: int | None) -> int | None:
    return None if milliseconds is None else datetime.fromtimestamp(milliseconds / 1000, timezone.utc).year


def _title(name: str | None) -> str:
    """The registers write in capitals. Roman numbers, and letters that stand alone, keep theirs."""
    return re.sub(r"[^\W\d_]+", lambda m: m[0] if m[0] in ("I", "II", "III", "IV", "V", "Ø", "N", "S") else m[0].capitalize(), name or "").strip()


def nve(web: Web) -> dict[str, Any]:
    water = web.features(f"{NVE}/Vannkraft1/MapServer/0", "vannkraftverknr,vannkraftverknavn,vannkraftverktype,idriftsattaar,maksytelse_mw,kommunenavn")
    turbines = [(0, "effekt_mw_idrift", web.features(f"{NVE}/Vindkraft2/MapServer/0")), (1, "effekt_mw", web.features(f"{NVE}/Vindkraft2/MapServer/1"))]
    grid = [(0, web.features(f"{NVE}/Nettanlegg4/MapServer/0", "spenning_kv", thin=100)), (1, web.features(f"{NVE}/Nettanlegg4/MapServer/3", "spenning_kv", "spenning_kv>=132", thin=100))]
    out = {
        "hydro": [[a["vannkraftverknavn"], *_at(f), a["maksytelse_mw"] or 0, a["idriftsattaar"], a["kommunenavn"], a["vannkraftverknr"]]
                  for f in water if (a := f["attributes"]) and f.get("geometry") and a["vannkraftverktype"] != "P"],  # P is a pump
        "wind": [[a["anleggnavn"] or "Uten navn i registeret", *_at(f), a.get(power) or 0, a["forventetproduksjon_gwh"], a.get("antallturbiner"), _year(a.get("forsteidriftdato")), a["kommune"], planned]
                 for planned, power, features in turbines for f in features if (a := f["attributes"]) and f.get("geometry")],
        "grid": [[f["attributes"]["spenning_kv"], [line(path, 250) for path in f["geometry"]["paths"] if len(path) > 1], at_sea] for at_sea, features in grid for f in features if f.get("geometry")],
    }
    if len(out["hydro"]) < 1500 or len(out["grid"]) < 100:
        raise SourceError(f"NVE gave {len(out['hydro'])} power stations and {len(out['grid'])} lines, which is too few")
    return out


def _species(attributes: dict[str, Any]) -> list[tuple[str, str | None, str | None]]:
    """The species of an area with the first and last month. The fields are spelled in several ways in the service."""
    plain = {name.lower().replace("_", ""): value for name, value in attributes.items()}
    out = []
    for i in range(1, 9):
        if species := plain.get(f"artnorsk{i}"):
            months = [next((plain[f"{word}{i}"] for word in words if plain.get(f"{word}{i}")), None) for words in (("tidsstart", "tidstart"), ("tidsslutt", "tidsstopp", "tidslutt"))]
            out.append((re.sub(r"^\d+\s*", "", species).capitalize(), *months))
    return out


def fish(web: Web) -> dict[str, Any]:
    month = lambda name: MONTHS.index(name) if name in MONTHS else -1  # noqa: E731
    farms = web.features(f"{FISH}/fiskeridirWMS_akva/MapServer/3")
    places = [f for layer in (3, 4) for f in web.features(f"{COAST}/{layer}", thin=200)]
    out = {
        "farm": [[_title(a["navn"]), *_at(f), a["kapasitet_lok"], UNITS.get(a["kapasitet_unittype"], ""), a["til_arter"] or "", a["til_produksjonsform"] or "", 0 if a["plassering"] == "LAND" else 1,
                  _title(a["kommune"]), a["loknr"], _year(a["klareringsdato"])] for f in farms if (a := f["attributes"]) and f.get("geometry")],
        "area": [[int(f["attributes"]["id"]), f["attributes"]["name"], f["attributes"]["status"], rings(f["geometry"]["rings"], 600, 1e6)]
                 for f in web.features(f"{FISH}/fiskeridirWMS_akva/MapServer/7", "id,name,status", thin=400)],
        "fish": [[(f["attributes"].get("stedsnavn") or "").strip(), ", ".join(dict.fromkeys(name for name, *_ in _species(f["attributes"]))), r]
                 for f in places if f.get("geometry") and (r := rings(f["geometry"]["rings"], 260, 3e4))],
        "spawn": [[(f["attributes"].get("stedsnavn") or "").strip(), [[name, month(first), month(last)] for name, first, last in _species(f["attributes"])], r]
                  for f in web.features(f"{COAST}/1", thin=200) if f.get("geometry") and (r := rings(f["geometry"]["rings"], 260, 3e4))],
    }
    if len(out["area"]) != 13 or len(out["farm"]) < 800:
        raise SourceError(f"Fiskeridirektoratet gave {len(out['area'])} production areas and {len(out['farm'])} farms")
    return out


def gear(web: Web) -> dict[str, Any]:
    """How many reports of gear standing in the sea there are in each square of 50 km, by gear and by month. First larger blocks are asked if they hold anything."""
    def ask(corner: tuple[int, int], side: int, **more: Any) -> Any:
        x, y = corner
        return web.arcgis(GEAR, where="1=1", geometry=f"{x},{y},{x + side},{y + side}", geometryType="esriGeometryEnvelope", inSR=25833, spatialRel="esriSpatialRelIntersects",
                          returnGeometry="false", f="json", **more)
    counted = json.dumps([{"statisticType": "count", "onStatisticField": "objectid", "outStatisticFieldName": "n"}])
    corners = [(x, y) for x in range(SEA[0], SEA[2], BLOCK) for y in range(SEA[1], SEA[3], BLOCK)]
    with ThreadPoolExecutor(4) as pool:
        used = [c for c, answer in zip(corners, pool.map(lambda c: ask(c, BLOCK, returnCountOnly="true"), corners)) if answer["count"]]
        squares = [(x + i, y + j) for x, y in used for i in range(0, BLOCK, SQUARE) for j in range(0, BLOCK, SQUARE)]
        answers = list(pool.map(lambda c: ask(c, SQUARE, outStatistics=counted, groupByFieldsForStatistics="redskap,month")["features"], squares))
    cells = []
    for (x, y), rows in zip(squares, answers):
        by_gear, by_month = Counter(), Counter()
        for row in rows:
            by_gear[row["attributes"]["redskap"]] += row["attributes"]["n"]
            by_month[row["attributes"]["month"]] += row["attributes"]["n"]
        if by_gear:
            cells.append([x + SQUARE // 2, y + SQUARE // 2, [[name, n] for name, n in by_gear.most_common()], [by_month[m] for m in range(1, 13)]])
    return {"s": SQUARE, "total": web.arcgis(GEAR, where="1=1", returnCountOnly="true", f="json")["count"], "c": cells}


def mineral_rights(web: Web) -> list[list[Any]]:
    """``[minerals, sort, year, borders]``. Who holds the right is left out: some may be private persons."""
    content = json.loads(next(iter(web.gml(RIGHTS).values())))
    return [[p["mineraltype"] or "", p["objtype"], (p["utstedtdato"] or "")[:4], r] for f in content["bergrettigheter.bergrettighet"]["features"]
            if f["geometry"]["type"] == "Polygon" and (p := f["properties"]) and (r := rings(f["geometry"]["coordinates"], 60))]


CRITICAL = ("Flusspat", "Barytt", "Apatitt", "Kvarts_kvartsitt_til_silisiummetall", "Grafitt", "Nefelinsyenitt", "Uran", "Scandium", "REE", "Niob", "Beryll", "Vismut", "Sink", "Kobber", "Bly", "Arsen", "Antimon",
            "Wolfram", "Nikkel", "Molybden", "Krom", "Kobolt", "Mangan", "Jern-Titan", "Titan", "Jern", "PGM", "Soelv", "Gull")
NAMES = {"Kvarts_kvartsitt_til_silisiummetall": "Kvarts til silisium", "REE": "Sjeldne jordarter", "Jern-Titan": "Jern og titan", "PGM": "Platinametaller", "Soelv": "Sølv"}
NORWAY = "-100000,6440000,1130000,7950000"
DOWNLOAD = "https://nedlasting.ngu.no"  # NGU's own service for whole datasets. It has no robots.txt, and answers when geo.ngu.no does not
DATASET = f"{DOWNLOAD}/api/atom/5a887d78-07ef-44c6-8941-cb8017c6328c"  # Mineralressurser; industrimineral, naturstein og metaller
SHEETS = (("MalmForekomst", 0), ("IndustrimineralForekomst", 1), ("NatursteinForekomst", 2))
WEIGHT = {"internasjonal": 4, "nasjonal": 3, "regional": 2, "lokal": 1, "liten": 1, "ikke": 0, "ikkevurdert": 0}  # by the first word of what NGU says
ATOM = "{http://www.w3.org/2005/Atom}"


def _allowed(web: Web) -> None:
    web.robots(NGU, "/mapserver/KritiskeMineralerWMS")


def _map(service: str, **question: Any) -> str:
    asked = {"service": "WMS", "version": "1.1.1", "styles": "", "srs": "EPSG:25833", "bbox": NORWAY, **question}
    return f"{NGU}/mapserver/{service}?" + "&".join(f"{name}={quote(str(value), safe=',:/')}" for name, value in asked.items())


def critical_minerals(web: Web) -> list[list[Any]]:
    _allowed(web)
    found: dict[tuple[float, float], list[str]] = {}
    for layer in CRITICAL:
        drawn = web.text(_map("KritiskeMineralerWMS", request="GetMap", layers=layer, width=1230, height=1510, format="application/vnd.google-earth.kml+xml"))
        for lon, lat in re.findall(r"<Point>\s*<coordinates>\s*([\d.\-]+),([\d.\-]+)", drawn):
            names = found.setdefault((float(lon), float(lat)), [])
            if NAMES.get(layer, layer) not in names:
                names.append(NAMES.get(layer, layer))
    if len(found) < 500:
        raise SourceError(f"NGU's map of critical minerals gave {len(found)} finds")
    return [[", ".join(names), *utm33(*place)] for place, names in found.items()]


def _whole_country(web: Web) -> dict[str, bytes]:
    """The files of the dataset for the whole country, in EPSG:25833 and as shapefiles, by name without the day."""
    web.robots(DOWNLOAD, "/api/atom/", "/api/fileproxy/")
    for entry in ElementTree.fromstring(web.bytes(DATASET)).iter(f"{ATOM}entry"):
        about = {category.get("term") for category in entry.iter(f"{ATOM}category")}
        address = next((link.get("href") or "" for link in entry.iter(f"{ATOM}link") if link.get("rel") == "alternate"), "")
        if {"Format:SHAPE", "EPSG:25833"} <= about and "landsdekkende" in (entry.findtext(f"{ATOM}title") or "").lower() and address.startswith(f"{DOWNLOAD}/"):
            with zipfile.ZipFile(io.BytesIO(web.bytes(address, timeout=600))) as archive:
                return {re.sub(r"_\d{8}(?=\.)", "", name.rpartition("/")[2]): archive.read(name) for name in archive.namelist() if name.endswith((".dbf", ".shp"))}
    raise SourceError("NGU's download service has no file of the mineral resources for the whole country")


def deposits(web: Web) -> list[list[Any]]:
    """The deposits NGU has judged: name, place, group, how important NGU says it is, what, kommune, activity, tonnes left, tonnes taken out, NGU's number. The kommune and the tonnes are
    None: they are on NGU's fact sheet for each deposit and not in the file. The file's description is not used, since it can speak of people."""
    files, out = _whole_country(web), []
    for name, group in SHEETS:
        if any(f"{name}.{kind}" not in files for kind in ("dbf", "shp")):
            raise SourceError(f"NGU's file of the mineral resources has no {name}")
        rows, places = table(files[f"{name}.dbf"]), points(files[f"{name}.shp"])
        if len(rows) != len(places) or any(field not in rows[0] for field in ("FOREKNAVN", "RASTOFFBE_", "RESSUNTYPE", "VIRKSOMHE_", "LOKALID")):
            raise SourceError(f"{name} in NGU's file is not what it was")
        for row, place in zip(rows, places):
            weight = WEIGHT.get((row["RASTOFFBE_"].lower().split() or ["ikke"])[0])
            if weight is None:
                raise SourceError(f"NGU says of a deposit that it is «{row['RASTOFFBE_']}», which this program does not know")
            if place:
                out.append([row["FOREKNAVN"], round(place[0]), round(place[1]), group, weight, row["RESSUNTYPE"], None, row["VIRKSOMHE_"], None, None, int(row["LOKALID"])])
    if len(out) < 200:
        raise SourceError(f"NGU gave {len(out)} deposits")
    return out
