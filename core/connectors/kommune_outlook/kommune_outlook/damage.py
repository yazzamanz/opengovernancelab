"""What nature has already caused in each kommune: slides somebody registered, and what the fire service turned out to.

* **NVE**: slides in the national database of slide events, over ten years. Counted where somebody registered one; NVE says that Statens vegvesen registered most of them, so a slide by a road is likelier to be there.
* **DSB**: what the fire service turned out to (BRIS), over five years, from the open pages of brannstatistikk.no.

Both count what was registered. A 0 means that nobody registered anything, not that nothing happened, and the page says so. A kommune that
was split has DSB's older assignments on a number that no longer exists; all its parts get a mark. What the insurers paid (Finans Norge) is
left out: it is asked through an interface with no documentation, and no licence is named for it.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date
from typing import Any
from urllib.parse import urlencode

from .common import Found, Measure, Row, SourceError, Tie, http_bytes

Get = Callable[..., bytes]  # get(address, data=None, headers=None) -> bytes

KEPT_DAYS = 7   # the years counted are over, and the site is built many times a day
KLASS = "https://data.ssb.no/api/klass/v1/classifications/131"
NVE = "https://kart.nve.no/enterprise/rest/services/Skredhendelser2/MapServer/0"
NVE_PAGE = "https://kartkatalog.geonorge.no/metadata/skredhendelser/de19fbbf-3734-47a0-89f5-6c5769071cdd"
BRIS = "https://brannstatistikk.no/api/v1"
BRIS_PAGE = "https://brannstatistikk.no/search"

EVENTS = {10099: "Naturhendelse snøskred", 10100: "Naturhendelse annet skred", 10101: "Naturhendelse vind", 10102: "Naturhendelse flom", 10103: "Naturhendelse annen"}
WILDFIRES = {10165: "Brann i gress- eller innmark", 10167: "Brann i skog- eller utmark"}

# What the kommune must weigh in its risk analysis. That this sentence bears on what has happened is an AI's reading.
RISKS = Tie("law", "Kommunen skal gjennomføre en helhetlig risiko- og sårbarhetsanalyse, herunder kartlegge, systematisere og vurdere sannsynligheten for uønskede hendelser som kan inntreffe i kommunen og hvordan disse kan påvirke kommunen.", "FOR-2011-08-22-894", "2")

SPLIT = "Kommunen er berørt av en deling. DSB fører oppdragene fra før delingen samlet, så tallet kan ikke vises for kommunen alene."


def _json(get: Get, address: str, body: Any = None, headers: dict[str, str] | None = None) -> Any:
    sent = {"Accept": "application/json", **({"Content-Type": "application/json"} if body is not None else {}), **(headers or {})}
    try:
        return json.loads(get(address, data=None if body is None else json.dumps(body).encode(), headers=sent))
    except ValueError as error:
        raise SourceError(f"{address} did not answer with JSON: {error}") from error


# Kommune numbers

class Numbers:
    """Today's kommune numbers, and what became of an older one."""

    def __init__(self, get: Get, today: date, since: int) -> None:
        self.asked = [f"{KLASS}/codesAt?date={today}", f"{KLASS}/changes?from={since}-01-01&to={today}"]
        self.now = {c["code"] for c in _json(get, self.asked[0])["codes"]} - {"9999"}
        if not 340 <= len(self.now) <= 360:
            raise SourceError(f"Klass has {len(self.now)} kommuner")
        self.changes: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        for c in _json(get, self.asked[1])["codeChanges"]:
            if c["oldCode"] and c["newCode"]:
                self.changes[c["changeOccurred"]][c["oldCode"]].add(c["newCode"])

    def heirs(self, old: str) -> set[str]:
        """The kommuner of today that an old number went to."""
        codes = {old}
        for day in sorted(self.changes):
            step = self.changes[day]
            after: set[str] = set()
            for code in codes:
                new = step.get(code, {code})
                after |= {code} if code in new else new  # a border was moved; the kommune is still there
            codes = after
        return codes & self.now


# NVE

def _nve(get: Get, klass: Numbers, last: int) -> tuple[list[str], list[Measure], list[Row], dict[str, Any]]:
    first = last - 9
    when = f"skredtidspunkt>=DATE '{first}-01-01' AND skredtidspunkt<DATE '{last + 1}-01-01'"
    count = json.dumps([{"statisticType": "count", "onStatisticField": "objectid", "outStatisticFieldName": "n"}])

    def counted(where: str) -> tuple[str, dict[str | None, int]]:
        address = f"{NVE}/query?" + urlencode({"where": where, "groupByFieldsForStatistics": "kommunenummer", "outStatistics": count, "f": "json"})
        answer = _json(get, address)
        if "features" not in answer or answer.get("exceededTransferLimit"):
            raise SourceError(f"NVE did not count the slides: {json.dumps(answer)[:300]}")
        return address, {f["attributes"]["kommunenummer"]: f["attributes"]["n"] for f in answer["features"]}

    (everything, ever), (address, found) = counted("1=1"), counted(when)
    strange = {c for c in ever if c is not None and c not in klass.now and not c.startswith("2")}  # 21xx is Svalbard
    if strange or len(ever) < 300:
        raise SourceError(f"NVE's slides are on numbers that are not kommuner today: {sorted(strange)[:5]}")
    measure = Measure(
        id="nve-skredhendelser", topic="hazard", label=f"Registrerte skred {first}–{last}", unit="skred", basis="registered",
        asked="Registrerte skredhendelser i Nasjonal skredhendelsesdatabase (NSDB)", publisher="Norges vassdrags- og energidirektorat (NVE)", page=NVE_PAGE,
        note="Snøskred, steinsprang, jordskred og andre skred som noen har registrert. Ifølge NVE har Statens vegvesen registrert de fleste, så skred ved vei kommer lettere med. "
             "Null betyr at ingen er registrert, ikke at ingen har gått. Skred uten kjent tidspunkt er ikke med.", ties=(RISKS,))
    rows = []
    for code in sorted(klass.now):
        url = f"{NVE}/query?" + urlencode({"where": f"kommunenummer='{code}' AND {when}", "returnCountOnly": "true", "f": "html"})
        if code in ever:
            rows.append(Row(measure.id, code, f"{first}-01-01/{last}-12-31", value=found.get(code, 0), url=url))
        else:
            rows.append(Row(measure.id, code, f"{first}-01-01/{last}-12-31", mark="NVEs database har ingen skred i kommunen, fra noen tid.", url=url))
    return [everything, address], [measure], rows, {"nve_slides_in_period": sum(found.values()), "nve_without_kommune": found.get(None, 0)}


# DSB

def _bris(get: Get, klass: Numbers, last: int) -> tuple[list[str], list[Measure], list[Row], dict[str, Any]]:
    first = last - 4
    address, types = f"{BRIS}/missionreports/aggregate", f"{BRIS}/missionreports/revisedMissionTypes"
    names = {t["id"]: t["name"] for t in _json(get, types)["revisedMissionTypes"]}
    if any(names.get(i) != n for i, n in {**EVENTS, **WILDFIRES}.items()):
        raise SourceError("DSB's kinds of assignment have new names or numbers")
    period = f"{first}-01-01/{last}-12-31"

    def counted(kinds: Iterable[int]) -> dict[str, int]:
        everyone = {"ids": [], "isMissingValue": False}
        body = {"hitsToReturn": 0, "skipped": 0, "revisedMissionTypes": {"ids": list(kinds), "isMissingValue": False}, "periodStart": f"{first}-01-01", "periodEnd": f"{last}-12-31",
                **{k: everyone for k in ("missionTypes", "monthNumbers", "dayOfWeek", "counties", "municipalities", "basicStatisticalUnits", "fireDepartments", "fireStations",
                                         "dispatchedFireDepartments", "hundredAndTenCentrals", "buildingTypes", "naceCodes")},
                "answers": [], "includeExercises": False, "includeMissionsHandledByHundredAndTen": False, "includePoliceCauseWithNoMission": False,
                "includeRVRMissionsFromBris": False, "includeAssistanceMissions": False, "includeApprovedMissions": True, "onlyApprovedMissions": True, "isRestricted": False,
                "aggregationQuery": {"includeNationalFigures": False, "aggregationDefinition": {
                    "id": "ADDRESS_MUNICIPALITY_CODE", "name": "Kommune", "type": "GEOGRAPHIC_TERMS", "interval": None, "restricted": False, "question": False,
                    "groupAnswer": False, "includeMissing": True, "nextLevelAggregationDefinition": None, "calculatedSubAggregationDefinitions": []}}}
        try:
            result = _json(get, address, body)["result"][0]
            out = {code: b["count"] for code, b in result["buckets"].items()}
        except (KeyError, IndexError, TypeError) as error:
            raise SourceError("DSB's answer is not in the shape it had") from error
        if sum(out.values()) != result["total"]:
            raise SourceError("DSB's counts per kommune do not add up to its total")
        return out

    everything, nature, fires = counted([]), counted(EVENTS), counted(WILDFIRES)
    split: set[str] = set()
    for code in {*everything, *nature, *fires} - klass.now - {"-1", "2100"}:
        heirs = klass.heirs(code)
        if not heirs:
            raise SourceError(f"DSB has assignments on a number that is not a kommune: {code}")
        split |= heirs
    common = {"topic": "hazard", "basis": "registered", "unit": "oppdrag", "publisher": "Direktoratet for samfunnssikkerhet og beredskap (DSB)", "page": BRIS_PAGE}
    zero = " Null betyr at ingen oppdrag er ført slik, ikke at ingenting har skjedd."
    measures = [
        Measure(id="dsb-bris-naturhendelser", label=f"Brannvesenets oppdrag ved storm, flom og skred {first}–{last}", asked="Oppdragstype Naturhendelse: snøskred, annet skred, vind, flom, annen",
                note="Oppdrag der brannvesenet har ført hendelsen som en naturhendelse. Vann i kjellere og trær over vei kan være ført som noe annet." + zero, **common),
        Measure(id="dsb-bris-utmarksbranner", label=f"Branner i skog, utmark, gress og innmark {first}–{last}", asked="Oppdragstype Brann i utmark/innmark: skog- eller utmark, gress- eller innmark",
                note="Brannvesenets utrykninger, store og små. Tallet sier ikke hvor mye som brant, eller hva som var årsaken." + zero, **common),
    ]
    rows = []
    for measure, found in zip(measures, (nature, fires)):
        for code in sorted(klass.now):
            if code in split:
                rows.append(Row(measure.id, code, period, mark=SPLIT))
            elif code not in everything:
                rows.append(Row(measure.id, code, period, mark="DSB har ingen oppdrag av noe slag ført på kommunen."))
            else:
                rows.append(Row(measure.id, code, period, value=found.get(code, 0)))
    return [types, address], measures, rows, {"bris_split": sorted(split), "bris_assignments": {"nature": sum(nature.values()), "wildfires": sum(fires.values())}}


def read(get: Get | None = None, today: date | None = None) -> Found:
    get, today = get or (lambda address, data=None, headers=None: http_bytes(address, 90.0, data, headers)), today or date.today()
    last = today.year - (1 if today.month > 3 else 2)  # the last year that has had time to be reported
    klass = Numbers(get, today, last - 9)
    asked, measures, rows, notes = _nve(get, klass, last)
    more = _bris(get, klass, last)
    return Found(
        source="damage", read_from=[*asked, *more[0], *klass.asked],
        licence="Norsk lisens for offentlige data (NLOD)",
        licence_verified=True,
        licence_evidence="NVE: NLOD 2.0 on the dataset's page at kartkatalog.geonorge.no. DSB: NLOD under Opphavsrett on brannstatistikk.no. Both read 2026-12-31.",
        attribution="Kilder: Norges vassdrags- og energidirektorat (NVE), og Direktoratet for samfunnssikkerhet og beredskap (DSB), brannstatistikk.no.",
        measures=[*measures, *more[1]], rows=[*rows, *more[2]], notes={**notes, **more[3]})
