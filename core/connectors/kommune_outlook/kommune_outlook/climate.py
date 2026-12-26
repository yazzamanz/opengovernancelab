"""What Norsk klimaservicesenter (KSS) expects of the climate in each kommune, from its climate profiles per kommune.

KSS publishes one profile per kommune as a web page. The page is filled from one JSON answer per kommune, which is read here; that
interface has no documentation, so every answer is checked against the shape and the words it had on 24 December 2026.

* The figures are computed with climate models for one high emission scenario (SSP3-7.0), chosen by the precautionary principle. They
  are neither a forecast for a given year nor something that has been measured.
* KSS says the profiles are a basis for planning, and that single cases may need more detailed local knowledge.
* A climate allowance ("klimapåslag") is advice on how much to add to today's design value. It is the same rule over large areas and
  says nothing about how exposed the kommune is. KSS gives no allowance for drought, slides or waves.
* The sea is in the profile only where the kommune has a coast.

A figure that is one number becomes a value. Where KSS gives a span or words, its own text is kept.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, NamedTuple

from . import common
from .common import Found, Measure, Row, SourceError, Tie, http_json

API = "https://api.kverna.met.no/kommune"
SITE = "https://klimaservicesenter.no/kss/klimaprofiler"
PAGE = f"{SITE}/kommunevise-klimaprofiler"
ALLOWANCES = "https://klimaservicesenter.no/kss/laer-mer/klimapaslag"
AT_ONCE = 4
KEPT_DAYS = 7   # the site is built many times a day and these figures change every few years: 358 requests a week, not in every build
# What the state's guidelines ask the kommune to do with these figures. They bear on every kommune and on all the figures, so they name no
# answer and stand on the first measure alone.
GUIDELINES, CHAPTER = "FOR-2024-12-20-3359", "kap5.3"
ASKS = tuple(Tie("law", quote, GUIDELINES, CHAPTER) for quote in (
    "Når konsekvensene av klimaendringene vurderes, skal høye alternativer fra nasjonale klimaframskrivninger legges til grunn.",
    "I planstrategien skal det gjøres en vurdering av om hensynet til et endret klima innebærer et behov for oppheving eller revisjon av gjeldende planer."))
SCHEMA = "klimaprofil-v1"

NOW, END, SEA_END = "1991-2020", "2071-2100", "2100"
CENTURY = "mot slutten av århundret"    # where KSS gives no years
HIGH = "Beregnet for et høyt utslippsscenario."
COAST = "Bare kommuner med kyst. Klimaprofilen har ikke tall for havnivå for de andre."
AROUND = "Gjelder vanligvis høydelaget rundt kommunesentrum og kan være annerledes høyere opp."
SURGE = "Høyde i centimeter over dagens nullnivå i kart (NN2000), med klimapåslag. Bølger er ikke med. Spennet viser at nivået varierer langs kysten i kommunen."

RAIN, FLOOD, SURGE_200, SURGE_UPPER, SEA, HEAVY, WETTER, WARMER, SLIDES, DROUGHT, SNOW = (f"climate-{i}" for i in (
    "rain-allowance", "flood-allowance", "storm-surge-200", "storm-surge-upper", "sea-level", "heavy-rain-days", "precipitation", "temperature",
    "landslide", "drought", "snow-season"))


class Shown(NamedTuple):
    section: str              # the section's id in the answer
    slug: str                 # the same section's address on the page
    label: str
    asked: str                # KSS's words
    note: str
    unit: str | None = None
    covers: str | None = None


SHOWN = {
    RAIN: Shown("stormwater", "overvann", "Klimapåslag for kraftig nedbør", "Klimapåslag for kraftig nedbør: Anbefalt påslag for å hensynta hyppigere og mer intenst styrtregn",
                "Så mye bør dagens tall for kraftig regn økes når overvann planlegges. Likt i hele landet: 40 % for regn under tre timer som ventes hvert 50. år eller "
                "sjeldnere, ellers 30 %. Ny anbefaling fra 2. desember 2026."),
    FLOOD: Shown("riverFlood", "flom", "Klimapåslag for flom", "Klimapåslag for flom: Anbefalt klimapåslag for å ta hensyn til at flomstørrelsen øker",
                 "Så mye bør dagens beregnede flom i elver og bekker økes. Hvilket av tallene som gjelder, avhenger av elva; 40 % vurderes der den reagerer raskt på "
                 "styrtregn. Ny anbefaling fra 2. desember 2026."),
    SURGE_200: Shown("seaLevel", "havniva", "Stormflo å planlegge vanlige bygg for", "Sikkerhetsklasse F2 – 200-års stormflo med klimapåslag", SURGE, covers=COAST),
    SURGE_UPPER: Shown("seaLevel", "havniva", "Stormflo å planlegge bygg som er avgjørende for beredskapen for",
                       "Øvre estimat for stormflo, med klimapåslag (byggverk som er avgjørende for nasjonal eller regional beredskap og krisehåndtering)", SURGE, covers=COAST),
    SEA: Shown("seaLevel", "havniva", "Havet stiger fram mot 2100",
               "Endringen i relativt havnivå er beregnet for et høyt utslippsscenario og gjelder for slutten av århundret (2100) sammenlignet med dagens havnivå (1996–2014).",
               f"{HIGH} Landhevingen er trukket fra. Usikkerheten er stor; spennet står på siden til Norsk klimaservicesenter.", "centimeter", COAST),
    HEAVY: Shown("precipitation", "nedbor", "Døgn med kraftig nedbør", "Døgn med kraftig nedbør: antall døgn per år med 20 mm nedbør eller mer, gitt et høyt utslippsscenario",
                 f"1991–2020 og beregnet for 2071–2100. {AROUND}", "dager per år"),
    WETTER: Shown("precipitation", "nedbor", "Økning i nedbør over året",
                  "Den relative endringen i årsnedbør er beregnet for et høyt utslippsscenario og gjelder for perioden mot slutten av århundret (2071–2100) sammenlignet med "
                  "dagens klima (1991–2020).", f"{HIGH} Sier ikke hvor mye de kraftigste regnskyllene øker.", "prosent"),
    WARMER: Shown("temperature", "temperatur", "Økning i gjennomsnittstemperatur",
                  "Endring i årsmiddeltemperatur er beregnet for et høyt utslippsscenario og gjelder for perioden mot slutten av århundret (2071–2100) sammenlignet med "
                  "dagens klima (1991–2020).", f"{HIGH} {AROUND}", "grader"),
    SLIDES: Shown("introduction", "", "Skred i et endret klima", "Skred: beregnet utvikling frem mot slutten av århundret, gitt et høyt utslippsscenario",
                  "En vurdering i ord av hva klimaet gjør med skredfaren. Den sier ikke hvor det kan gå skred; det står i NVEs kart."),
    DROUGHT: Shown("drought", "torke", "Tørke om sommeren", "Endring i tørkevarighet er beregnet for et høyt utslippsscenario",
                   f"{HIGH} Gjelder hvor lenge tørken varer, i 2041–2070 eller 2071–2100 mot 1991–2020."),
    SNOW: Shown("snow", "sno", "Skisesongen blir kortere", "Skisesongen forkortes med: Reduksjon i perioden med snødybde over ca. 25 cm",
                f"{HIGH} Månedene viser forskjellen mellom lavest og høyest i kommunen."),
}

# The words KSS uses beside each figure. Other words may mean another thing is shown, so they stop the run.
ALLOWANCE = {RAIN: ("30 eller 40 %",), FLOOD: ("20 eller 40 %", "0, 20 eller 40 %")}
RAIN_TABLE = [["Under 3 timer", "30 %", "40 %"], ["3–24 timer", "30 %", "30 %"]]
_UNSURE = "Klimaendringer kan påvirke skredfaren."
_WATER = "Flere vannutløste skred"
SLIDE_WORDS = {   # KSS's heading and the text under it, which is what is shown
    (_WATER, "Flere jord- og flomskred som følge av mer regn, og flere sørpeskred, særlig i høyereliggende områder"),
    (_WATER, "Flere jord- og flomskred som følge av mer regn"),
    (_WATER, "Flere sørpeskred, særlig i høyereliggende områder"),
    (_UNSURE, "Dette gjelder faren for steinskred og steinsprang, men effekten er usikker."),
    (_UNSURE, "Dette gjelder faren for fjellskred, steinskred og steinsprang, men effekten er usikker."),
    ("", "Klimaendringer har liten direkte påvirkning på kvikkleireskred, men kan stedvis gi indirekte effekt ved økt erosjon."),
    ("Flere snøskred i høyden", "Flere naturlig utløste skred i høyden, færre i lavlandet"),
}
DROUGHT_WORDS = ("Tørkeperiodene kan bli lengre.", "Ingen endring i tørkeperioder")
NO_SNOW = "Kort eller ingen skisesong"
LEVELS = {SURGE_200: r"Sikkerhetsklasse F2 – 200-års stormflo med klimapåslag", SURGE_UPPER: r"Øvre estimat for stormflo, med klimapåslag"}
_SPAN = r"\d+(?:,\d+)?(?:–\d+(?:,\d+)?)?"


def _plain(text: Any) -> str:
    """One kind of space, and none at the ends."""
    return " ".join(str(text or "").split())


def _number(text: str) -> float | int:
    value = float(text.replace("−", "-").replace(",", "."))
    return int(value) if value.is_integer() and "," not in text else value


def _slug(name: str) -> str:
    """A name in the address of KSS's page, made the way the page makes it: "Kárášjohka - Karasjok" is "karasjohka"."""
    name = re.sub(r"\s*\(.*\)$", "", name.split(" - ")[0]).strip().lower().translate(str.maketrans({"æ": "ae", "ø": "o", "å": "a"}))
    name = re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", name))
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-")


def _rows(profile: dict[str, Any], address: str) -> tuple[list[Row], str | None]:
    """One kommune's rows, and the models' span for the rise of the sea where there is a coast."""
    code = profile["municipalityId"]

    def expect(so: Any, what: str) -> Any:
        if not so:
            raise SourceError(f"{code}: {what} is not as it was when this was written")
        return so

    expect(profile.get("schemaVersion") == SCHEMA, "the schema")
    sections = {s["id"]: s["content"] for s in profile["sections"]}

    def indicator(section: str, name: str) -> tuple[str, str, str, str]:
        block = expect([c for c in sections.get(section, []) if c.get("type") == "keyIndicators"], f"the key figures of {section}")[0]
        one = expect([i for i in block["indicators"] if i["id"] == name], f"the key figure {name}")[0]
        return _plain(one["keyInfo"]), _plain(one["keyFigure"]), _plain(one["helpText"]), _plain(f"{block.get('title')} {block.get('caption')}")

    def body(section: str, words: str) -> str:
        return _plain(expect([c["body"] for c in sections[section] if words in (c.get("body") or "")], f"the text with «{words}»")[0])

    def change(name: str, help_text: str, years: str, unit: str) -> float | int:
        _, figure, words, about = indicator(name, name)
        expect(words == help_text and years in about and "høyt utslippsscenario" in about, f"what {name} is about")
        return _number(expect(re.fullmatch(rf"\+?([-−]?\d+(?:,\d+)?) {unit}", figure), f"the figure for {name}")[1])

    out: list[Row] = []

    def add(measure: str, period: str, **what: Any) -> None:
        out.append(Row(measure, code, period, url="/".join(filter(None, (address, SHOWN[measure].slug))), **what))

    for measure in (RAIN, FLOOD):
        name = SHOWN[measure].section
        title, figure, _, _ = indicator(name, name)
        expect(title == SHOWN[measure].label and figure in ALLOWANCE[measure], f"the allowance for {name}")
        add(measure, CENTURY, text=figure)
    expect(any([[_plain(x) for x in row] for row in c["rows"]] == RAIN_TABLE for c in sections["stormwater"] if "rows" in c), "the table of allowances for heavy rain")

    add(WARMER, END, value=change("temperature", "Økning i årlig gjennomsnittstemperatur", "(2071–2100) sammenlignet med dagens klima (1991–2020)", "°C"))
    add(WETTER, END, value=change("precipitation", "Økning i årlig nedbørmengde", "(2071–2100) sammenlignet med dagens klima (1991–2020)", "%"))

    days = expect([c for c in sections["precipitation"] if c.get("index") == "pr20mm"], "the days with heavy rain")[0]
    expect(_plain(days["shortDef"]) == "Minst 20 mm" and days["units"] == SHOWN[HEAVY].unit and len(days["numbers"]) == 3, "what the days with heavy rain are")
    for period, given in ((NOW, days["numbers"][0]), (END, days["numbers"][2])):
        given = expect(re.fullmatch(_SPAN, _plain(given)), "the number of days with heavy rain")[0]
        add(HEAVY, period, **({"text": f"{given} {days['units']}"} if "–" in given else {"value": _number(given)}))

    title, _, words, _ = indicator("introduction", "landslide")
    expect((title, words) in SLIDE_WORDS, "the words on slides")
    add(SLIDES, CENTURY, text=words if title in ("", _WATER) else f"{title.rstrip('.')}. {words}")
    title = indicator("drought", "drought")[0]
    expect(title in DROUGHT_WORDS, "the words on drought")
    add(DROUGHT, CENTURY, text=title.rstrip("."))

    title, figure, _, about = indicator("snow", "snow")
    if title == NO_SNOW and not figure:
        add(SNOW, END, text=NO_SNOW)
    else:
        expect(title == "Skisesongen forkortes med" and re.fullmatch(rf"(?:ca\. )?{_SPAN} måned(er)?", figure) and "(2071–2100)" in about, "the snow season")
        add(SNOW, END, text=figure)

    if "seaLevel" not in sections:
        return out, None
    rise = change("seaLevel", "Forventet økning i havnivå", "(2100) sammenlignet med dagens havnivå (1996–2014)", "cm")
    told = expect(re.search(r"forventes å stige med (-?\d+) cm \((-?\d+) cm – (-?\d+) cm\) fram mot 2100", body("seaLevel", "Forventet havnivåstigning")), "the rise of the sea")
    expect(int(told[1]) == rise, "the rise of the sea, given twice,")
    add(SEA, SEA_END, value=rise)
    levels = body("seaLevel", "anbefalte nivåene som følger")
    for measure, name in LEVELS.items():
        low, high = expect(re.search(rf"{name}: (\d+)–(\d+) cm", levels), "the levels for storm surge").groups()
        add(measure, SEA_END, text=f"{low} cm" if low == high else f"{low}–{high} cm")   # KSS writes "240–240 cm" where it is the same all along the coast
    return out, f"{told[2]}–{told[3]} cm"


def read(get: Callable[[str], Any] = http_json) -> Found:
    listed = sorted(k["municipalityId"] for k in get(API))
    if len(listed) != common.KOMMUNER or len(set(listed)) != len(listed):
        raise SourceError(f"{len(listed)} kommuner are listed, not {common.KOMMUNER}")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        profiles = list(pool.map(lambda code: get(f"{API}/{code}"), listed))
    if [p["municipalityId"] for p in profiles] != listed:
        raise SourceError("a profile is for another kommune than the one asked for")
    names = [_slug(p["municipalityName"]) for p in profiles]
    shared = {n for n, times in Counter(names).items() if times > 1}  # Herøy and Våler: the page adds the county
    rows: list[Row] = []
    spans: dict[str, str] = {}
    for profile, name in zip(profiles, names):
        at = f"{name}-i-{_slug(profile['countyName'])}" if name in shared else name
        found, span = _rows(profile, f"{SITE}/kommune/{at}")
        rows += found
        if span:
            spans[profile["municipalityId"]] = span
    return Found(
        source="climate", read_from=[API, f"{API}/{{kommunenummer}}"], licence=None, licence_verified=False,
        licence_evidence="No licence is stated on klimaservicesenter.no for the climate profiles, nor in the answer. MET Norway, which hosts them, says of its own data "
                         "'Data og produkter er lisensiert under norsk lisens for offentlige data (NLOD) og Creative Commons 4.0 BY Internasjonal' at "
                         "https://www.met.no/frie-meteorologiske-data/lisensiering-og-kreditering, but makes an exception for data from partners, and the profiles build "
                         "on NVE's and Kartverket's figures too (all read 2026-12-24).",
        attribution="Kilde: Norsk klimaservicesenter, kommunevise klimaprofiler",
        measures=[Measure(i, "climate", s.label, s.asked, "modelled", "Norsk klimaservicesenter", ALLOWANCES if i in ALLOWANCE else PAGE, s.unit, s.note, s.covers, ASKS if i == RAIN else ())
                  for i, s in SHOWN.items()],
        rows=rows,
        notes={
            "scenario": "Høyt utslippsscenario, SSP3-7.0",
            "use": {"url": PAGE, "quote": "Klimaprofilene er ment som et kunnskapsgrunnlag for planlegging, risikoutredninger og dimensjonering og som et hjelpemiddel for "
                                          "beslutningstakere og planleggere. For å hensynta klimarisiko vil det i enkeltsaker være behov for mer detaljert kunnskap på "
                                          "lokalt nivå enn det klimaprofilene gir."},
            "new_allowances": {"url": ALLOWANCES, "from": "2026-12-02", "quote": "Klimapåslag for flom fra NVE-rapport 18/2026 er oppdatert. De gjelder fra 2. desember 2026."},
            "sea_level_models_span": spans,   # the 17th to the 83rd percentile, for the rise by 2100
            "generated": dict(Counter(p["lastGenerated"][:10] for p in profiles)),
        },
    )
