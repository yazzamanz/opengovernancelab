"""The figures of the whole country that an AI summary for Stortinget may name (kind ``country_brief``).

The summary goes through the same gate as a kommune's brief (``ogl_publish.kommunebrief``: every statement marked as fact, analysis or
proposal, every one resting on named facts, no figure typed in, at least two alternatives from different fields under a decision). Only the
figures differ: they are the sums ``ogl_publish.country`` makes over all kommuner, the counts of what the rules hold, and SSB's own figures
for the country. A count made by this project says so and points to the page of the portal where the rows behind it stand.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from . import ssbexact
from .address import NAME
from .country import CODE
from .kommunebrief import CARE, KEY, SCHOOL, Figure, amount, money, number

KIND = "country_brief"
OWN = NAME
COUNTRY = "0"   # SSB's code for the whole country in its tables of residents
LINES = {"omsorg": ("Omsorgstjenestene", CARE), "skole": ("Grunnskole og SFO", SCHOOL)}
_BOTH = "kommunen eller fylkeskommunen"
# id -> (the words of the count, the name of the page that has the rows, its address in the portal). The words are the statement's own sentence.
RULES: dict[str, tuple[str, str, str]] = {
    "duty_sections": (f"Paragrafer i gjeldende lover og forskrifter som kan legge en plikt på {_BOTH}", "Regler på kommunene, etter departement", "#landet/regler"),
    "duty_sections_law": (f"Paragrafer i gjeldende lover som kan legge en plikt på {_BOTH}", "Regler på kommunene, etter departement", "#landet/regler"),
    "duty_sections_regulation": (f"Paragrafer i gjeldende forskrifter som kan legge en plikt på {_BOTH}", "Regler på kommunene, etter departement", "#landet/regler"),
    "laws_with_duties": ("Lover med minst én slik paragraf", "Regler på kommunene, etter departement", "#landet/regler"),
    "regulations_with_duties": ("Forskrifter med minst én slik paragraf", "Regler på kommunene, etter departement", "#landet/regler"),
    "ministries": ("Departementer som har lover eller forskrifter med noe som kan gjelde kommunene", "Regler på kommunene, etter departement", "#landet/regler"),
    "reporting_sections": (f"Paragrafer som kan pålegge {_BOTH} å rapportere", "Regler på kommunene, etter departement", "#landet/regler"),
    "circulars": ("Rundskriv og veiledere der KI har lett etter krav til kommunen", "Krav i rundskriv", "#landet/rundskriv"),
    "circular_requirements": ("Krav til kommunen som KI har funnet i de rundskrivene som er med her", "Krav i rundskriv", "#landet/rundskriv"),
    "circular_beyond_law": ("Krav i de samme rundskrivene som KI mener går lenger enn lovens ord, eller som KI ikke fant i loven", "Krav i rundskriv", "#landet/rundskriv"),
}


def as_read(name: str, value: float) -> float:
    """What the summary's checksum holds of a figure. SSB's figures are held exactly. Our own counts of rules move with every new edition
    of Lovdata's packs and every circular read, and the build writes the number into the text itself, so only a change a reader would
    notice asks for a new reading: the count is held to its two first digits, and to whole tens under a hundred."""
    if not name.startswith("rules:"):
        return value
    step = max(10, 10 ** (len(str(int(value))) - 2))
    return int(value) // step * step


class CountryFigures:
    """The figures of ``country.country_of`` by id, each with the sentence that says what it is a figure of."""

    def __init__(self, country: Mapping[str, Any]) -> None:
        rules, economy = country["rules"], country["economy"] or {}
        total = rules["total"]
        both = (total["duty_sections_law"], total["duty_sections_regulation"])
        self.rules = {**total, "duty_sections": None if None in both else sum(both), "laws_with_duties": rules["laws_with_duties"],
                      "regulations_with_duties": rules["regulations_with_duties"], "ministries": len(rules["ministries"]),
                      "circulars": None if rules["circulars"] is None else len(rules["circulars"])}
        self.now = economy.get("now")
        self.people = {(r["group_id"].removeprefix("group:age:"), r["year"]): r for r in economy.get("residents", ()) if r["series"] in ("registered", "MMMM")}
        self.key = {(r["figure"], r["year"]): r for r in economy.get("key_figures", ())}
        self.kommuner, self.sizes = economy.get("kommuner", ()), economy.get("sizes", ())
        self.year = economy.get("year")
        self.services = country.get("services")
        self.lines = {r["cost_id"]: r for r in economy.get("lines", ())}

    def _sum_at_ssb(self, rows: list[Mapping[str, Any]], net: float, year: str, at_ssb: Callable[..., tuple[Mapping[str, Any], ...]]) -> tuple[Mapping[str, Any], ...]:
        """What was spent on the lines in the whole country, on how many residents, and how many there will be: the parts of a sum of ours."""
        spent = ssbexact.spending(ssbexact.COUNTRY_OF_KOMMUNER, [f for r in rows for f in r["functions"] or ()], "net", rows[0]["year"], net)
        parts = [p for r in rows if r["group_id"] for p in at_ssb(r["group_id"].removeprefix("group:age:"), r["residents_year"], year)]
        return tuple({p["url"]: p for p in ([spent] if spent else []) + parts}.values())

    as_read = staticmethod(as_read)

    def of(self, name: str, code: str = CODE) -> Figure | None:
        """The figure ``name``, or None when the build does not hold it. There is one country, so any other code has none."""
        try:
            return self._of(name.split(":")) if code == CODE else None
        except (KeyError, IndexError, TypeError, ZeroDivisionError):
            return None

    def _of(self, parts: list[str]) -> Figure | None:
        def who(group: str) -> str:
            return "Innbyggere i alt" if group == "all" else "Innbyggere 80 år og eldre" if group == "80+" else f"Innbyggere {group.replace('-', '–')} år"

        def residents(group: str, year: str) -> int:
            return self.people[(group, year)]["residents"]

        def added(group: str, year: str) -> str:
            return f"{number(self.people[(group, year)]['kommuner'])} kommuner lagt sammen"

        def at_ssb(group: str, *years: str) -> tuple[Mapping[str, Any], ...]:
            rows = [self.people[(group, year)] for year in years if (group, year) in self.people]   # an age group the page does not add up gets no address
            return tuple(p for r in rows if (p := ssbexact.residents(COUNTRY, group, r["year"], r["residents"], None if r["series"] == "registered" else "MMMM")))

        people = ("14746", "SSBs framskriving, hovedalternativet, og registrerte innbyggere")
        kind = parts[0]
        if kind == "pop":
            value = residents(parts[1], parts[2])
            return Figure(value, number(value), f"{who(parts[1])} i {parts[2]}: {number(value)} ({added(parts[1], parts[2])}).", *people, at_ssb(parts[1], parts[2]))
        if kind == "diff":
            first, then = residents(parts[1], parts[2]), residents(parts[1], parts[3])
            return Figure(then - first, number(abs(then - first)), f"{who(parts[1])}: {number(first)} i {parts[2]} og {number(then)} i {parts[3]}, en endring på "
                                                                  f"{number(then - first)} ({added(parts[1], parts[3])}).", *people, at_ssb(parts[1], parts[2], parts[3]))
        if kind == "per80":
            working, old = residents("19-66", parts[1]), residents("80+", parts[1])
            return Figure(round(working / old, 1), number(working / old, 1), f"Innbyggere 19–66 år for hver innbygger 80 år og eldre i {parts[1]}: {number(working / old, 1)} "
                                                                             f"({number(working)} delt på {number(old)}).", *people,
                          at_ssb("19-66", parts[1]) + at_ssb("80+", parts[1]))
        if kind in ("land", "below", "with"):
            row, economy = self.key[(parts[1], parts[2])], ("12143", "Nøkkeltall for kommunens økonomi")
            if kind == "land":
                return Figure(row["country"], number(row["country"], 1), f"{KEY[parts[1]]} i {parts[2]}, landet: {number(row['country'], 1)} prosent av brutto driftsinntekter.", *economy,
                              tuple(p for p in [ssbexact.key_figure(ssbexact.COUNTRY_OF_KOMMUNER, parts[1], parts[2], row["country"])] if p))
            value = row["below_zero"] if kind == "below" else row["kommuner"]
            return Figure(value, number(value), f"{KEY[parts[1]]} i {parts[2]}: {number(row['below_zero'])} av {number(row['kommuner'])} kommuner med tall var under null.", *economy)
        if kind == "fewer":   # fewer:19-66:2040, the kommuner that will have fewer of working age than today
            if parts[1:] != ["19-66", "2040"]:
                return None
            both = [k for k in self.kommuner if k["working_now"] is not None and k["working_2040"] is not None]
            value = sum(k["working_2040"] < k["working_now"] for k in both)
            return Figure(value, number(value), f"{number(value)} av {number(len(both))} kommuner har færre innbyggere 19–66 år i 2040 enn i {self.now}.", *people)
        if kind == "size":   # size:below:0, the kommuner of one group of size with a net operating result below zero
            row = self.sizes[int(parts[2])]
            value = row["below_zero"] if parts[1] == "below" else row["with_result"] if parts[1] == "with" else None
            return None if value is None else Figure(value, number(value), f"Kommuner med {row['label']} innbyggere: {number(row['below_zero'])} av {number(row['with_result'])} hadde netto driftsresultat under null i {self.year}.",
                                                     "12143", "Nøkkeltall for kommunens økonomi")
        if kind in LINES and parts[1] == "add":
            label, lines = LINES[kind]
            rows = [self.lines[line] for line in lines]
            net = sum(r["net"] for r in rows)
            change = sum(next(a["net_change"] for a in r["ahead"] if a["alternative"] == "MMMM" and a["year"] == parts[2]) for r in rows)
            return Figure(change, amount(change), f"{label}: {money(net)} netto i dag i kommunene med tall, lagt sammen. Med samme beløp per innbygger i aldersgruppen er endringen "
                                                  f"{money(change)} fram til {parts[2]}. Regnet ut av prosjektet, ikke en prognose.", "12367", "KOSTRA-regnskapet, ganget med SSBs framskriving (tabell 14746)",
                          self._sum_at_ssb(rows, net, parts[2], at_ssb))
        if kind == "services" and self.services:   # what the kommuner spend on services a law or regulation says they must have
            must, whole = self.services["required"]["gross"], self.services["all"]["gross"]
            value = {"gross": must, "all": whole, "share": round(100 * must / whole)}[parts[1]]
            return Figure(value, number(value) if parts[1] == "share" else amount(value),
                          f"Kommunene brukte {money(must)} i {self.services['year']} på tjenester som KI har koblet til en paragraf som krever dem, av {money(whole)} til drift i alt. "
                          "Det er hele tjenestens kostnad, ikke det reglene koster. Koblingen er ikke validert.", "services", "Hva tjenestene kommunene må ha, koster", publisher=OWN, url="#landet/tjenestene")
        if kind == "rules" and (value := self.rules[parts[1]]) is not None:
            words, title, url = RULES[parts[1]]
            checked = "" if parts[1] in ("ministries", "circulars") else " Funnet av et program eller KI, og ikke validert."
            return Figure(value, number(value), f"{words}: {number(value)}.{checked}", "rules", title, publisher=OWN, url=url)
        return None
