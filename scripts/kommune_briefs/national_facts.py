#!/usr/bin/env python3
"""The facts per kommune in kommuner.json, made from their sources (issue #738).

    python scripts/kommune_briefs/national_facts.py            read the sources and compare: each fact that differs is printed
    python scripts/kommune_briefs/national_facts.py --write    put what the sources say into kommuner.json

Three sources: Telemarksforsking's report 924 (``tf``), Skatteetaten's zones for employers' tax (``sone``) and DSB's survey of the
kommuner (``dsb``). The facts for all kommuner are sentences a model wrote; here the words they rest on are looked up on the page.
It needs ``pdftotext`` for the report. The batches and the links to budgets in kommuner.json are not made here.
"""
from __future__ import annotations

import csv
import html
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import asking  # noqa: E402
import framsikt  # noqa: E402

FILE = HERE / "kommuner.json"
ZONES = "https://datawrapper.dwcdn.net/cpf6k/13/dataset.csv"   # the table that Skatteetaten's page for 2027 draws
CENTRAL = {1: "er blant de mest sentrale kommunene", 2: "er i den nest mest sentrale av seks klasser", 3: "er midt på skalaen for hvor sentral en kommune er",
           4: "er midt på skalaen for hvor sentral en kommune er", 5: "er i den nest minst sentrale av seks klasser", 6: "er blant de minst sentrale kommunene"}
# What must stand on the page for a fact for all kommuner to hold.
WORDS = {"valg": ["mandag 13. september 2027"], "esa": ["from 1 January 2022 to 31 December 2027"],
         "avlop": ["1. januar 2025", "31. juli 2027"],
         "sfo": ["12 timer gratis SFO på 4. trinn i sentralitetssone 4, 5 og 6 fra 1. august", "Flertallet vil vurdere behovet for lovfesting", "60 Innbyggertilskudd 214 243 977 000"],
         "nou12": ["ansvaret for legevakt og legevaktsentraler overføres til spesialisthelsetjenesten", "Utvalget mener at små kommuner må slå seg sammen og bli vesentlig større dersom kommunene fortsatt skal ha ansvaret for helse- og omsorgstjenestene"],
         "nou-frist": ["Frist for å gi høringssvar; 2 februar 2027"],
         "sfo-vedtak": ["60 Innbyggertilskudd 214 243 977 000", "Tilrådinga frå komiteen vart vedteken med 53 mot 49 røyster"]}


def pdf_text(body: bytes, *how: str) -> str:
    return subprocess.run(["pdftotext", *how, "-", "-"], input=body, capture_output=True, check=True).stdout.decode("utf-8", "replace")


def report(text: str) -> dict[str, tuple[int, float, float]]:
    """code -> centrality class, change in people at work who live there, change in the kommune's own need for staff (per cent, 2024 to 2050)."""
    out = {}
    for line in text.splitlines():
        if m := re.match(r"\s*(\d{4})\s+(.+?)\s{2,}(\d)\s+(-?[\d,]+) %\s+(-?[\d,]+) %\s+(-?[\d,]+) %", line):
            out[m[1]] = (int(m[3]), float(m[4].replace(",", ".")), float(m[5].replace(",", ".")))
    return out


def tf(name: str, central: int, workers: float, need: float) -> str:
    def way(change: float) -> str:
        return "vokse" if change >= 1 else "falle" if change <= -1 else "være omtrent uendret"
    a, b = way(workers), way(need)
    if a == b == "falle":
        said = "ventet å falle, " + ("og mye mer enn" if workers < 2 * need else "og mer enn" if workers < need - 1 else "men mindre enn" if workers > need + 1 else "omtrent like mye som")
        said += " kommunens eget behov for ansatte"
    elif a == b == "vokse":
        said = "ventet å vokse " + ("mye mindre enn" if need > 2 * workers else "mindre enn" if need > workers + 1 else "mer enn" if workers > need + 1 else "omtrent like mye som")
        said += " kommunens eget behov for ansatte"
    else:
        said = f"ventet å {a}, mens kommunens eget behov for ansatte er ventet å {b}"
    return f"{name} {CENTRAL[central]}. Tallet på sysselsatte som bor i kommunen, er fra 2024 til 2050 {said}."


def sone(name: str, zones: set[str]) -> str | None:
    if zones == {"5"}:
        return f"{name} er i sonen uten arbeidsgiveravgift i 2027."
    if "1" not in zones:
        return f"{name} er i en sone med redusert arbeidsgiveravgift i 2027."
    return f"Deler av {name} er i en sone med redusert arbeidsgiveravgift i 2027." if len(zones) > 1 else None


def dsb(name: str, analysis: str, exercise: str, unplugged: str) -> str | None:
    said = []
    if re.search(r"\d{4}|Nei", analysis):
        said.append("helhetlig risiko- og sårbarhetsanalyse er " + ("ikke gjennomført" if analysis.startswith("Nei") else "fra " + analysis[0].lower() + analysis[1:]))
    if re.search(r"\d{4}|Nei", exercise):
        said.append("siste øvelse var " + ("ikke holdt" if exercise.startswith("Nei") else "i " + exercise[0].lower() + exercise[1:]))
    text = ", ".join(said) + ". " if said else ""
    if unplugged in ("Ja", "Nei"):
        text += f"Har kommunen øvd på å nå innbyggerne på andre måter når strøm, telefon og nett er borte lenge? {unplugged}."
    return f"{name} svarer selv: {text}".strip() if text else None


def survey(body: bytes) -> dict[str, tuple[str, str, str]]:
    """DSB's sheet: code -> the answers about the analysis, the last exercise, and the exercise of other ways to reach people."""
    packed = zipfile.ZipFile(io.BytesIO(body))
    shared = [html.unescape("".join(re.findall(r"<t[^>]*>(.*?)</t>", x, re.DOTALL))) for x in re.findall(r"<si>(.*?)</si>", packed.read("xl/sharedStrings.xml").decode(), re.DOTALL)]
    rows = []
    for row in re.findall(r"<row.*?</row>", packed.read("xl/worksheets/sheet1.xml").decode(), re.DOTALL):
        cells = {}
        for column, more, inner in re.findall(r'<c r="([A-Z]+)\d+"([^>/]*)>(.*?)</c>', row, re.DOTALL):
            if m := re.search(r"<v>(.*?)</v>", inner):
                cells[column] = (shared[int(m[1])] if 't="s"' in more else m[1]).strip()
        rows.append(cells)
    head = rows[0]
    for column, asked in {"F": "helhetlig ROS", "AD": "når|hvilket år ble det sist øvet", "BH": "øvd tiltakene for alternativ kommunikasjon"}.items():
        if not re.search(asked, head.get(column, "")):
            raise ValueError(f"DSB's sheet has another question in column {column}: {head.get(column)}")
    return {r["B"].zfill(4): (r.get("F", ""), r.get("AD", ""), r.get("BH", "")) for r in rows[1:] if r.get("B")}


def made(names: dict[str, str], staff: dict[str, Any], zones: dict[str, set[str]], answers: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for code, name in names.items():
        said = {"tf": tf(name, *staff[code]) if code in staff else None, "sone": sone(name, zones[code]) if code in zones else None, "dsb": dsb(name, *answers[code]) if code in answers else None}
        out[code] = {k: v for k, v in said.items() if v}
    return out


def main(argv: list[str]) -> int:
    held = json.loads(FILE.read_text("utf-8"))
    sources, kommuner = held["sources"], held["kommuner"]
    staff = report(pdf_text(asking.get(sources["tf"]["url"]), "-layout"))
    zones: dict[str, set[str]] = {}
    for row in csv.DictReader(io.StringIO(asking.get(ZONES).decode("utf-8-sig")), delimiter="\t"):
        zones.setdefault(row["Kommunenr."].zfill(4), set()).add(row["Sone"].strip())
    facts = made({c: k["name"] for c, k in kommuner.items()}, staff, zones, survey(asking.get(sources["dsb"]["url"])))
    wrong = 0
    for code, kommune in kommuner.items():
        for name in sorted(set(facts[code]) | set(kommune["facts"])):
            if facts[code].get(name) != kommune["facts"].get(name):
                wrong += 1
                print(f"{code} {name}\n  held:   {kommune['facts'].get(name)}\n  source: {facts[code].get(name)}")
        central = staff[code][0] >= 4 if code in staff else False
        if central != kommune["least_central"]:
            wrong += 1
            print(f"{code} least_central: held {kommune['least_central']}, source {central}")
        if "--write" in argv:
            kommune["facts"], kommune["least_central"] = facts[code], central
    for name, words in WORDS.items():
        body = asking.get(sources[held["for_all"][name]["source"]]["url"])
        page = re.sub(r"[\s|]+", " ", pdf_text(body, "-layout") + pdf_text(body) if body[:5] == b"%PDF-" else framsikt.plain(body.decode("utf-8", "replace")))
        for missing in (w for w in words if w not in page):
            wrong += 1
            print(f"{name}: the page does not say «{missing}»")
    if "--write" in argv:
        FILE.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{sum(map(len, facts.values()))} facts of {len(kommuner)} kommuner and {len(WORDS)} for all looked up: {wrong} differ")
    return int(wrong > 0 and "--write" not in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
