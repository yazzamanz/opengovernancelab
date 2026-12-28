"""The figures and shapes of /tvilling/ that are not in the build: from Statistics Norway, Kartverket, NVE and others, made beforehand and kept in one pack.

The pack is a folder. ``pack.json`` says when and by what it was made, names every source, and holds the parts that go into files with figures from the build
(``parts``). The other files are the page's own, copied as they are. What is not in the pack is named in ``om.json``, and the page says so in plain words.
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
from typing import Any

from .common import Files, Source, TvillingError

# Every file and part the page reads that a pack brings: what a reader misses without it, and who publishes it.
FILES = {
    "base.json": ("Kartbakgrunnen: hav, fjell, vann, veier og stedsnavn", "Kartverket og Natural Earth"),
    "krets-*.json": ("Nabolagene: hvor mange som bor i hver grunnkrets", "Kartverket og SSB"),
    "bydel2.json": ("Inntekt, gjeld og formue i bydelene", "SSB"),
    "oil.json": ("Olje- og gassfeltene", "Sokkeldirektoratet"),
    "lag-kabel.json": ("Strømmen mellom Norge og andre land", "Energy-Charts, Fraunhofer ISE"),
    "lag-ref.json": ("Olje, strøm og oppdrett år for år", "SSB og Sokkeldirektoratet"),
    "lag-hydro.json": ("Vannkraftverkene", "NVE"),
    "lag-wind.json": ("Vindkraftverkene", "NVE"),
    "lag-grid.json": ("Strømnettet", "NVE"),
    "lag-zone.json": ("Overskudd og underskudd av strøm i landsdelene", "SSB og NVE"),
    "lag-farm.json": ("Fiskeoppdrett", "Fiskeridirektoratet"),
    "lag-area.json": ("Produksjonsområdene for oppdrett", "Fiskeridirektoratet"),
    "lag-fish.json": ("Fiskeplassene", "Fiskeridirektoratet"),
    "lag-gear.json": ("Der det fiskes", "Fiskeridirektoratet og BarentsWatch"),
    "lag-spawn.json": ("Gyteområdene", "Fiskeridirektoratet"),
    "lag-dep.json": ("Kjente forekomster av mineraler", "NGU"),
    "lag-min.json": ("Funn av kritiske mineraler", "NGU"),
    "lag-right.json": ("Rett til å lete etter eller ta ut mineraler", "Direktoratet for mineralforvaltning"),
    "lag-skole.json": ("Skolene på kartet", "Utdanningsdirektoratet, via Geonorge"),
    "lag-bhg.json": ("Barnehagene på kartet", "Utdanningsdirektoratet, via Geonorge"),
    "lag-brann.json": ("Brannstasjonene på kartet", "DSB, via Geonorge"),
    "lag-tilf.json": ("Tilfluktsrommene på kartet", "DSB, via Geonorge"),
}
PARTS = {
    "ages": ("Folketallet etter alder, år for år fram til 2050", "SSB"),
    "money_by_age": ("Skatt og pensjon etter alder", "SSB"),
    "administration": ("Hva kommunene brukte på administrasjon før det siste året", "SSB"),
    "bydeler": ("Bydelene i Oslo, Bergen, Stavanger og Trondheim", "SSB og Kartverket"),
    "kostra_groups": ("Hvilke kommuner SSB regner som like", "SSB"),
    "earlier_names": ("Kommuner som er nevnt i lover med et navn de hadde før", "SSB"),
    "ks": ("KS Digitals tjenester, og hvilke fagsystemer kommunene bruker", "KS Digital"),
}


def _with_income(oil: dict[str, Any], source: Source) -> dict[str, Any]:
    """The state's income from oil and gas, in billions, from the state budget."""
    return {**oil, "money": {str(year["year"]): round(year["petroleum_income"] / 1e9, 1) for year in source.state_budget["balance"]}}


def _with_oil(series: dict[str, Any], source: Source) -> dict[str, Any]:
    """What the publishers expect of oil and gas in the coming years, after the last year that is over. The forecast is a source of the simulator and is in the build."""
    if "oil" not in series:
        return series
    first = int(source.read("simulator.json")["base_year"])
    oil = {**series["oil"], "v": [*series["oil"]["v"][:first - series["oil"]["y"]], *source.read("simulator.json")["oil"]["forecast"]]}
    return {**series, "oil": oil} if series["oil"]["last"] == first - 1 else series  # a year between them would be a guess


WITH_THE_BUILD = {"oil.json": _with_income, "lag-ref.json": _with_oil}


class Pack:
    def __init__(self, folder: Path | None) -> None:
        self.folder = folder
        content = json.loads((folder / "pack.json").read_text("utf-8")) if folder else {}
        self.parts: dict[str, Any] = content.get("parts", {})
        self.sources: list[dict[str, Any]] = content.get("sources", [])
        self.ai: list[dict[str, Any]] = content.get("ai", [])
        # A source that failed keeps what it gave before. The one day the page has for all of it is therefore the oldest, never the day the pack was made.
        jobs = content.get("jobs", {}).values()
        self.read_on: str | None = min((job["read_on"] for job in jobs), default=content.get("read_on"))
        self.file_days: dict[str, str] = {file: job["read_on"] for job in jobs for file in job["files"]}
        self.names = sorted(p.name for p in folder.iterdir() if p.is_file() and p.name != "pack.json") if folder else []
        strange = [name for name in self.names if not any(fnmatch.fnmatch(name, known) for known in FILES)] + sorted(self.parts.keys() - PARTS.keys())
        if strange:
            raise TvillingError(f"the pack holds what the page does not read: {', '.join(strange)}")

    def copy(self, files: Files, source: Source) -> None:
        for name in self.names:
            data = (self.folder / name).read_bytes()  # type: ignore[operator]
            content = json.loads(data)  # a file cut short stops here, and not in front of a reader
            if name in WITH_THE_BUILD:
                files.write(name, WITH_THE_BUILD[name](content, source))
            else:
                files.put(name, data)

    def missing(self) -> list[dict[str, str | None]]:
        """What the page must say is not there. ``file`` is None for a part of a file that is there."""
        return ([{"file": known, "what": what, "source": source} for known, (what, source) in FILES.items() if not fnmatch.filter(self.names, known)]
                + [{"file": "lag-folk.json" if part == "ages" else None, "what": what, "source": source} for part, (what, source) in PARTS.items() if not self.parts.get(part)])
