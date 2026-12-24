"""What weather and nature have already cost and caused in each kommune, from three publishers.

* **Finans Norge** (with Norsk Naturskadepool): what the insurers paid for damage to buildings and contents, over the ten years
  its own open report shows. The report is a public Power BI page embedded at ``PAGE``; it is asked the way the page asks it, with
  the key that stands in the page's own address. No licence is stated. It is insurers' money, not the kommune's cost: roads, pipes
  and other things without such insurance are not in it, nor what the owner paid as excess.
* **NVE**: slides in the national database of slide events. Counted where somebody registered one, mostly along roads.
* **DSB**: what the fire service turned out to (BRIS), from the open pages of brannstatistikk.no.

What was found in Finans Norge's figures on 24 Dec 2026, and is checked for on every run:

* Old kommune numbers are moved to today's by Finans Norge, but some are left behind. One that was only renumbered is moved here
  (Statistics Norway's Klass says which); one that was merged gives its kommune a mark, not a sum made here.
* A kommune that was split has all its old damage on one of the parts. All the parts get a mark.
* Water damage is missing for most of Troms, Finnmark and parts of Trøndelag from 2022 and lies on "no kommune". A kommune with three
  years in a row that are nearly empty, beside the others, gets a mark: a sum with years missing would look like little damage.
"""

from __future__ import annotations

import base64
import json
import re
from collections import defaultdict
from datetime import date
from typing import Any, Callable, Iterable
from urllib.parse import urlencode

from .common import Found, Measure, Row, SourceError, http_bytes

Get = Callable[..., bytes]  # get(address, data=None, headers=None) -> bytes

KLASS = "https://data.ssb.no/api/klass/v1/classifications/131"
PAGE = "https://www.finansnorge.no/tema/statistikk-og-analyse/forsikring/natur--og-varskader/"
POWERBI = "https://wabi-north-europe-m-primary-api.analysis.windows.net/public/reports"
TABLE = "fak_forsikring_finansnorge_klimadata_aggregert"
NVE = "https://kart.nve.no/enterprise/rest/services/Skredhendelser2/MapServer/0"
NVE_PAGE = "https://kartkatalog.geonorge.no/metadata/skredhendelser/de19fbbf-3734-47a0-89f5-6c5769071cdd"
BRIS = "https://brannstatistikk.no/api/v1"
BRIS_PAGE = "https://brannstatistikk.no/search"

NATURE = {"Storm": "Storm", "Stormflo": "Stormflo", "Flom": "Flom", "Skred": "Skred", "Jordskjelv": "Jordskjelv"}
OUTSIDE, SEWER, FROST = "Vannintrenging utenfra", "Stopp i avløp. Tilbakeslag", "Frost"
WATER = (OUTSIDE, SEWER, FROST)
OTHER = ("Brann", "Elektrisk kortslutning")  # after lightning; not used
EVENTS = {10099: "Naturhendelse snøskred", 10100: "Naturhendelse annet skred", 10101: "Naturhendelse vind", 10102: "Naturhendelse flom", 10103: "Naturhendelse annen"}
WILDFIRES = {10165: "Brann i gress- eller innmark", 10167: "Brann i skog- eller utmark"}

SPLIT = "Kommunen er berørt av en deling. Kilden fører skadene fra før delingen samlet, så tallet kan ikke vises for kommunen alene."
MERGED = "Kilden fører en del av skadene på et tidligere kommunenummer. Summen for dagens kommune er derfor ikke vist."
GAP = "Finans Norges tall for vannskader mangler for flere av årene i denne kommunen. En sum ville blitt for lav og er ikke vist."
FEW = "Færre enn fem skader. Beløpet er ikke vist, fordi det kan gjelde enkeltpersoner."
NONE = "Finans Norge har ingen slike skader ført på kommunen."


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

    def heirs(self, old: str) -> tuple[set[str], bool]:
        """The kommuner of today that an old number went to, and whether it was only renumbered all the way."""
        codes, only_renumbered = {old}, True
        for day in sorted(self.changes):
            step = self.changes[day]
            after: set[str] = set()
            for code in codes:
                new = step.get(code, {code})
                new = {code} if code in new else new  # a border was moved; the kommune is still there
                only_renumbered &= len(new) == 1 and all(code == n or sum(n in v for v in step.values()) == 1 for n in new)
                after |= new
            codes = after
        return codes & self.now, only_renumbered


# Finans Norge

def _query(columns: Iterable[str], measures: Iterable[str], after: int, model: int) -> dict[str, Any]:
    of = {"Expression": {"SourceRef": {"Source": "f"}}}
    select = [{"Column": {**of, "Property": c}, "Name": c} for c in columns] + [{"Measure": {**of, "Property": m}, "Name": m} for m in measures]
    where = {"Comparison": {"ComparisonKind": 1, "Left": {"Column": {**of, "Property": "aar"}}, "Right": {"Literal": {"Value": f"{after}L"}}}}
    command = {"Query": {"Version": 2, "From": [{"Name": "f", "Entity": TABLE, "Type": 0}], "Select": select, "Where": [{"Condition": where}]},
               "Binding": {"Primary": {"Groupings": [{"Projections": list(range(len(select)))}]},
                           "DataReduction": {"DataVolume": 3, "Primary": {"Window": {"Count": 30000}}}, "Version": 1}}
    return {"version": "1.0.0", "queries": [{"Query": {"Commands": [{"SemanticQueryDataShapeCommand": command}]}, "QueryId": ""}],
            "cancelQueries": [], "modelId": model}


def table(answer: dict[str, Any]) -> list[list[Any]]:
    """The rows of a Power BI answer. It leaves out what repeats from the row above (R), says what is empty (Ø), and looks texts up in lists."""
    try:
        shape = answer["results"][0]["result"]["data"]["dsr"]["DS"][0]
        lists, packed = shape.get("ValueDicts", {}), shape["PH"][0]["DM0"]
    except (KeyError, IndexError, TypeError) as error:
        raise SourceError(f"Finans Norge's report did not answer the question: {json.dumps(answer)[:300]}") from error
    if not shape.get("IC") or shape.get("RT"):
        raise SourceError("Finans Norge's report gave only a part of the rows")
    out: list[list[Any]] = []
    columns: list[dict[str, Any]] = []
    for one in packed:
        columns = one.get("S", columns)
        given, repeated, empty, row = iter(one.get("C", [])), one.get("R", 0), one.get("Ø", 0), []
        for i, column in enumerate(columns):
            value = out[-1][i] if repeated >> i & 1 else None if empty >> i & 1 else next(given)
            if not repeated >> i & 1 and "DN" in column and isinstance(value, int):
                value = lists[column["DN"]][value]
            row.append(value)
        out.append(row)
    return out


def _gaps(claims: dict[str, dict[int, float]], years: range) -> set[str]:
    """Kommuner where three years in a row have under a fifth of the claims that the other years give reason to expect."""
    out = set()
    for code, by in claims.items():
        for first in years[:-2]:
            inside = sum(by.get(y, 0) for y in range(first, first + 3))
            expected = 3 * (sum(by.values()) - inside) / (len(years) - 3)
            if expected >= 10 and inside < 0.2 * expected:
                out.add(code)
    return out


def _finans(get: Get, numbers: Callable[[int], Numbers]) -> tuple[list[str], list[Measure], list[Row], dict[str, Any], Numbers]:
    page = get(PAGE).decode("utf-8", "replace")
    link = re.search(r"https://app\.powerbi\.com/view\?r=([\w-]+)", page)
    if not link:
        raise SourceError("Finans Norge's page no longer has the report")
    key = json.loads(base64.urlsafe_b64decode(link[1] + "=" * (-len(link[1]) % 4)))["k"]
    about, ask, head = f"{POWERBI}/{key}/modelsAndExploration?preferReadOnlySession=true", f"{POWERBI}/querydata?synchronous=true", {"X-PowerBI-ResourceKey": key}
    report = _json(get, about, headers=head)
    model, sections = report["models"][0], report["exploration"]["sections"]
    text = json.dumps(report, ensure_ascii=False)
    since = re.search(r'"Property":"aar"\}\},"Right":\{"Literal":\{"Value":"(\d{4})L"', sections[0].get("filters") or "")
    price = re.search(r"KPI-Justert \((\d{4})\)", text)
    if not since or not price:
        raise SourceError("Finans Norge's report no longer says which years it shows, or which year's prices")
    after = int(since[1])
    amounts = ("Total Claims", "Total Amount Real (NOK)")

    by_year = table(_json(get, ask, _query(("aar", "kommunenummer_gjeldende", "skadetype"), amounts, after, model["id"]), head))
    by_number = table(_json(get, ask, _query(("kommunenummer", "kommunenummer_gjeldende", "skadetype"), amounts, after, model["id"]), head))
    years = range(after + 1, max(r[0] for r in by_year) + 1)
    if {r[0] for r in by_year} != set(years) or len(years) < 5:
        raise SourceError("Finans Norge's report does not have every year it says it shows")
    kinds = {r[2] for r in by_number}
    if kinds != {*NATURE, *WATER, *OTHER}:
        raise SourceError(f"Finans Norge's kinds of damage are not the ones known: {sorted(kinds)}")
    klass = numbers(years[0])

    def nature(kind: str) -> str:
        return "nature" if kind in NATURE else kind

    kroner: dict[tuple[str, str], float] = defaultdict(float)   # (nature or a kind of water damage, kommune)
    claims: dict[tuple[str, str], float] = defaultdict(float)
    per_kind: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    water: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    marks: dict[tuple[str, str], str] = {}
    everything: dict[str, float] = defaultdict(float)
    nowhere: dict[str, float] = defaultdict(float)
    before: dict[str, float] = defaultdict(float)               # kroner for damage by nature, per number as first written
    for number, current, kind, count, amount in by_number:
        measure, count, amount = nature(kind), float(count or 0), float(amount or 0)
        everything[measure] += amount
        old, code = f"{number or 0:04d}", f"{current or 0:04d}"
        if measure == "nature":
            before[old] += amount
        if code not in klass.now:
            heirs, only_renumbered = klass.heirs(code)
            if not heirs or code == "9999":
                nowhere[measure] += amount
                continue
            if not only_renumbered or len(heirs) != 1:
                marks.update({(measure, h): MERGED for h in heirs})
                continue
            code = heirs.pop()
        kroner[measure, code] += amount
        claims[measure, code] += count
        if measure == "nature":
            per_kind[code][kind] += amount
    for year, current, kind, count, _ in by_year:
        if kind in WATER:
            water[f"{current or 0:04d}"][year] += float(count or 0)
    for measure, total in everything.items():
        if nowhere[measure] > (0.02 if measure == "nature" else 0.25) * total:
            raise SourceError(f"Finans Norge's report leaves too much on no kommune: {measure}")

    split: set[str] = set()
    for old, amount in before.items():
        heirs = klass.heirs(old)[0] if old not in klass.now else set()
        # Under one percent of what every part has is no reason to hide the figure (Stokke, split in 2017).
        if len(heirs) > 1 and any(amount > 0.01 * kroner["nature", h] for h in heirs):
            split |= heirs
    gaps = _gaps(water, years) & klass.now
    marks.update({(w, h): GAP for h in gaps for w in WATER})
    marks.update({(m, h): SPLIT for h in split for m in ("nature", *WATER)})

    period, span = f"{years[0]}-01-01/{years[-1]}-12-31", f"{years[0]}–{years[-1]}"
    limits = (f"Dette er det forsikringsselskapene har betalt til alle som eier bygninger og innbo i kommunen, ikke kommunens egen kostnad. Beløpet er i {price[1]}-kroner. "
              "Egenandeler, veier, ledninger og skader som ikke er forsikret, er ikke med.")
    loose = {k: round(100 * nowhere[k] / everything[k]) for k in WATER}
    placed = " Omtrent {} prosent av beløpet i landet er ikke ført på noen kommune, så tallet kan være for lavt."
    gone = "Noen kommuner har ikke tall, fordi kilden mangler flere år eller ikke skiller etter en kommunedeling."
    common = {"topic": "hazard", "basis": "registered", "publisher": "Finans Norge og Norsk Naturskadepool", "page": PAGE, "covers": gone}
    measures = [
        Measure(id="finans-naturskade-erstatning", label=f"Forsikringsutbetalinger etter naturskader {span}", unit="kroner",
                asked="Total Amount Real (NOK), kategori Naturskader: storm, stormflo, flom, skred og jordskjelv", note=limits + " Én stor hendelse kan stå for det meste.", **common),
        Measure(id="finans-naturskade-antall", label=f"Forsikringsskader etter naturskader {span}", unit="skader",
                asked="Total Claims, kategori Naturskader: storm, stormflo, flom, skred og jordskjelv",
                note="Antall skader på bygninger og innbo som er meldt til forsikringsselskapene. Tallet er beregnet av kilden og er her rundet av.", **common),
        Measure(id="finans-naturskade-dyreste", label=f"Naturskaden som har kostet forsikringsselskapene mest {span}",
                asked="Fordeling av erstatning etter skadetype: skadetypen med høyest Total Amount Real (NOK) i kategorien Naturskader",
                note=f"Gjelder utbetalinger for bygninger og innbo i {price[1]}-kroner. Kilden oppgir beløp per skadetype; vi har plukket ut den største.", **common),
        Measure(id="finans-vann-utenfra-erstatning", label=f"Forsikringsutbetalinger etter vann inn i bygninger utenfra {span}", unit="kroner",
                asked="Total Amount Real (NOK), skadetype Vannintrenging utenfra", note=limits + placed.format(loose[OUTSIDE]), **common),
        Measure(id="finans-avlop-erstatning", label=f"Forsikringsutbetalinger etter stopp og tilbakeslag i avløp {span}", unit="kroner",
                asked="Total Amount Real (NOK), skadetype Stopp i avløp. Tilbakeslag",
                note=limits + " Årsaken kan være regn, men også tette rør i eller utenfor bygningen." + placed.format(loose[SEWER]), **common),
    ]
    rows: list[Row] = []

    def add(ident: str, measure: str, pick: Callable[[str], dict[str, Any]]) -> None:
        for code in sorted(klass.now):
            mark = marks.get((measure, code)) or (NONE if not claims.get((measure, code)) else None)
            rows.append(Row(ident, code, period, **({"mark": mark} if mark else pick(code))))

    def money(measure: str) -> Callable[[str], dict[str, Any]]:
        return lambda code: {"mark": FEW} if round(claims[measure, code]) < 5 else {"value": round(kroner[measure, code])}

    add("finans-naturskade-erstatning", "nature", money("nature"))
    add("finans-naturskade-antall", "nature", lambda code: {"value": round(claims["nature", code])})
    add("finans-naturskade-dyreste", "nature", lambda code: {"mark": FEW} if round(claims["nature", code]) < 5 else {"text": NATURE[max(per_kind[code], key=lambda k: per_kind[code][k])]})
    add("finans-vann-utenfra-erstatning", OUTSIDE, money(OUTSIDE))
    add("finans-avlop-erstatning", SEWER, money(SEWER))
    notes = {"finans_updated": model.get("LastRefreshTime"), "finans_price_year": int(price[1]), "finans_total_kroner": {k: round(v) for k, v in sorted(everything.items())},
             "finans_on_no_kommune_kroner": {k: round(v) for k, v in sorted(nowhere.items())}, "finans_split": sorted(split), "finans_water_gaps": sorted(gaps)}
    return [PAGE, about, ask], measures, rows, notes, klass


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
        note="Snøskred, steinsprang, jordskred og andre skred som noen har registrert, de fleste langs vei. Databasen er ikke fullstendig. "
             "Null betyr at ingen er registrert, ikke at ingen har gått. Skred uten kjent tidspunkt er ikke med.")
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
        heirs = klass.heirs(code)[0]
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


def _get(address: str, data: bytes | None = None, headers: dict[str, str] | None = None) -> bytes:
    return http_bytes(address, 90.0, data, headers)


def read(get: Get = _get, today: date | None = None) -> Found:
    today = today or date.today()
    last = today.year - (1 if today.month > 3 else 2)  # the last year that has had time to be reported
    asked, measures, rows, notes, klass = _finans(get, lambda since: Numbers(get, today, min(since, last - 9)))
    for part in (_nve, _bris):
        more = part(get, klass, last)
        asked, measures, rows, notes = asked + more[0], measures + more[1], rows + more[2], {**notes, **more[3]}
    return Found(
        source="damage", read_from=[*asked, *klass.asked],
        licence="NVE og DSB: Norsk lisens for offentlige data (NLOD). Finans Norge: ingen lisens er oppgitt",
        licence_verified=False,
        licence_evidence="Read 2026-12-24. NVE: NLOD 2.0 on the dataset's page at kartkatalog.geonorge.no. DSB: NLOD under Opphavsrett on brannstatistikk.no. "
                         "Finans Norge: no licence and no terms for reuse found on the page or in its report, so the whole is not marked as verified.",
        attribution="Kilder: Finans Norge og Norsk Naturskadepool; Norges vassdrags- og energidirektorat (NVE); Direktoratet for samfunnssikkerhet og beredskap (DSB), brannstatistikk.no.",
        measures=measures, rows=rows, notes=notes)
