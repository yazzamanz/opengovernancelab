"""How many use each public service by age, what it costs for one, and where the country's hours of work go (issue #933).

Read by the views that show a scenario in SIM Norge as people inside the services they use. This module has no population of its own to look ahead with: how many there
will be of each age is the simulator's to say. Users are SSB's; what one user costs is SSB's sum divided by SSB's number of users in the same year; the hours a week are
SSB's hours divided by SSB's residents.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping
from typing import Any

USERS, COST, HOURS = "service_use", "service_cost", "work_hours"
WEEKS = 52
TOTAL = "nr23_6"

# Who has the duty to give the service by law: the kommune, the fylkeskommune or the state (the state's health trusts and its universities and university colleges).
# A national model's cost of a service the kommune does not give is never the kommune's cost (issue #1320).
PROVIDERS = ("kommune", "fylkeskommune", "stat")
# In the order a life meets them: who gives it, what a reader calls the service, one user and several, what one user is, and what a reader must know about the number.
SERVICES: dict[str, dict[str, Any]] = {
    "kindergarten": {"provider": "kommune", "title": "Barnehage", "one": "barn", "many": "barn", "what": "Et barn med plass i barnehage. Kostnaden er kommunenes, med bygg og tilskudd til private barnehager.",
                     "note": "Det foreldrene betaler i kommunale barnehager, er med. For private barnehager er bare kommunens tilskudd med, ikke det foreldrene betaler. Omtrent halvparten av barna går i private."},
    "school": {"provider": "kommune", "title": "Grunnskole", "one": "elev", "many": "elever", "what": "En elev i kommunal grunnskole, med bygg og skoleskyss.", "note": "SSB har elevene etter trinn. Elevene på 1. trinn er regnet som 6 år, og så videre."},
    "after_school": {"provider": "kommune", "title": "SFO", "one": "barn", "many": "barn", "what": "Et barn på 6 til 9 år i kommunal skolefritidsordning.", "note": "Kostnaden gjelder alle barn i kommunal SFO, også de få som er eldre."},
    "upper_secondary": {"provider": "fylkeskommune", "title": "Videregående skole", "one": "elev", "many": "elever", "what": "En elev i videregående skole, med bygg og særskilt tilrettelegging.", "note": "Lærlinger og landslinjer er ikke med i kostnaden. Elevene går i alle slags skoler, og kostnaden er fylkeskommunenes."},
    "university": {"provider": "stat", "title": "Universitet og høgskole", "one": "student", "many": "studenter", "what": "En student ved et universitet eller en høgskole i Norge. Alt det offentlige bruker på høyere utdanning, er delt på studentene.", "note": None},
    "child_welfare": {"provider": "kommune", "title": "Barnevern", "one": "barn eller ungdom", "many": "barn og unge", "what": "Et barn eller en ung person som fikk tiltak fra barnevernet i løpet av året. Kostnaden er kommunenes.",
                      "note": "Det staten selv bruker på barnevern, er ikke med. Arbeidet med undersøkelser er med, også når det ikke blir tiltak."},
    "gp_visit": {"provider": "kommune", "title": "Besøk hos fastlegen", "one": "konsultasjon", "many": "konsultasjoner", "what": "Én konsultasjon hos fastlegen.", "note": "Kostnaden er for alle allmennlegetjenester, også legevakt, og det pasientene betaler, er med."},
    "hospital": {"provider": "stat", "title": "Sykehus", "one": "pasient", "many": "pasienter", "what": "En person som ble behandlet for sykdom i kroppen i et offentlig helseforetak eller en privat institusjon i løpet av året, ikke ett besøk.",
                 "note": "Pasienter som bare var hos avtalespesialister, er ikke med. Kostnaden er helseforetakenes, også det de kjøper av andre. SSB sier ikke om tilskudd til avtalespesialister er med i den."},
    "mental_health": {"provider": "stat", "title": "Psykisk helsevern for voksne", "one": "pasient", "many": "pasienter", "what": "En voksen som ble behandlet i psykisk helsevern i et offentlig helseforetak eller en privat institusjon i løpet av året.",
                      "note": "Pasienter som bare var hos avtalespesialister, er ikke med. SSB sier ikke om tilskudd til avtalespesialister er med i kostnaden."},
    "home_care": {"provider": "kommune", "title": "Hjemmetjeneste", "one": "bruker", "many": "brukere", "what": "En person som får helse- og omsorgstjenester hjemme.", "note": "Boliger med personale hele døgnet er med, og de er en stor del av kostnaden. SSB teller alle under 67 år samlet."},
    "nursing_home": {"provider": "kommune", "title": "Sykehjem", "one": "beboer", "many": "beboere", "what": "En person på sykehjem eller en annen institusjon, med bygget.", "note": "SSB teller alle under 67 år samlet."},
}
# Which of SSB's industries stand together, and those taken out again. The rest is what is left of the total.
GROUPS: dict[str, dict[str, Any]] = {
    "food": {"title": "Jord, skog, fisk og mat", "what": "Jordbruk, skogbruk, fiske, oppdrett og industrien som lager mat, drikke og tobakk", "with": ("pub2X01_02", "pub2X03", "pub2X10_12"), "without": ()},
    "goods": {"title": "Andre varer", "what": "Industri utenom mat, drikke og tobakk", "with": ("nr23ind",), "without": ("pub2X10_12",)},
    "building": {"title": "Bygg og anlegg", "what": "Boliger, andre bygg og veier", "with": ("pub2X41_43",), "without": ()},
    "learning": {"title": "Undervisning", "what": "Skoler, universiteter og høgskoler", "with": ("pub2X85",), "without": ()},
    "care": {"title": "Helse og omsorg", "what": "Helse, omsorg, barnehager og barnevern", "with": ("pub2X86_88",), "without": ()},
    "rest": {"title": "Alt annet", "what": "Handel, hotell, transport, utenriks sjøfart, IT, finans, kontor, stat, forsvar, kultur, energi og olje", "with": (), "without": ()},
}


class Missing(ValueError):
    """SSB lacks a figure the tables need. The build goes on without them and says which."""


def _newest(years: Iterable[str], has: Callable[[str], bool], what: str) -> str:
    found = max((y for y in years if has(y)), default=None)
    if found is None:
        raise Missing(what)
    return found


def _link(record: Mapping[str, Any]) -> dict[str, str]:
    return {"words": f"SSB, tabell {record['table']}", "url": f"https://www.ssb.no/statbank/table/{record['table']}", "data_url": record["provenance"]["source_url"]}


def rows(records: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The users of each service by age in the newest year every age group has, and what one costs in the newest year with both the users and the cost."""
    used: dict[str, list[Mapping[str, Any]]] = {}
    costs: dict[str, Mapping[str, Any]] = {}
    for r in records:
        if r["type"] == "service_use":
            used.setdefault(r["line"], []).append(r)
        elif r["type"] == "service_cost":
            costs[r["line"]] = r
    users, cost = [], []
    for n, (name, says) in enumerate(SERVICES.items()):
        groups, spent = sorted(used.get(name, []), key=lambda r: r["age_from"]), costs.get(name)
        if not groups or spent is None:
            raise Missing(f"SSB's figures for {name}")
        full = lambda y, groups=groups: all(g["years"].get(y) is not None for g in groups)   # noqa: E731
        year = _newest(groups[0]["years"], full, f"a year with every age group of {name}")
        both = _newest(spent["years"], lambda y, spent=spent, full=full: spent["years"][y] is not None and full(y), f"a year with both users and cost of {name}")
        many = sum(g["years"][both] for g in groups)
        users += [{"service": name, "age_from": g["age_from"], "age_to": g["age_to"], "users": g["years"][year], "year": int(year), "reckoned": g["less"] is not None, "links": [_link(g)]} for g in groups]
        cost.append({"service": name, "ordinal": n, **says, "kroner": spent["years"][both], "year": int(both), "users_that_year": many, "kroner_for_one": round(spent["years"][both] / many), "links": [_link(spent), _link(groups[0])]})
    return users, cost


def hour_rows(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Million hours worked in each group of industries, and hours a week for each resident: the hours of the year on the mean of the residents at its start and its end."""
    kept = [r for r in records if r["type"] in ("industry_hours", "residents_by_year")]
    hours = {r["line"]: r for r in kept if r["type"] == "industry_hours"}
    people = next((r["years"] for r in kept if r["type"] == "residents_by_year"), None)
    if TOTAL not in hours or people is None:
        raise Missing("SSB's hours worked and residents by year")
    found = []
    for year, total in hours[TOTAL]["years"].items():
        after = str(int(year) + 1)
        if total is None or people.get(year) is None or people.get(after) is None:
            continue
        mean, left = (people[year] + people[after]) / 2, total
        for n, (group, says) in enumerate(GROUPS.items()):
            if group == "rest":
                worked = left
            else:
                parts = [(hours.get(code, {"years": {}})["years"].get(year), sign) for codes, sign in ((says["with"], 1), (says["without"], -1)) for code in codes]
                if any(v is None for v, _ in parts):
                    raise Missing(f"SSB's hours for {group} in {year}")
                worked = sum(v * sign for v, sign in parts)
                left -= worked
            found.append({"group": group, "ordinal": n, "year": int(year), "title": says["title"], "what": says["what"], "million_hours": round(worked, 1), "hours_a_week": round(worked * 1e6 / mean / WEEKS, 4)})
    if not found:
        raise Missing("a year with both hours worked and residents")
    return found


def of(read: Callable[[str], list[dict[str, Any]] | None]) -> dict[str, Any] | None:
    """The three tables as one answer, or None in a build without them."""
    users, cost, hours = read(USERS), read(COST), read(HOURS)
    if not (users and cost and hours):
        return None
    ages: dict[str, list[dict[str, Any]]] = {}
    for u in sorted(users, key=lambda u: u["age_from"]):
        ages.setdefault(u["service"], []).append({"age_from": u["age_from"], "age_to": u["age_to"], "users": u["users"], "reckoned": bool(u["reckoned"])})
    years = {u["service"]: u["year"] for u in users}
    order = sorted(cost, key=lambda c: c["ordinal"])
    links = lambda c: json.loads(c["links"]) if isinstance(c["links"], str) else c["links"]   # noqa: E731
    services = [{**{k: v for k, v in c.items() if k not in ("ordinal", "year", "links")}, "links": links(c), "cost_year": c["year"], "use_year": years[c["service"]], "users": sum(a["users"] for a in ages[c["service"]]), "ages": ages[c["service"]]} for c in order]
    groups: dict[str, dict[str, Any]] = {}
    for h in sorted(hours, key=lambda h: (h["ordinal"], h["year"])):
        g = groups.setdefault(h["group"], {"id": h["group"], "title": h["title"], "what": h["what"], "hours_a_week": {}, "million_hours": {}})
        g["hours_a_week"][str(h["year"])], g["million_hours"][str(h["year"])] = h["hours_a_week"], h["million_hours"]
    return {"services": services, "hours": {"groups": list(groups.values()), "links": [{"words": "SSB, tabell 09174", "url": "https://www.ssb.no/statbank/table/09174"}, {"words": "SSB, tabell 05803", "url": "https://www.ssb.no/statbank/table/05803"}]}}
