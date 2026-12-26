"""What each ministry runs, in figures: its state budget, its staff, the people its services are for, and what the ages alone will bring (issue #634).

The figures are the publishers' own; three things are this project's:

- **Which ministry a chapter of the budget belongs to.** DFØ states it for every year it has. A chapter that is new in the budget Stortinget has just
  adopted gets the ministry of the chapters next to it in the same series of numbers, when they agree; otherwise it has none, and is listed.
- **Which counts speak to a ministry** (``LINES``). It is a choice of examples and never the whole of what a ministry does. A ministry with no count
  that fits has none, and the page says so.
- **What the ages alone will bring.** Today's share of each age group, times SSB's projected number of people of that age. It is arithmetic and no
  forecast: it takes no view on health, rules, prices or habits. Kroner are carried forward only where a chapter of the budget pays for that very line.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable, Mapping
from typing import Any

MINISTRIES = ("Arbeids- og inkluderingsdepartementet", "Barne- og familiedepartementet", "Digitaliserings- og forvaltningsdepartementet", "Energidepartementet", "Finansdepartementet",
              "Forsvarsdepartementet", "Helse- og omsorgsdepartementet", "Justis- og beredskapsdepartementet", "Klima- og miljødepartementet", "Kommunal- og distriktsdepartementet",
              "Kultur- og likestillingsdepartementet", "Kunnskapsdepartementet", "Landbruks- og matdepartementet", "Nærings- og fiskeridepartementet", "Samferdselsdepartementet", "Utenriksdepartementet")
OIL_FUND = "2800"   # the transfer to the pension fund: money set aside and not spent
APART = "loans_and_capital"
GROUPS = ("operations", "investment", "transfers_within_state", "transfers_to_kommuner", "transfers_to_others", APART)
AHEAD = ("2030", "2035", "2040")
MAIN, LOW, HIGH = "MMM", "LLL", "HHH"
STATBANK = "https://www.ssb.no/statbank/table/"
RIGHT, USE, OTHER = "right", "use", "other"
DFO_PAGE = "https://statsregnskapet.dfo.no/"
TABLES = ("ministry_budget", "ministry_staff", "ministry_line", "ministry_audit")


def _pop(key: str, ministry: str, name: str, means: str, low: int, high: int | None, chapter: str | None = None, basis: str = "") -> dict[str, Any]:
    return {"id": key, "ministry": ministry, "title": name, "means": means, "kind": RIGHT, "ages": (low, high), "chapter": chapter, "basis": basis, "unit": "personer"}


def _use(key: str, ministry: str, name: str, means: str, line: str, unit: str = "personer", kind: str = USE, chapter: str | None = None, basis: str = "", factor: float = 1) -> dict[str, Any]:
    return {"id": key, "ministry": ministry, "title": name, "means": means, "kind": kind, "line": line, "chapter": chapter, "basis": basis, "unit": unit, "factor": factor}


_AID, _BFD, _DFD, _ED, _FIN, _FD, _HOD, _JD, _KLD, _KDD, _KUD, _KD, _LMD, _NFD, _SD, _UD = MINISTRIES
# In the order a page shows them. ``chapter`` is a chapter of the budget that pays for that very line and nothing else of weight.
LINES: tuple[dict[str, Any], ...] = (
    _pop("alderspensjon", _AID, "Innbyggere 67 år og eldre", "har nådd alderen for alderspensjon uten krav til opptjening", 67, None, "2670",
         "Noen tar ut pensjon fra 62 år, og er med i beløpet, men ikke i antallet. Pensjonsalderen øker gradvis for yngre årskull. Det er ikke regnet inn."),
    _use("ufoeretrygd", _AID, "Uføretrygdede", "fikk uføretrygd ved utgangen av året", "ufoeretrygd", chapter="2655"),
    _use("aap", _AID, "Mottakere av arbeidsavklaringspenger", "fikk arbeidsavklaringspenger", "aap", chapter="2651"),
    _use("arbeidsledige", _AID, "Arbeidsledige", "var uten arbeid og søkte arbeid, i gjennomsnitt gjennom året", "arbeidsledige", kind=OTHER, factor=1000),
    _pop("barnetrygd", _BFD, "Barn 0–17 år", "er i alderen for barnetrygd og for hjelp fra barnevernet", 0, 17, "0845"),
    _pop("foreldrepenger", _BFD, "Barn under ett år", "har foreldre som kan ha rett til foreldrepenger eller engangsstønad", 0, 0),
    _use("barnevern", _BFD, "Barn med tiltak fra barnevernet", "hadde tiltak i løpet av året", "barnevern"),
    _pop("digital-innbygger", _DFD, "Innbyggere 13 år og eldre", "kan ha bruk for digitale tjenester fra det offentlige på egne vegne", 13, None),
    _pop("digital-80", _DFD, "Innbyggere 80 år og eldre", "er den eldste gruppen. Noen av dem trenger en annen vei enn den digitale", 80, None),
    _use("digital-veiledning", _DFD, "Statlige virksomheter med fysisk veiledning", "tilbyr fysisk veiledning til brukere med svak digital kompetanse", "digital-veiledning-har", "prosent", OTHER),
    _use("stroem", _ED, "Forbruk av strøm i landet", "ble brukt i løpet av året", "stroemforbruk", "GWh", OTHER),
    _use("stroem-hjem", _ED, "Strøm til husholdningene", "ble brukt i boliger og fritidshus", "stroemforbruk-husholdninger", "GWh", OTHER),
    _use("skattepliktige", _FIN, "Personer med skatteoppgjør", "er med i skatteoppgjøret for året", "skattepliktige", kind=USE),
    _use("bedrifter-fin", _FIN, "Bedrifter i landet", "er registrert ved inngangen til året", "bedrifter", "bedrifter", OTHER),
    _pop("nittenaaringer", _FD, "Innbyggere 19 år", "er i alderen for sesjon og førstegangstjeneste, både kvinner og menn", 19, 19),
    _pop("vernepliktige", _FD, "Innbyggere 19–44 år", "er i alderen for verneplikt i fred", 19, 44),
    _use("sykehus", _HOD, "Pasienter i sykehus og hos avtalespesialister", "fikk undersøkelse eller behandling for kroppslig sykdom i løpet av året", "sykehus-pasienter"),
    _use("liggedoegn", _HOD, "Døgn pasienter ligger på sykehus", "ble brukt i somatiske sykehus i løpet av året", "sykehus-liggedoegn", "døgn"),
    _use("psykisk", _HOD, "Voksne pasienter i psykisk helsevern", "fikk behandling i løpet av året", "psykisk-helsevern"),
    _pop("helse-80", _HOD, "Innbyggere 80 år og eldre", "er gruppen som oftest trenger omsorgstjenester", 80, None),
    _use("lovbrudd", _JD, "Lovbrudd som er ferdig etterforsket", "ble ferdig etterforsket i løpet av året", "lovbrudd-etterforsket", "lovbrudd", OTHER),
    _use("oppklart", _JD, "Oppklaringsprosent", "av de etterforskede lovbruddene ble oppklart", "oppklaringsprosent", "prosent", OTHER),
    _use("innsettelser", _JD, "Nyinnsettelser i fengsel", "ble satt inn, også til soning med elektronisk kontroll", "nyinnsettelser", "innsettelser", OTHER),
    _use("klimagasser", _KLD, "Utslipp av klimagasser", "ble sluppet ut i Norge", "klimagasser", "millioner tonn CO₂-ekvivalenter", OTHER, factor=0.001),
    _use("vernet", _KLD, "Vernet areal på land", "var vernet ved utgangen av året", "vernet-areal", "km²", OTHER),
    _pop("innbyggere", _KDD, "Innbyggere i alt", "får tjenester fra kommunen sin, som i stor grad betales av rammetilskuddet", 0, None),
    _pop("innbyggere-80", _KDD, "Innbyggere 80 år og eldre", "er gruppen som oftest trenger omsorgstjenester fra kommunen", 80, None),
    _pop("innbyggere-19-66", _KDD, "Innbyggere 19–66 år", "er i alderen der de fleste arbeider", 19, 66),
    _use("kulturskole", _KUD, "Elever i kulturskolen", "gikk i kommunens kulturskole", "kulturskole-elever"),
    _use("kino", _KUD, "Kinobesøk", "ble gjort i løpet av året", "kinobesoek", "besøk", OTHER),
    _use("barnehage", _KD, "Barn i barnehage", "gikk i barnehage", "barnehage"),
    _use("grunnskole", _KD, "Elever i grunnskolen", "gikk i grunnskolen", "grunnskole"),
    _pop("videregaaende", _KD, "Innbyggere 16–18 år", "er i alderen for videregående opplæring", 16, 18),
    _use("studenter", _KD, "Studenter 19–49 år", "studerte ved et universitet eller en høgskole i Norge", "studenter"),
    _use("jordbruksbedrifter", _LMD, "Jordbruksbedrifter", "var i drift", "jordbruksbedrifter", "bedrifter", OTHER),
    _use("jordbruksareal", _LMD, "Jordbruksareal i drift", "var i drift", "jordbruksareal", "dekar", OTHER),
    _use("utslipp-jordbruk", _LMD, "Utslipp av klimagasser fra jordbruket", "ble sluppet ut", "klimagasser-jordbruk", "millioner tonn CO₂-ekvivalenter", OTHER, factor=0.001),
    _use("bedrifter", _NFD, "Bedrifter i landet", "er registrert ved inngangen til året", "bedrifter", "bedrifter", OTHER),
    _use("bedrifter-uten", _NFD, "Bedrifter uten ansatte", "er registrert ved inngangen til året", "bedrifter-uten-ansatte", "bedrifter", OTHER),
    _use("tog", _SD, "Reiser med tog", "ble gjort i løpet av året", "togpassasjerer", "reiser", OTHER),
    _use("drepte", _SD, "Drepte i trafikken", "ble drept i trafikkulykker i løpet av året", "trafikkdrepte", kind=OTHER),
)


def budget_rows(dfo: Iterable[Mapping[str, Any]], decisions: Iterable[Mapping[str, Any]] = ()) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The expenditure chapters of the newest budget and the one before it, per ministry and kind of post; and what was left without a ministry.

    ``dfo`` is DFØ's lines (as adopted in December, not as changed later), ``decisions`` Stortinget's own decisions of the running session. Stortinget's are used
    for a year DFØ does not have yet.
    """
    lines = [r for r in dfo if r["side"] == "expenditure"]
    known: dict[str, tuple[int, str, str]] = {}
    for r in lines:
        if r["kapittel"] not in known or r["year"] >= known[r["kapittel"]][0]:
            known[r["kapittel"]] = (r["year"], r["fagdepartement"]["name"], r["kapittel_name"])
    newest = max(r["year"] for r in lines)
    adopted = [(d, a) for d in decisions if d["kind"] == "budget" for a in d["appropriations"] if int(a["kapittel"]) < 3000]
    coming = {int(d["session"][5:]) for d, _ in adopted if int(d["session"][5:]) > newest}
    if len(coming) > 1:
        raise ValueError(f"the decisions are on more than one budget: {sorted(coming)}")
    last = max([newest, *coming])

    def of(chapter: str) -> tuple[str | None, str]:
        if chapter in known:
            return known[chapter][1], "dfo"
        series = sorted(c for c in known if c[:2] == chapter[:2])   # the numbers of a series follow the ministry
        below, above = [c for c in series if c < chapter], [c for c in series if c > chapter]
        beside = {known[c][1] for c in (*below[-1:], *above[:1])}
        return (beside.pop(), "neighbours") if len(beside) == 1 else (None, "none")

    found: dict[tuple[int, str, str], dict[str, Any]] = {}

    def put(year: int, chapter: str, name: str, group: str, amount: int, source: str, url: str) -> None:
        ministry, how = of(chapter)
        row = found.setdefault((year, chapter, group), {"year": year, "chapter": chapter, "post_group": group, "ministry": ministry, "ministry_from": how, "chapter_title": name, "amount": 0,
                                                        "source": source, "source_url": url})
        row["amount"] += amount

    for r in lines:
        if r["year"] in (last, last - 1) and r["adopted_rows"]:
            put(r["year"], r["kapittel"], r["kapittel_name"], r["post_group"], r["adopted"], "dfo", DFO_PAGE)
    if last > newest:
        for d, a in adopted:
            put(last, a["kapittel"], a["kapittel_name"], group_of(int(a["post"])), a["amount"], "stortinget", d["provenance"]["source_page"])
    rows = [found[k] for k in sorted(found)]
    without = sorted({r["chapter"] for r in rows if r["ministry"] is None})
    return [r for r in rows if r["ministry"]], {"years": [last - 1, last], "chapters_without_a_ministry": without, "chapters_tied_by_their_neighbours": sorted({r["chapter"] for r in rows if r["ministry_from"] == "neighbours"})}


def group_of(post: int) -> str:
    return GROUPS[0] if post < 30 else GROUPS[1] if post < 50 else GROUPS[2] if post < 60 else GROUPS[3] if post < 70 else GROUPS[4] if post < 90 else APART


class People:
    """How many people there are of each age on 1 January, registered and projected."""

    def __init__(self, rows: Iterable[Mapping[str, Any]]) -> None:
        self.registered: dict[int, dict[str, int]] = {}
        self.projected: dict[str, dict[int, dict[str, int]]] = {}
        for r in rows:
            (self.registered if r["status"] == "registered" else self.projected.setdefault(r["alternative"], {}))[r["age"]] = r["years"]
        self.years = sorted(next(iter(self.registered.values()))) if self.registered else []

    def now(self, low: int, high: int | None, year: str) -> int:
        return sum(years[year] for age, years in self.registered.items() if low <= age and (high is None or age <= high))

    def ahead(self, low: int, high: int | None, year: str, alternative: str = MAIN) -> int:
        return sum(years[year] for age, years in self.projected[alternative].items() if low <= age and (high is None or age <= high))


def _whole_years(years: Mapping[str, Any]) -> dict[str, float]:
    """The years with a figure. Quarters are added to whole years; a year that lacks one is left out."""
    if any("K" in y for y in years):
        quarters: dict[str, list[float]] = {}
        for at, value in years.items():
            if value is not None:
                quarters.setdefault(at[:4], []).append(value)
        return {y: sum(v) for y, v in sorted(quarters.items()) if len(v) == 4}
    return {y: v for y, v in sorted(years.items()) if v is not None}


def line_rows(ssb: Iterable[Mapping[str, Any]], budget: Iterable[Mapping[str, Any]] = ()) -> list[dict[str, Any]]:
    """Every line of ``LINES`` with its figures, today's and the ones the ages alone give in 2030, 2035 and 2040."""
    records = list(ssb)
    people = People(r for r in records if r["type"] == "national_age")
    series: dict[str, list[Mapping[str, Any]]] = {}
    for r in records:
        if r["type"] == "state_observation":
            series.setdefault(r["line"], []).append(r)
    paid: dict[str, dict[int, int]] = {}
    for r in budget:
        if r["post_group"] != APART:
            paid.setdefault(r["chapter"], {})[r["year"]] = paid.get(r["chapter"], {}).get(r["year"], 0) + r["amount"]
    age_source = next((r["provenance"] for r in records if r["type"] == "national_age" and r["status"] == "registered"), None)
    rows = []
    for order, line in enumerate(LINES):
        if "ages" in line:
            low, high = line["ages"]
            years: dict[str, float] = {y: people.now(low, high, y) for y in people.years}
            bands, summed = [{"from": low, "to": high, "users": None}], True   # SSB gives one row for each year of age
            ahead = [{"year": y, "alternative": a, "value": people.ahead(low, high, y, a)} for a in (MAIN, LOW, HIGH) for y in AHEAD]
            table, provenance = "07459", age_source
        else:
            parts = series.get(line["line"])
            if not parts:
                continue
            by_part = [_whole_years(p["years"]) for p in parts]
            common = sorted(set.intersection(*(set(y) for y in by_part)))
            years = {y: line["factor"] * sum(p[y] for p in by_part) for y in common}
            table, provenance, last = parts[0]["table"], parts[0]["provenance"], common[-1]
            bands, ahead = None, None
            summed = len(parts) > 1 or any("K" in y for y in parts[0]["years"])
            if all(p["age_from"] is not None for p in parts):
                # A year's users beside the people there were on 1 January after it, the day the projection starts from.
                on = str(int(last) + 1) if str(int(last) + 1) in people.years else last
                bands = [{"from": p["age_from"], "to": p["age_to"], "users": y[last], "residents": people.now(p["age_from"], p["age_to"], on), "on": on} for p, y in zip(parts, by_part)]
                ahead = [{"year": y, "alternative": a, "value": round(sum(b["users"] / b["residents"] * people.ahead(b["from"], b["to"], y, a) for b in bands))} for a in (MAIN, LOW, HIGH) for y in AHEAD]
        latest = max(years)
        cost = None
        if line["chapter"] and (amounts := paid.get(line["chapter"])):
            of = max(amounts)
            each = amounts[of] / years[latest]
            cost = {"chapter": line["chapter"], "year": of, "amount": amounts[of], "each": round(each),
                    "ahead": [{"year": a["year"], "alternative": a["alternative"], "change": round(each * (a["value"] - years[latest]))} for a in ahead or ()]}
        rows.append({"id": line["id"], "position": order, "ministry": line["ministry"], "title": line["title"], "means": line["means"], "kind": line["kind"], "unit": line["unit"], "year": latest, "value": years[latest],
                     "years": years, "summed": summed, "bands": bands, "ahead": ahead, "cost": cost, "basis": line["basis"] or None, "table": table, "url": STATBANK + table, "data_url": provenance["source_url"]})
    return rows


def staff_rows(ssb: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Full-time equivalents and employees of a ministry with everything under it. SSB writes 0 for the years before a ministry was there: those years are left out."""
    rows = []
    for r in ssb:
        if r["type"] != "state_staff":
            continue
        name = r["unit_name"].strip().removesuffix(" med underliggende enheter")
        if name in MINISTRIES:
            rows.append({"ministry": name, "fte": {y: v for y, v in r["fte"].items() if v}, "employees": {y: v for y, v in r["employees"].items() if v}, "table": r["table"], "url": STATBANK + r["table"],
                         "data_url": r["provenance"]["source_url"]})
    return rows


def rows_of(db: sqlite3.Connection) -> Callable[[str], list[dict[str, Any]] | None]:
    """The rows of a table in a loaded build, with its JSON read; None for a table the build does not have."""
    held = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def rows(name: str) -> list[dict[str, Any]] | None:
        if name not in held:
            return None
        cursor = db.execute(f'SELECT * FROM "{name}"')
        fields = [c[0] for c in cursor.description]
        return [{f: json.loads(v) if f in _JSON and isinstance(v, str) else v for f, v in zip(fields, tuple(r))} for r in cursor]
    return rows


_JSON = {"years", "bands", "ahead", "cost", "fte", "employees", "conclusions", "grades", "grades_of", "graded_sentences", "advice", "ministries", "overall"}


def budget_of(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any] | None:
    """One ministry's budget: this year and the next, by kind of post and by chapter. Loans, capital and the transfer to the oil fund stand apart from the total."""
    rows = list(rows)
    if not rows:
        return None
    before, now = (lambda last: (last - 1, last))(max(r["year"] for r in rows))
    counted = [r for r in rows if r["post_group"] != APART and r["chapter"] != OIL_FUND]

    def both(some: Iterable[Mapping[str, Any]]) -> dict[str, int]:
        some = list(some)
        return {"before": sum(r["amount"] for r in some if r["year"] == before), "now": sum(r["amount"] for r in some if r["year"] == now)}

    chapters = []
    for chapter in sorted({r["chapter"] for r in counted}):
        mine = [r for r in counted if r["chapter"] == chapter]
        newest = max(mine, key=lambda r: r["year"])
        chapters.append({"chapter": chapter, "chapter_title": newest["chapter_title"], **both(mine), "url": newest["source_url"], "ministry_from": newest["ministry_from"]})
    chapters.sort(key=lambda c: (-max(c["now"], c["before"]), c["chapter"]))
    return {"year_before": before, "year": now, "adopted_by": next(r["source"] for r in rows if r["year"] == now), **both(counted),
            "groups": [{"group": g, **both(r for r in counted if r["post_group"] == g)} for g in GROUPS if g != APART and any(r["post_group"] == g for r in counted)], "chapters": chapters,
            "apart": {"loans_and_capital": both(r for r in rows if r["post_group"] == APART), "oil_fund": both(r for r in rows if r["chapter"] == OIL_FUND and r["post_group"] != APART)}}


def landing_of(rows: Callable[[str], Iterable[Mapping[str, Any]] | None], ministry: str) -> dict[str, Any]:
    """Everything a ministry's page shows but the AI summary and the laws. A part the build does not have is None; a part with nothing for this ministry is empty."""
    budget, staff, lines, audits = (rows(name) for name in TABLES)
    return {
        "budget": None if budget is None else budget_of(r for r in budget if r["ministry"] == ministry),
        "staff": None if staff is None else next((dict(r) for r in staff if r["ministry"] == ministry), None),
        "lines": None if lines is None else [dict(r) for r in sorted(lines, key=lambda r: r["position"]) if r["ministry"] == ministry],
        "audits": None if audits is None else sorted((_audit_of(r, ministry) for r in audits if ministry in r["ministries"]), key=lambda r: (r["session"], r["number"]), reverse=True),
    }


def _audit_of(row: Mapping[str, Any], ministry: str) -> dict[str, Any]:
    """An audit as one ministry's page has it: the passages that are about this ministry, apart from them those that do not name it, and the audit's overall grade.

    A grade belongs to the audit, never to a ministry (issue #709). So nothing here is this ministry's grade, and the overall grade is there only
    with Riksrevisjonen's own sentence that names the ministry as responsible; without one, the passages that give it are left out too."""
    own = next((g["sentences"] for g in row["grades_of"] if g["ministry"] == ministry), [])
    overall = row.get("overall") or {"sentences": [], "responsible": []}
    graded, summed, responsible = row["graded_sentences"], overall["sentences"], next((r["sentence"] for r in overall["responsible"] if r["ministry"] == ministry), None)
    return {**{k: v for k, v in row.items() if k not in ("grades", "grades_of", "overall")},
            "overall": {"grade": overall["grade"], "passages": [graded[n] for n in summed], "responsible": responsible} if responsible else None,
            "graded_sentences": [graded[n] for n in own if n not in summed], "other_graded_sentences": [s for n, s in enumerate(graded) if n not in own and n not in summed]}
