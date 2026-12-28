"""Oil and gas from norskpetroleum.no, which Energidepartementet and Sokkeldirektoratet run together.

Each figure there is drawn from numbers that stand in the page itself, under a heading that says what they are. The heading says which years are history and which are the
publisher's forecast, or a line of the figure is called "Historisk". Where neither says so, nothing is taken.
"""

from __future__ import annotations

import json
import re
from typing import Any, NamedTuple

from public_services.http import SourceError

from .common import FORECAST, MEASURED, Found, Get, Series, page, words

SITE = "https://www.norskpetroleum.no"
PRODUCTION = f"{SITE}/produksjon-og-eksport/produksjonsprognoser/"
INCOME = f"{SITE}/okonomi/statens-inntekter/"
COSTS = f"{SITE}/okonomi/investeringer-og-driftskostnader/"
TERMS = f"{SITE}/bruk-av-innhold/"
LICENCE_WORDS = "kan brukes etter reglene i Norsk lisens for offentlige data (NLOD)"
DIRECTORATE, MINISTRY = "Sokkeldirektoratet", "Finansdepartementet"
VOLUME = "millioner Sm³ oljeekvivalenter"
UNDER_40_MJ = "Gass er regnet om til samme energiinnhold (40 MJ per Sm³)."

PRODUCTS = (("Olje", "oil", "Olje"), ("Gass (40 MJ)", "gas", "Gass"), ("NGL", "ngl", "Våtgass (NGL)"), ("Kondensat", "condensate", "Kondensat"))
PARTS = (("Reserver", "reserves", "Det som er vedtatt å hente ut"), ("Ressurser i felt", "fields", "Mer fra felt som er i drift"), ("Ressurser i funn", "discoveries", "Funn som ikke er bygd ut"),
         ("Uoppdagede ressurser", "undiscovered", "Olje og gass som ikke er funnet ennå"))
SPENDING = (("Investeringer", "investments", "Investeringer"), ("Driftskostnader", "operations", "Drift av feltene"), ("Leting", "exploration", "Leting"))


class Chart(NamedTuple):
    title: str
    says: str            # everything under the heading: the day, the years, the source
    updated: str
    years: list[int]
    axis: str
    lines: dict[str, list[float | None]]


def charts(body: bytes) -> list[Chart]:
    text = body.decode("utf-8")
    data = {m[1]: json.JSONDecoder().raw_decode(text, m.end())[0]["data"] for m in re.finditer(r"chartTableData\['(chartSection\d+)'\]\s*=\s*", text)}
    found = []
    for head in page(body).xpath("//div[contains(concat(' ', @class, ' '), ' chart-heading-container ')]"):
        named = head.xpath(".//a[@data-chart-id]/@data-chart-id")
        if not named or named[0] not in data:
            continue
        drawn: dict[str, Any] = data[named[0]]
        says = " ".join(words(p) for p in head.xpath("./p[not(contains(@class, 'actions'))]"))
        day = re.search(r"Oppdatert: (\d\d\.\d\d\.\d{4})", says)
        years = [int(y) for y in drawn["scale-x"]["values"]]
        lines = {" ".join(s["text"].split()): s["values"] for s in drawn["series"]}
        if not day or any(len(v) != len(years) for v in lines.values()):
            raise SourceError(f"a figure has another shape than before: {words(head)[:80]}")
        found.append(Chart(words(head.xpath("./h2")[0]), says, day[1], years, drawn["scale-y"]["label"]["text"], lines))
    return found


def one(found: list[Chart], title: str, publisher: str) -> Chart:
    same = [c for c in found if c.title.startswith(title)]
    if len(same) != 1 or not re.search(rf"Kilde: [^()]*{publisher}", same[0].says):
        raise SourceError(f"norskpetroleum.no: {len(same)} figures called {title} from {publisher}, not one")
    return same[0]


def line(chart: Chart, name: str) -> dict[int, float]:
    if name not in chart.lines:
        raise SourceError(f"{chart.title}: no line called {name}")
    return {y: v for y, v in zip(chart.years, chart.lines[name]) if v is not None}


def split(years: dict[int, float], last: int) -> tuple[tuple[int, float, str], ...]:
    return tuple((y, v, MEASURED if y <= last else FORECAST) for y, v in sorted(years.items()))


def _unit(chart: Chart, starts: str) -> None:
    if not chart.axis.startswith(starts):
        raise SourceError(f"{chart.title}: the unit is {chart.axis}, not {starts}")


def production(body: bytes) -> list[Series]:
    found = charts(body)
    by_product, by_part = one(found, "Historisk og forventet produksjon i Norge", DIRECTORATE), one(found, "Produksjonshistorikk og prognose fordelt på modenhet av ressursene", DIRECTORATE)
    _unit(by_part, "Millioner Sm³ o.e.")
    was = line(by_part, "Historisk")
    last = max(was)                       # the first figure does not say where history ends; the second, on the same page and of the same day, does
    parts = {key: line(by_part, name) for name, key, _ in PARTS}
    ahead = {y: round(sum(p.get(y, 0) for p in parts.values()), 1) for y in by_part.years if y > last}
    products = {key: line(by_product, name) for name, key, _ in PRODUCTS}
    added = {y: sum(p.get(y, 0) for p in products.values()) for y in was}
    if by_product.updated != by_part.updated or set(ahead) & set(was) or min(ahead) != last + 1 or any(abs(added[y] - v) > 1 for y, v in was.items()) \
            or any(set(parts[key]) != set(ahead) for key in ("reserves", "fields", "discoveries")):   # what is not found yet has no bar in the first years
        raise SourceError("norskpetroleum.no: the two figures of production do not fit each other")
    same = {"sector": "oil_gas", "unit": VOLUME, "publisher": DIRECTORATE, "page": PRODUCTION, "edition": f"oppdatert {by_part.updated}"}
    return [
        Series("oil-gas-total", group="oil-gas-total", title="Olje og gass i alt", values=split({**was, **ahead}, last), note=UNDER_40_MJ,
               summed="Anslaget er summen av de fire delene Sokkeldirektoratet viser. Vi har lagt dem sammen.", **same),
        *(Series(f"oil-gas-ahead-{key}", group="oil-gas-parts", title=title, values=split(parts[key], last), note=f"Sokkeldirektoratet kaller dette «{name}».", **same) for name, key, title in PARTS),
        *(Series(f"oil-gas-{key}", group="oil-gas-products", title=title, values=split(products[key], last), note=UNDER_40_MJ if key == "gas" else None, **same) for _, key, title in PRODUCTS),
    ]


def income(body: bytes) -> list[Series]:
    chart = one(charts(body), "Statens netto kontantstrøm fra petroleumsvirksomheten", MINISTRY)
    prices = re.search(r"faste (\d{4})-kroner", chart.says)
    if not prices or "Realisert" not in chart.says:
        raise SourceError(f"{chart.title}: the text no longer says that the figures are what came in, in fixed prices")
    flow = line(chart, "Statens netto kontantstrøm")
    tree = page(body)
    tables = [t for t in tree.iter("table") if "Statens netto kontantstrøm" in words(t)]
    if len(tables) != 1:
        raise SourceError(f"{INCOME}: {len(tables)} tables with the forecast, not one")
    before, after = words(tables[0].getprevious()), words(tables[0].getnext())
    if not before.startswith("Anslag på statens netto kontantstrøm") or "mrd. kroner, nominelt" not in before or not after.startswith(f"(Kilde: {MINISTRY}"):
        raise SourceError(f"{INCOME}: the table of the forecast has another heading or source than before")
    rows = {words(r[0]): [words(c) for c in r[1:]] for r in tables[0].iter("tr")}
    ahead = {int(y): float(v.replace(" ", "").replace(",", ".")) for y, v in zip(rows[""], rows["Statens netto kontantstrøm"], strict=True)}
    if min(ahead) <= max(flow):
        raise SourceError(f"{INCOME}: a year is both history and forecast")
    return [
        Series("oil-gas-state-income", "oil_gas", "oil-gas-income", "Staten fikk inn fra olje og gass", f"milliarder kroner, {prices[1]}-priser", f"{MINISTRY} og Statistisk sentralbyrå", INCOME,
               split(flow, max(flow)), edition=f"oppdatert {chart.updated}", note="Skatt, avgifter, statens egne andeler i feltene og utbytte fra Equinor, etter at utgiftene er trukket fra."),
        Series("oil-gas-state-income-ahead", "oil_gas", "oil-gas-income-ahead", "Staten venter å få inn fra olje og gass", "milliarder kroner, priser det året", MINISTRY, INCOME,
               split(ahead, 0), edition=re.sub(rf"^\(Kilde: {MINISTRY}, |\)$", "", after), note="Prisene er ikke de samme som i tallene for årene før, så de to kan ikke settes rett ved siden av hverandre."),
    ]


def costs(body: bytes) -> list[Series]:
    chart = one(charts(body), "Totalkostnader fordelt på kategori", DIRECTORATE)
    said, prices = re.search(r"Historiske tall for (\d{4})-(\d{4}) og prognose for (\d{4})-(\d{4})", chart.says), re.fullmatch(r"Milliarder NOK \((\d{4})\)", chart.axis)
    if not said or not prices or [int(said[1]), int(said[4])] != [chart.years[0], chart.years[-1]] or int(said[3]) != int(said[2]) + 1:
        raise SourceError(f"{chart.title}: the years or the unit are not said as before")
    return [Series(f"oil-gas-{key}", "oil_gas", "oil-gas-costs", title, f"milliarder kroner, {prices[1]}-priser", DIRECTORATE, COSTS, split(line(chart, name), int(said[2])), edition=f"oppdatert {chart.updated}",
                   note=f"Sokkeldirektoratet sier at tallene er historiske til og med {said[2]}, og prognose fra {said[3]}.") for name, key, title in SPENDING]


def read(get: Get) -> Found:
    series = [*production(get(PRODUCTION)), *income(get(INCOME)), *costs(get(COSTS))]
    stated = LICENCE_WORDS in words(page(get(TERMS))).replace(" .", ".")
    return Found("norskpetroleum", (PRODUCTION, INCOME, COSTS, TERMS), "Kilde: Norskpetroleum.no, som Energidepartementet og Sokkeldirektoratet driver sammen", "NLOD" if stated else None, stated,
                 f"{TERMS} says: «{LICENCE_WORDS}»" if stated else f"{TERMS} no longer says what it said about the licence", tuple(series))
