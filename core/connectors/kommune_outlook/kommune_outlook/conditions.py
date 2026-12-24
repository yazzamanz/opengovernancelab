"""Water, sewage and work in every kommune, from Statistics Norway's open tables (SSB, PxWebApi v2).

One request per table and two to SSB's list of kommuner, nine in all. The figures are SSB's own; nothing is computed here. Water,
sewage, care and school are what each kommune reported to KOSTRA or what registers hold; commuting and sick leave are counted from
registers.

What it does not say: sick leave is that of the people who live in the kommune, whoever employs them, not of the kommune's own staff
(SSB has no table of that per kommune). SSB has no figure for reserve water supply or for unfilled positions per kommune.

Two traps in the tables. A kommune has a row under its old number too, and in some tables (commuting, sick leave) SSB writes 0 and not
"." for the years when a number was not in use; so each period is read under the number valid in that period, and only there. And the
newest year may stand in a table before its figures do; a period with figures for less than a quarter of the kommuner is not used.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import product
from typing import Any
from urllib.parse import quote

from .common import Found, Measure, Row, SourceError, http_json

TABLES = "https://data.ssb.no/api/pxwebapi/v2/tables/"
KLASS = "https://data.ssb.no/api/klass/v1/classifications/131/"
FEWEST = 300  # kommuner in SSB's list; fewer means that the list was not whole
KEEP = 5  # periods per measure: the newest, and the four years before it
KOSTRA, COUNTRY = "KOKkommuneregion0000", "EAK"
# https://www.ssb.no/diverse/standardtegn-i-tabeller, read 2026-12-24, in short.
MARKS = {".": "Ikke mulig å oppgi tall (SSB)", "..": "Tallgrunnlag mangler (SSB)", ":": "Vises ikke av hensyn til personvernet (SSB)"}
SPLIT = "Kommunen fikk nye grenser ved en deling eller sammenslåing etter dette. SSB har ikke tall for dagens kommune i denne perioden."


@dataclass(frozen=True)
class Series:
    """One measure and where it stands: the table, the column, and the fixed choices. SSB sums women and men where that is left out."""
    measure: Measure
    table: str
    column: str
    region: str = KOSTRA
    country: str | None = COUNTRY
    fixed: tuple[tuple[str, str], ...] = ()
    beside: tuple[str, ...] = ()  # columns the reader meets next to it at `url`: the rest of the same whole


def _series(table: str, column: str, id: str, topic: str, label: str, asked: str, unit: str, note: str, **where: Any) -> Series:
    return Series(Measure(f"ssb-{id}", topic, label, asked, "registered", "Statistisk sentralbyrå (SSB)", f"https://www.ssb.no/statbank/table/{table}", unit, note), table, column, **where)


_FEE = "Årsgebyret for en vanlig bolig på 120 kvadratmeter, uten merverdiavgift. Det kommunen faktisk tar, kan være annerledes for boliger med vannmåler."
_RENEWED = "Gjennomsnitt for de siste tre årene. Med 1 prosent i året tar det hundre år å fornye hele nettet. Tallet sier ikke hvor mye nettet trenger."
SERIES = (
    _series("11791", "KOSVREGLekkVann0000", "water-leakage", "water", "Drikkevann som lekker ut", "Andel av total kommunal vannleveranse til lekkasje (prosent)", "prosent",
            "Andel av vannet i det kommunale nettet som går tapt på veien. Lekkasje er vanskelig å måle, så kommunens tall kan være et anslag. Samme tall flere år på rad kan være et gammelt anslag."),
    _series("11791", "KOSVREGfornyetle0001", "water-pipes-renewed", "water", "Vannledninger fornyet per år", "Andel fornyet kommunalt ledningsnett, gjennomsnitt for siste tre år (prosent)", "prosent", _RENEWED),
    _series("11789", "KOSAVLOPtilknikk0003", "sewage-demands-not-met", "water", "Innbyggere der rensekravene for avløp ikke er oppfylt",
            "Andel innbyggere tilknyttet anlegg der rensekrav ikke er oppfylt (prosent)", "prosent",
            "Andel av innbyggerne som er knyttet til et avløpsanlegg. Resten er knyttet til anlegg som oppfyller kravene, eller som ikke kan vurderes. Mangler tallet, betyr det ikke at kravene er oppfylt.",
            beside=("KOSAVLOPtilknopp0000", "KOSAVLOPtilknukj0004")),
    _series("11789", "KOSAVLOPFornysis0000", "sewage-pipes-renewed", "water", "Avløpsledninger fornyet per år", "Andel fornyet kommunalt spillvannsnett, gjennomsnitt for siste tre år (prosent)", "prosent", _RENEWED),
    _series("12842", "KOSaarsgebyrvann0000", "water-fee", "water", "Årsgebyr for vann", "Årsgebyr for vannforsyning - ekskl. mva. (kr)", "kroner", _FEE),
    _series("12842", "KOSaarsgebyravlo0000", "sewage-fee", "water", "Årsgebyr for avløp", "Årsgebyr for avløpstjenesten - ekskl. mva. (kr)", "kroner", _FEE),
    _series("11616", "Utpendlere", "commuting-out", "work", "Bor i kommunen og jobber i en annen", "Personer som pendler ut av regionen", "personer",
            "Sysselsatte 15–74 år i 4. kvartal. Bygger på registrert bosted og arbeidssted, og sier ikke hvor ofte de reiser eller om de jobber hjemmefra.",
            region="Region", country=None, fixed=(("Alder", "15-74"),), beside=("Bosatt", "Innpendlere", "Arbeidssted")),
    _series("12449", "Sykefraversprosent", "sick-leave", "work", "Legemeldt sykefravær blant innbyggere i jobb", "Sykefraværsprosent (legemeldt)", "prosent",
            "Gjelder alle lønnstakere som bor i kommunen, uansett arbeidsgiver. Det er ikke sykefraværet blant kommunens egne ansatte. Egenmeldt fravær er ikke med.",
            region="Region", country="0", fixed=(("Kjonn", "0"), ("NACE2007", "00-99"))),
    _series("12209", "KOSandelmhelseut0000", "care-staff-with-health-education", "work", "Omsorgsårsverk med helseutdanning", "Andel brukerrettede årsverk med helsefaglig utdanning i omsorgstjenesten (prosent)", "prosent",
            "Gjelder årsverk i direkte arbeid med brukerne. Tallet sier ikke hvor mange stillinger som står tomme."),
    _series("12282", "KOSandlarergrsk0000", "teachers-60-and-over", "work", "Lærere i grunnskolen som er 60 år eller eldre", "Lærere (prosent), 60 år og eldre", "prosent",
            "Viser hvor mange som nærmer seg pensjonsalder. I små kommuner kan én lærer flytte tallet mye. SSB tok i bruk en ny yrkesinndeling i 2025.",
            fixed=(("KOKkjoenn0000", "0"), ("KOKaldgrsk0000", "04"))),
)
# SSB's own name for a column or a choice, where it is not the whole of `asked`: checked, so that a code given a new meaning stops the source.
NAMES = {"KOSandlarergrsk0000": "Lærere (prosent)", "04": "60 år og eldre", "00-99": "Alle næringer", "15-74": "15-74 år", "0": ("Begge kjønn", "Hele landet"), "EAK": "Landet",
         "KOSAVLOPtilknopp0000": "Andel innbyggere tilknyttet anlegg der rensekrav er oppfylt (prosent)",
         "KOSAVLOPtilknukj0004": "Andel innbyggere tilknyttet anlegg der oppfyllelse av rensekrav ikke kan vurderes (prosent)",
         "Bosatt": "Sysselsatte personer bosatt i regionen", "Innpendlere": "Personer som pendler inn i regionen", "Arbeidssted": "Sysselsatte personer med arbeidssted i regionen"}


def _query(table: str, form: str, choices: list[tuple[str, str]]) -> str:
    said = [("lang", "no"), *([("outputFormat", "html"), ("outputFormatParams", "IncludeTitle")] if form == "html" else [("outputFormat", form)]), *choices]
    return f"{TABLES}{table}/data?" + "&".join(f"{quote(k, safe='')}={quote(v, safe=',*()')}" for k, v in said)


def _choices(s: Series, region: str, columns: list[str], period: str) -> list[tuple[str, str]]:
    return [(f"valueCodes[{k}]", v) for k, v in ((s.region, region), *s.fixed, ("ContentsCode", ",".join(columns)), ("Tid", period))]


def shown_at(s: Series, region: str, period: str) -> str:
    """The address of this one figure at SSB, as a page a person can open (the same idea as ``ogl_publish.ssbexact``)."""
    return _query(s.table, "html", _choices(s, region, [s.column, *s.beside], period))


def _asked() -> dict[str, tuple[Series, str]]:
    """One request per table, with every column that is used from it. The periods asked for reach a little further back than is kept."""
    out = {}
    for table in dict.fromkeys(s.table for s in SERIES):
        of = [s for s in SERIES if s.table == table]
        columns = list(dict.fromkeys(c for s in of for c in (s.column, *s.beside)))
        out[table] = of[0], _query(table, "json-stat2", _choices(of[0], "*", columns, "top(24)" if table == "12449" else f"top({KEEP + 2})"))
    return out


class Table:
    """SSB's answer (JSON-stat2), refused when it is not whole or a code no longer means what it did."""

    def __init__(self, table: str, answer: Any, s: Series):
        self.table = table
        if not isinstance(answer, dict) or answer.get("class") != "dataset" or not str(answer.get("label", "")).startswith(f"{table}:"):
            raise SourceError(f"SSB table {table}: the answer is not that table")
        self.axes, self.names = [], {}
        for variable in answer["id"]:
            category = answer["dimension"][variable]["category"]
            index = category["index"]
            self.axes.append((variable, list(index) if isinstance(index, list) else sorted(index, key=index.get)))
            self.names[variable] = category.get("label") or {}
        cells = list(product(*(codes for _, codes in self.axes)))
        if {v for v, _ in self.axes} != {s.region, "ContentsCode", "Tid", *(k for k, _ in s.fixed)} or not isinstance(answer.get("value"), list) or len(answer["value"]) != len(cells):
            raise SourceError(f"SSB table {table}: other variables or another number of figures than asked for")
        status = answer.get("status") or {}
        marks = {int(i): m for i, m in (enumerate(status) if isinstance(status, list) else status.items())}
        order = [[v for v, _ in self.axes].index(v) for v in (s.region, "ContentsCode", "Tid")]
        # A figure or SSB's mark, by region, column and period; the fixed choices have one code each.
        self.cells = {tuple(cell[i] for i in order): (value, marks.get(n)) for n, (cell, value) in enumerate(zip(cells, answer["value"]))}
        if len(self.cells) != len(cells):
            raise SourceError(f"SSB table {table}: more than one figure for a kommune, a column and a period")
        self.periods = sorted(dict(self.axes)["Tid"])
        self.updated = str(answer.get("updated") or "")[:10]

    def check_name(self, variable: str, code: str, expected: str | tuple[str, ...]) -> None:
        name = " ".join(str(self.names.get(variable, {}).get(code)).split())
        if name not in ((expected,) if isinstance(expected, str) else expected):
            raise SourceError(f"SSB table {self.table}: {variable} {code} is now {name!r}, not {expected!r}")

    def at(self, region: str, column: str, period: str) -> tuple[float | int | None, str | None]:
        if (region, column, period) not in self.cells:
            raise SourceError(f"SSB table {self.table}: no cell for {region}, {column}, {period}")
        value, mark = self.cells[region, column, period]
        if value is None and mark not in MARKS:
            raise SourceError(f"SSB table {self.table}: {region}, {column}, {period} has neither a figure nor a known mark ({mark!r})")
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
            raise SourceError(f"SSB table {self.table}: {region}, {column}, {period} is {value!r}")
        return value, mark


class Kommuner:
    """SSB's list of kommune numbers and their changes: which number today's kommune had before."""

    def __init__(self, codes: Any, changes: Any, today: str):
        self.spans: dict[str, list[tuple[str, str]]] = {}
        for c in codes["codes"]:
            if c["code"] != "9999":  # "Uoppgitt"
                self.spans.setdefault(c["code"], []).append((c["validFromInRequestedRange"], c["validToInRequestedRange"] or "9999"))
        self.changes = [(c["changeOccurred"], c["oldCode"], c["newCode"]) for c in changes["codeChanges"] if c["changeOccurred"] <= today]
        self.today = sorted(c for c in self.spans if self.used(c, today))
        if len(self.today) < FEWEST:
            raise SourceError(f"SSB's list of kommuner has {len(self.today)}")

    def used(self, code: str, day: str) -> bool:
        return any(start <= day < end for start, end in self.spans.get(code, ()))

    def number_in(self, code: str, year: int) -> str | None:
        """The number at the end of ``year``. None when the kommune was then part of another, or more than one. A piece of land that moved
        between two kommuner that both go on does not make them others."""
        for day in sorted({d for d, _, _ in self.changes if d > f"{year}-12-31"}, reverse=True):
            before = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
            then = [(old, new) for d, old, new in self.changes if d == day and old != new]
            if self.used(code, before):
                if any((new == code and not self.used(old, day)) or (old == code and not self.used(new, before)) for old, new in then):
                    return None  # took in a whole kommune, or a new one was cut out of it
                continue
            from_ = {old for old, new in then if new == code}
            if len(from_) != 1 or {new for old, new in then if old in from_} != {code}:
                return None
            code = from_.pop()
        return code


def _periods(s: Series, table: Table, now: dict[int, dict[str, str | None]]) -> list[str]:
    """The newest period that has figures, and the same time of year in the four years before it."""
    def filled(period: str) -> bool:
        codes = [c for c in now[int(period[:4])].values() if c]
        return sum(any(table.at(c, column, period)[0] is not None for column in (s.column, *s.beside)) for c in codes) * 4 >= len(codes)
    newest = next((p for p in reversed(table.periods) if filled(p)), None)
    if newest is None:
        raise SourceError(f"SSB table {s.table}: {s.column} has no period with figures")
    return [p for p in table.periods if p <= newest and p[4:] == newest[4:]][-KEEP:]


def _mark(s: Series, table: Table, region: str, period: str, mark: str) -> str:
    said = MARKS[mark]
    if s.column == "KOSAVLOPtilknikk0003":  # SSB leaves this open where the other two shares make up the whole: say what it does give
        words = ("oppfyller kravene", "ikke kan vurderes")
        given = [f"{str(v).replace('.', ',').removesuffix(',0')} prosent av innbyggerne er knyttet til anlegg som {w}" for w, v in ((w, table.at(region, c, period)[0]) for w, c in zip(words, s.beside)) if v]
        if given:
            said += ". SSB oppgir at " + ", og at ".join(given)
    return said


def read(get: Callable[[str], Any] = http_json, today: date | None = None) -> Found:
    day = (today or date.today()).isoformat()
    asked = _asked()
    span = f"from={int(day[:4]) - KEEP - 3}-01-01&to={(date.fromisoformat(day) + timedelta(days=1)).isoformat()}"
    klass = [f"{KLASS}codes?{span}", f"{KLASS}changes?{span}"]
    with ThreadPoolExecutor(3) as pool:
        *answers, codes, changed = pool.map(get, [*(address for _, address in asked.values()), *klass])
    tables = {t: Table(t, answer, s) for (t, (s, _)), answer in zip(asked.items(), answers)}
    kommuner = Kommuner(codes, changed, day)
    now = {y: {k: kommuner.number_in(k, y) for k in kommuner.today} for y in {int(p[:4]) for t in tables.values() for p in t.periods}}

    rows: list[Row] = []
    country: dict[str, dict[str, float | int]] = {}
    commuting: dict[str, dict[str, dict[str, float | int]]] = {}
    for s in SERIES:
        table, m = tables[s.table], s.measure
        for column in (s.column, *s.beside):
            table.check_name("ContentsCode", column, NAMES.get(column, m.asked))
        for variable, code in (*s.fixed, *([(s.region, s.country)] if s.country else [])):
            table.check_name(variable, code, NAMES[code])
        for period in _periods(s, table, now):
            for kommune, region in now[int(period[:4])].items():
                if region is None:
                    rows.append(Row(m.id, kommune, period, mark=SPLIT))
                    continue
                value, mark = table.at(region, s.column, period)
                rows.append(Row(m.id, kommune, period, value=value, mark=None if value is not None else _mark(s, table, region, period, mark or ""), url=shown_at(s, region, period)))
                if s.column == "Utpendlere":
                    beside = {c: table.at(region, c, period)[0] for c in s.beside}
                    if not beside["Bosatt"]:
                        raise SourceError(f"SSB table {s.table}: nobody in {region} has a job in {period}; the number was not in use")
                    commuting.setdefault(kommune, {})[period] = {"employed_residents": beside["Bosatt"], "commuters_in": beside["Innpendlere"], "jobs_in_kommune": beside["Arbeidssted"]}
            if s.table == "12449" and sum(r.value == 0 for r in rows if (r.measure, r.period) == (m.id, period)) > 10:
                raise SourceError(f"SSB table {s.table}: no sick leave in many kommuner in {period}; their numbers were not in use")
            if s.country and (whole := table.at(s.country, s.column, period)[0]) is not None:
                country.setdefault(m.id, {})[period] = whole
    return Found(
        source="conditions",
        read_from=[*(address for _, address in asked.values()), *klass],
        licence="CC-BY-4.0",
        licence_verified=True,
        licence_evidence="https://www.ssb.no/diverse/lisens says 'Vi benytter lisensen Creative Commons Navngivelse 4.0 Internasjonal (CC BY 4.0)', and the interface's own "
                         "https://data.ssb.no/api/pxwebapi/v2/config points to that page as the licence of its data (both read 2026-12-24).",
        attribution="Kilde: Statistisk sentralbyrå (SSB)",
        measures=[s.measure for s in SERIES],
        rows=rows,
        notes={"country": country, "country_from": "SSB's own figure for the whole country; none is made here. SSB gives none for commuting.",
               "commuting": commuting, "borders": "A small piece of Indre Østfold (3118) went to Nordre Follo (3207) and Vestby (3216) on 1 January 2026; the figures for earlier years are for the borders of their time.",
               "updated": {t: table.updated for t, table in tables.items()}},
    )
