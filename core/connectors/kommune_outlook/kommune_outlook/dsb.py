"""What each kommune answered in DSB's yearly survey on civil protection and preparedness, Kommuneundersøkelsen 2026.

DSB asks every kommune, and publishes the answers per kommune as one workbook. The answers are the kommune's own, given by the person
who coordinates preparedness there. DSB says itself that the survey tells something about the systematic work and nothing about how
well the kommune would handle a crisis. An answer is not a finding from supervision, and "Nei" is not a breach that anyone has established.

The workbook also holds an e-mail address per kommune and columns of free text. Only the columns named in QUESTIONS, the kommune's
number and the status columns are looked up; the text of every other cell is never resolved. An answer that is not one of the
survey's own choices stops the run, so free text cannot come out through a column that has changed.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections import Counter
from typing import Callable, NamedTuple

from lxml import etree

from .common import KOMMUNER, Found, Measure, Row, SourceError, Tie, http_bytes

PAGE = "https://www.dsb.no/ros-og-beredskap/kommuner/kommuneundersokelsen/"
DATA = "https://www.dsb.no/siteassets/data-fagsider/radata-ku-26.xlsx"
REPORT = "https://www.dsb.no/siteassets/rapporter-og-publikasjoner/rapporter/kommuneundersokelsen-2026.pdf"
PERIOD = "2026"
NOTE = "Kommunens eget svar til DSB tidlig i 2026, ikke et funn fra tilsyn. Noe kan være endret siden."

YES_NO = ("Ja", "Nei", "Ikke sikker")
YES_PARTLY_NO = ("Ja", "Delvis", "Nei", "Ikke sikker")
TICKED = {"1": "Krysset av", "0": "Ikke krysset av"}


class Question(NamedTuple):
    label: str
    header: str                       # the column's heading, with runs of white space made one
    answers: tuple[str, ...]          # the choices the survey gave, as DSB's report lists them
    note: str = ""
    after: str | None = None          # a follow-up: blank for those who did not answer yes or partly to this question


PLAN, ALTERNATIVE = "dsb-ku-plan", "dsb-ku-outage-plan"
ASKED_BEFORE = {PLAN: "om den har en overordnet beredskapsplan", ALTERNATIVE: "om den har planlagt hvordan den når innbyggerne uten strøm og e-kom"}
CONTAINS = "Inneholder overordnet beredskapsplan følgende: - "
QUESTIONS = {
    "dsb-ku-ros-year": Question(
        "Siste helhetlige risiko- og sårbarhetsanalyse (ROS)", "Har kommunen gjennomført helhetlig ROS? I så fall, når ble den siste gjennomført?",
        ("2026", "2025", "2024", "2023", "2022", "2021 eller tidligere", "Ikke gjennomført", "Gjennomført, men usikker hvilket år", "Ikke sikker")),
    "dsb-ku-ros-council": Question("Risiko- og sårbarhetsanalysen er forankret i kommunestyret", "Er helhetlig ROS forankret i kommunestyret?", YES_NO),
    "dsb-ku-follow-up-plan": Question(
        "Plan for å følge opp beredskapsarbeidet", "Har kommunen utarbeidet plan for oppfølging av samfunnssikkerhets- og beredskapsarbeidet?", YES_NO),
    "dsb-ku-zoning-ros": Question(
        "Beredskapskoordinator er med når reguleringsplaner vurderes for risiko",
        "I hvilken grad involveres kommunens beredskapskontakt/beredskapskoordinator i utarbeidelsen eller kvalitetssikring av ROS-analyser til reguleringsplaner?",
        ("I stor grad", "I noen grad", "I liten grad", "Ikke i det hele tatt", "Ikke sikker")),
    PLAN: Question("Overordnet beredskapsplan", "Har kommunen utarbeidet en overordnet beredskapsplan?", YES_NO),
    "dsb-ku-plan-revised": Question(
        "Beredskapsplanen sist revidert", "Når ble gjeldende overordnet beredskapsplan sist revidert? Kryss av for når planen er utarbeidet hvis den ikke er revidert.",
        ("2026", "2025", "2024 eller tidligere", "Ikke sikker"), "Er planen aldri revidert, gjelder svaret året den ble laget.", PLAN),
    "dsb-ku-plan-from-ros": Question(
        "Beredskapsplanen bygger på risiko- og sårbarhetsanalysen", "Er kommunens overordnede beredskapsplan utarbeidet med utgangspunkt i helhetlig ROS?", YES_PARTLY_NO, after=PLAN),
    "dsb-ku-evacuation": Question("Beredskapsplanen har en evakueringsplan", CONTAINS + "Evakueringsplan", YES_NO, after=PLAN),
    "dsb-ku-crisis-communication": Question("Beredskapsplanen har en plan for krisekommunikasjon", CONTAINS + "Plan for krisekommunikasjon", YES_NO, after=PLAN),
    "dsb-ku-exercise": Question(
        "Siste beredskapsøvelse",
        "Har kommunen øvd egen beredskapsorganisasjon i henhold til krav i forskrift om kommunal beredskapsplikt? I så fall, hvilket år ble det sist øvet?",
        ("2026", "2025", "2024", "2023 eller tidligere", "Har øvd, men ikke sikker på hvilket år", "Har ikke øvd", "Ikke sikker"),
        "Øvelser senere i 2026 er ikke med."),
    "dsb-ku-council": Question(
        "Beredskapsråd", "Har kommunen etablert beredskapsråd?", YES_NO, "DSB anbefaler et beredskapsråd. Forskriften om kommunal beredskapsplikt nevner det ikke."),
    ALTERNATIVE: Question(
        "Plan for å nå innbyggerne når strøm, telefon og nett er borte lenge",
        "Har kommunen planlagt tiltak for alternativ kommunikasjon med befolkningen ved langvarig bortfall av strøm og e-kom?", YES_PARTLY_NO),
    "dsb-ku-outage-meeting-point": Question(
        "Faste informasjonspunkter når strøm, telefon og nett er borte",
        "Hvilke av disse tiltakene er en del av planen? Flere svar mulig - Kommunen har ett eller flere definerte fysiske informasjonspunkter der innbyggerne kan "
        "møte opp for å få informasjon", tuple(TICKED),
        "Kommunen kunne krysse av for flere tiltak. DSB anbefaler slike punkter; forskriften krever dem ikke uttrykkelig.", ALTERNATIVE),
    "dsb-ku-outage-exercise": Question(
        "Har øvd på å nå innbyggerne uten strøm, telefon og nett",
        "Har kommunen øvd tiltakene for alternativ kommunikasjon med befolkningen ved langvarig bortfall av strøm og e-kom?",
        ("Ja, og øvelsen inkluderte innbyggere", "Ja, men uten å inkludere innbyggere", "Nei", "Ikke sikker"), after=ALTERNATIVE),
}

REGULATION, ACT = "FOR-2011-08-22-894", "LOV-2010-06-25-45"  # forskrift om kommunal beredskapsplikt; sivilbeskyttelsesloven


def _law(document: str, section: str, quote: str) -> dict[str, str]:
    return {"document": document, "section": section, "quote": quote}


_ROS_UPDATED = _law(
    REGULATION, "6", "Risiko- og sårbarhetsanalysen skal oppdateres i takt med revisjon av kommunedelplaner, jf. lov 27. juni 2008 nr. 71 om planlegging og "
    "byggesaksbehandling (plan- og bygningsloven) § 11-4 første ledd, og for øvrig ved endringer i risiko- og sårbarhetsbildet.")
_PLAN_MINIMUM = _law(
    ACT, "15", "Som et minimum skal beredskapsplanen inneholde en plan for kommunens kriseledelse, varslingslister, ressursoversikt, evakueringsplan og plan for "
    "informasjon til befolkningen og media.")
_PLAN_FROM_ROS = _law(
    REGULATION, "4", "Kommunen skal være forberedt på å håndtere uønskede hendelser, og skal med utgangspunkt i den helhetlige risiko- og sårbarhetsanalysen "
    "utarbeide en overordnet beredskapsplan.")
_PLAN_ACT = _law(ACT, "15", "Med utgangspunkt i risiko- og sårbarhetsanalysen etter § 14 skal kommunen utarbeide en beredskapsplan.")

# The sentences of law each question measures, the one that speaks to the answers first, word for word as in force on 2026-12-24. An empty list: no sentence of law asks for it.
# The regulation sets no number of years for the ROS analysis; "hvert fjerde år" is DSB's advice (see ADVICE).
LAW: dict[str, list[dict[str, str]]] = {
    "dsb-ku-ros-year": [
        _law(REGULATION, "2", "Kommunen skal gjennomføre en helhetlig risiko- og sårbarhetsanalyse, herunder kartlegge, systematisere og vurdere sannsynligheten for "
             "uønskede hendelser som kan inntreffe i kommunen og hvordan disse kan påvirke kommunen."),
        _ROS_UPDATED,
        _law(ACT, "14", "Resultatet av dette arbeidet skal vurderes og sammenstilles i en helhetlig risiko- og sårbarhetsanalyse."),
    ],
    "dsb-ku-ros-council": [_law(REGULATION, "2", "Den helhetlige risiko- og sårbarhetsanalysen skal forankres i kommunestyret.")],
    "dsb-ku-follow-up-plan": [
        _law(REGULATION, "3", "utarbeide langsiktige mål, strategier, prioriteringer og plan for oppfølging av samfunnssikkerhets- og beredskapsarbeidet.")],
    "dsb-ku-zoning-ros": [],
    PLAN: [_PLAN_FROM_ROS, _PLAN_ACT],
    "dsb-ku-plan-revised": [
        _law(REGULATION, "6", "Kommunens beredskapsplan skal til enhver tid være oppdatert, og som et minimum revideres en gang pr. år."),
        _law(ACT, "15", "Beredskapsplanen skal være oppdatert og revideres minimum én gang per år."),
    ],
    "dsb-ku-plan-from-ros": [_PLAN_FROM_ROS, _PLAN_ACT],
    "dsb-ku-evacuation": [
        _law(REGULATION, "4", "evakueringsplaner og plan for befolkningsvarsling basert på den helhetlige risiko- og sårbarhetsanalysen."), _PLAN_MINIMUM],
    "dsb-ku-crisis-communication": [_law(REGULATION, "4", "plan for krisekommunikasjon med befolkningen, media og egne ansatte."), _PLAN_MINIMUM],
    "dsb-ku-exercise": [
        _law(REGULATION, "7", "Kommunens beredskapsplan skal øves hvert annet år."),
        _law(ACT, "15", "Kommunen skal sørge for at planen blir jevnlig øvet."),
    ],
    "dsb-ku-council": [],
    ALTERNATIVE: [],
    "dsb-ku-outage-meeting-point": [],
    "dsb-ku-outage-exercise": [],
}

_GUIDES = "https://www.dsb.no/siteassets/rapporter-og-publikasjoner/veileder/"
_OUTAGE = {
    "url": "https://www.dsb.no/ros-og-beredskap/kommuner/veileder-om-kommunale-informasjonspunkter-ved-bortfall-av-elektronisk-kommunikasjon/",
    "quote": "Forskrift om kommunal beredskapsplikt stiller ikke eksplisitte krav om etablering av informasjonspunkter. Samtidig stiller forskriften krav til "
             "kommunens evne til å håndtere uønskede hendelser, også ved bortfall av kritisk infrastruktur."}
# What DSB advises where the law is silent, word for word from its guides, read on 2026-12-24. Advice, never a duty.
ADVICE: dict[str, dict[str, str]] = {
    "dsb-ku-ros-year": {"url": _GUIDES + "metodeveileder-helhetlig-ros.pdf",
                        "quote": "DSB anbefaler at helhetlig ROS oppdateres hvert fjerde år, i forbindelse med at kommunen utarbeider sin planstrategi."},
    "dsb-ku-council": {"url": _GUIDES + "veileder_til_forskrift_om_kommunal_beredskapsplikt.pdf",
                       "quote": "For å samle alle samfunnssikkerhetsaktørene i kommunen anbefaler Direktoratet for samfunnssikkerhet og beredskap at det etableres "
                                "kommunale beredskapsråd."},
    ALTERNATIVE: _OUTAGE,
    "dsb-ku-outage-meeting-point": _OUTAGE,
    "dsb-ku-outage-exercise": {"url": _OUTAGE["url"], "quote": "Øvelser trenger ikke være omfattende eller ressurskrevende."},   # under the guide's heading "Hvorfor øve"
}

# The answers a sentence speaks to. The survey was taken early in 2026, so a plan last revised in 2024 has had a whole calendar
# year without a revision, a last exercise in 2023 leaves two without one, and an analysis from 2021 is past DSB's four years. "Ikke sikker"
# is on no list: the kommune has then not said that something is missing.
SPEAKS_TO_LAW: dict[str, tuple[str, ...]] = {
    "dsb-ku-ros-year": ("Ikke gjennomført",), "dsb-ku-ros-council": ("Nei",), "dsb-ku-follow-up-plan": ("Nei",), PLAN: ("Nei",),
    "dsb-ku-plan-revised": ("2024 eller tidligere",), "dsb-ku-plan-from-ros": ("Nei", "Delvis"), "dsb-ku-evacuation": ("Nei",),
    "dsb-ku-crisis-communication": ("Nei",), "dsb-ku-exercise": ("2023 eller tidligere", "Har ikke øvd"),
}
SPEAKS_TO_ADVICE: dict[str, tuple[str, ...]] = {
    "dsb-ku-ros-year": ("2021 eller tidligere",), "dsb-ku-council": ("Nei",), ALTERNATIVE: ("Nei", "Delvis"), "dsb-ku-outage-meeting-point": ("Ikke krysset av",),
    "dsb-ku-outage-exercise": ("Nei",),
}


def ties(measure: str) -> tuple[Tie, ...]:
    law = [Tie("law", t["quote"], t["document"], t["section"], answers=SPEAKS_TO_LAW[measure] if not i else ()) for i, t in enumerate(LAW[measure])]
    advice = [Tie("advice", ADVICE[measure]["quote"], url=ADVICE[measure]["url"], answers=SPEAKS_TO_ADVICE[measure])] if measure in ADVICE else []
    return (*law, *advice)


NUMBER = "Kommunenummer"
SENT, SOME, DONE = "Samlet status - Distribuert", "Samlet status - Noen svar", "Samlet status - Gjennomført"
STATUS = ("Samlet status - Ny", SENT, SOME, DONE, "Samlet status - Frafalt")
NOT_ANSWERED = "Kommunen svarte ikke på undersøkelsen"
NOT_THIS = "Kommunen svarte ikke på dette spørsmålet"
_X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _table(data: bytes, wanted: set[str]) -> list[dict[str, str]]:
    """The rows of the one sheet, with only the wanted columns, found by their heading. No other cell below the heading is read."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            sheets = [n for n in book.namelist() if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n)]
            if len(sheets) != 1:
                raise SourceError(f"the workbook has {len(sheets)} sheets, not one")
            shared = etree.fromstring(book.read("xl/sharedStrings.xml"), parser).findall(f"{_X}si")
            rows = etree.fromstring(book.read(sheets[0]), parser).findall(f"{_X}sheetData/{_X}row")
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError) as error:
        raise SourceError(f"the workbook could not be opened: {type(error).__name__}: {error}") from error

    def text(cell) -> str:
        kind, value = cell.get("t"), cell.findtext(f"{_X}v")
        if kind == "s" and value is not None:
            value = "".join(shared[int(value)].itertext(f"{_X}t"))
        elif kind == "inlineStr":
            value = "".join(cell.itertext(f"{_X}t"))
        return " ".join((value or "").split())

    def column(cell) -> str:
        return re.match(r"[A-Z]+", cell.get("r"))[0]

    headings = [(column(c), text(c)) for c in rows[0]] if rows else []
    count = Counter(h for _, h in headings)
    if wrong := sorted(h for h in wanted if count[h] != 1):
        raise SourceError(f"{len(wrong)} columns are not in the workbook exactly once, the first: {wrong[0]}")
    names = {letter: h for letter, h in headings if h in wanted}
    table = [{names[column(c)]: text(c) for c in row if column(c) in names} for row in rows[1:]]
    return [row for row in table if any(row.values())]


def _rows(table: list[dict[str, str]]) -> list[Row]:
    out: list[Row] = []
    for row in table:
        number = row.get(NUMBER, "").zfill(4)  # the workbook writes Oslo as 301
        if not re.fullmatch(r"\d{4}", number):
            raise SourceError("a row has no kommune number")
        status = [s for s in STATUS if row.get(s) == "1"]
        if len(status) != 1:
            raise SourceError(f"{number}: {len(status)} statuses, not one")
        given = {i: row.get(q.header, "") for i, q in QUESTIONS.items()}
        if status[0] not in (SOME, DONE) and any(given.values()):
            raise SourceError(f"{number}: has answers, but its status is '{status[0]}'")
        for i, q in QUESTIONS.items():
            answer, before = given[i], given.get(q.after or "", "")
            if answer and answer not in q.answers:
                raise SourceError(f"{number}: an answer to {i} that the survey did not offer")  # not repeated here: it could be free text
            if answer:
                out.append(Row(i, number, PERIOD, text=TICKED.get(answer, answer)))
            elif status[0] not in (SOME, DONE):
                out.append(Row(i, number, PERIOD, mark=NOT_ANSWERED))
            elif before in ("Nei", "Ikke sikker"):
                out.append(Row(i, number, PERIOD, mark=f"Ikke besvart. Kommunen svarte «{before}» på {ASKED_BEFORE[q.after]}"))
            else:
                out.append(Row(i, number, PERIOD, mark=NOT_THIS))
    return out


def read(get: Callable[[str], bytes] = http_bytes) -> Found:
    table = _table(get(DATA), {NUMBER, *STATUS, *(q.header for q in QUESTIONS.values())})
    rows = _rows(table)
    if len(table) != KOMMUNER or len({r.region_code for r in rows}) != KOMMUNER:
        raise SourceError(f"{len(table)} rows for {len({r.region_code for r in rows})} kommuner, not {KOMMUNER}")
    status = Counter(s.removeprefix("Samlet status - ") for row in table for s in STATUS if row.get(s) == "1")
    return Found(
        source="dsb", read_from=[DATA], licence=None, licence_verified=False,
        licence_evidence="No licence was found on DSB's page for the survey, in the report or in the workbook (read on 2026-12-24).",
        attribution="Kilde: Direktoratet for samfunnssikkerhet og beredskap (DSB), Kommuneundersøkelsen 2026",
        measures=[Measure(i, "preparedness", q.label, q.header, "self_reported", "Direktoratet for samfunnssikkerhet og beredskap (DSB)", PAGE,
                          note=q.note or None, ties=ties(i)) for i, q in QUESTIONS.items()],
        rows=rows,
        notes={
            "report": REPORT, "status": dict(status), "all": NOTE,
            "taken": "DSB's report is dated February 2026 and the exact days of the survey are not stated on its page.",
        },
    )
