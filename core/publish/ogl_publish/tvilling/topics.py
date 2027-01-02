"""The figures of a kommune by topic: ``kom.json`` and ``kom-lenker.json`` for the table of all kommuner, ``km.json`` and ``km-*.json`` for the work surface of one."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from .common import Files, Source
from .kommuner import Kommuner, on_robek

# A short name for a figure, for the head of a column. A new figure without one gets the name of its topic.
SHORT = {
    "nettoinnflytting": "Netto innflytting per 1 000", "fodte": "Fødte per 1 000", "lavinntekt-barn": "Barn i lavinntektsfamilier", "ufore": "Uføretrygdede 18–66 år",
    "enslige-eldre": "80+ som bor alene", "lesing": "Lesing 8. trinn, nivå 3–5", "regning": "Regning 8. trinn, nivå 3–5", "grunnskolepoeng": "Grunnskolepoeng",
    "gruppestorrelse": "Elever per lærer", "tilrettelagt": "Elever med tilrettelagt opplæring", "fravaer": "Fravær per elev", "sfo": "Barn i SFO", "larere-60": "Lærere på 60 år og eldre",
    "skolekroner": "Skole, kr per elev i alderen 6–15", "barnehagedekning": "Barn i barnehage", "barn-per-ansatt": "Barn per ansatt i barnehage", "barnehagelaerere": "Barnehagelærere",
    "barnehagekroner": "Barnehage, kr per barn 1–5 år", "hjemmetjeneste": "80+ med hjelp hjemme", "sykehjem": "80+ på institusjon", "omsorgsbolig": "80+ i døgnbemannet bolig",
    "helsefaglig": "Omsorgsansatte med helsefag", "sykehjemsdogn": "Institusjon, kr per døgn", "legetimer": "Legetimer per sykehjemsbeboer", "leger": "Leger per 10 000",
    "helsestasjon": "Helsestasjon, årsverk per 10 000 unge", "hjemmebesok": "Nyfødte med hjemmebesøk", "fysioterapi": "Fysioterapeuter per 10 000",
    "undersokelsestid": "Barnevern ferdig innen tre måneder", "bekymringsmeldinger": "Barn med bekymringsmelding", "barnevernstiltak": "Barn med barnevernstiltak",
    "barn-per-saksbehandler": "Barn per saksbehandler i barnevernet", "barnevernkroner": "Barnevern, kr per barn", "sosialhjelp": "Sosialhjelp per 1 000",
    "barn-i-sosialhjelp": "Barn i familier med sosialhjelp per 1 000", "kommunale-boliger": "Kommunale boliger per 1 000", "boligavslag": "Avslag på kommunal bolig",
    "startlan": "Startlån per 1 000", "introdeltakere": "Introduksjonsstønad per 1 000", "etter-introprogram": "I jobb eller skole etter introprogram",
    "introkroner": "Introordning, tusen kr per mottaker", "byggesak-tolv-uker": "Byggesak med tolvukersfrist", "byggesak-tre-uker": "Byggesak med treukersfrist",
    "dispensasjoner": "Byggesaker med dispensasjon", "planforslag": "Tid for planforslag", "byggesaksgebyr": "Gebyr for enebolig", "sysselsatte": "I arbeid, 15–74 år",
    "arbeidsplasser": "Arbeidsplasser per 100 i arbeid", "pendling": "Reiser til jobb i en annen kommune", "privat-sektor": "Jobber i privat sektor", "nye-foretak": "Nye foretak per 1 000", "sykefravaer": "Sykefravær, fire kvartaler", "veikroner": "Vei, kr per kilometer",
    "veivedlikehold": "Veipenger til vedlikehold", "sykkelvei": "Veier for syklende", "lekkasje": "Drikkevann som lekker", "vannror": "Vannrør fornyet i året",
    "avlopsror": "Avløpsrør fornyet i året", "rensekrav": "Bor med rensing under kravet", "vanngebyr": "Vanngebyr", "avlopsgebyr": "Avløpsgebyr", "avfallsgebyr": "Avfallsgebyr",
    "gjenvinning": "Avfall som gjenvinnes", "dyrka-jord": "Dyrka jord omdisponert", "planer-natur": "Nye planer for natur og klima", "byggesak-vern": "Ja til bygging i vernede områder",
    "rekreasjon": "Areal til lek og rekreasjon", "bibliotekbesok": "Bibliotekbesøk per innbygger", "kulturskole": "Barn i kulturskolen", "kulturskoleko": "Barn i kulturskolekø",
    "branntilsyn": "Branntilsyn i risikobygg", "bygningsbranner": "Bygningsbranner per 1 000", "brannarsverk": "Brannvern, årsverk per 1 000",
    "vedlikehold": "Vedlikehold av bygg, kr per m²", "energibruk": "Energibruk per m²", "energikroner": "Energi, kr per m²", "driftsresultat": "Netto driftsresultat",
    "sparepenger": "Sparepenger", "gjeld": "Netto lånegjeld", "arsverk": "Årsverk i kommunen per 1 000", "administrasjon": "Årsverk i administrasjon",
    "pa-plass": "Ansatte på jobb, uten langt fravær",
}
# The laws that govern a service in service_use.json.
LAWS_OF_USE = {
    "kindergarten": ["2005-06-17-64"], "school": ["2023-06-09-30", "2003-07-04-84"], "after_school": ["2023-06-09-30"], "upper_secondary": ["2023-06-09-30", "2003-07-04-84"],
    "university": ["2024-03-08-9"], "child_welfare": ["2021-06-18-97"], "hospital": ["1999-07-02-61", "1999-07-02-63"], "mental_health": ["1999-07-02-62", "1999-07-02-61"],
    "home_care": ["2011-06-24-30", "1999-07-02-63"], "nursing_home": ["2011-06-24-30", "1999-07-02-63"],
}
# The fields of service types that belong to a topic.
FIELDS = {
    "Skole og SFO": ["Skole og SFO", "Voksenopplæring og videregående"], "Barnehage": ["Barnehage"], "Eldre og omsorg": ["Helse og omsorg"],
    "Helse": ["Helse og omsorg", "Miljø og helsevern"], "Barnevern": ["Barnevern", "Barn, unge og familie"], "Sosialhjelp og bolig": ["Sosiale tjenester og bolig"],
    "Integrering": ["Integrering"], "Plan og byggesak": ["Plan, bygg og eiendom"], "Næring og arbeid": ["Næring og bevilling"], "Vei og trafikk": ["Vei, parkering og transport"],
    "Vann, avløp og avfall": ["Vann, avløp og avfall"], "Klima og natur": ["Landbruk, vilt og natur"], "Kultur og fritid": ["Kultur, idrett og frivillighet"],
    "Beredskap og brann": ["Brann og beredskap"], "Økonomi og gjeld": ["Faktura og digitale tjenester", "Eiendomsskatt"],
    "Befolkning og levekår": ["Demokrati og innsyn", "Gravferd og vigsel"],
}
# The place of the topic a measure of the outlook belongs to.
OUTLOOK_TOPIC = {
    "fh-low-income-children": 0, "fh-bullying": 1, "fh-loneliness": 4, "fh-mental-health-young": 4, "fh-flu-vaccine": 4, "fh-neet": 9, "fh-living-alone-75": 3, "fh-meeting-places": 13,
    "fhi-water-steady": 11, "fhi-water-interrupted": 11, "fhi-water-clean": 11,
}
UNITS = {"prosent": "%", "kroner": "kr", "tusen kroner": "", "dager": "dager", "kWh": "kWh", "dekar": "dekar", "timer": "timer"}
OUTLOOK_UNITS = {"prosent": "%", "cm": "cm", "centimeter": "cm", "per 1000": "per 1 000", "per 1 000": "per 1 000"}
PLACES = ("lowest", "low", "middle", "high", "highest")
YEARS = 5
SPREAD = ("tenth", "quarter", "median", "three_quarters", "nine_tenths", "kommuner")


def _group(topic_id: str, figure: dict[str, Any]) -> str:
    if topic_id == "befolkning-og-levekar" or figure["id"] in ("sysselsatte", "sykefravaer"):
        return "Demografi"
    return "Økonomi" if figure["unit"] in ("kroner", "tusen kroner") or topic_id in ("okonomi", "arbeidsgiver") else "Tjenester"


def _users(source: Source, folk: dict[str, Any] | None) -> dict[int, list[Any]]:
    """For a law, the users of the largest service it governs: now, and in 2040 when each age uses it as today. Empty without the residents by age."""
    if not folk:
        return {}
    cuts, first = folk["cuts"], folk["y"]
    residents = [[sum(years[at][i] for years in folk["k"].values()) for i in range(len(cuts))] for at in (0, 2040 - first)]
    out: dict[int, list[Any]] = {}
    for service in folk["s"]:
        users = [0.0, 0.0]
        for age_from, age_to, number in service["ages"]:
            of_age = [i for i, cut in enumerate(cuts) if cut >= age_from and (age_to is None or cut <= age_to)]
            now = sum(residents[0][i] for i in of_age)
            for year in (0, 1):
                users[year] += number * sum(residents[year][i] for i in of_age) / now
        for law in LAWS_OF_USE.get(service["id"], ()):
            number = source.rules.get("law:" + law)
            if number is not None and (number not in out or out[number][1] < users[0]):
                out[number] = [service["n"], round(users[0]), round(users[1]), service["many"]]
    return out


def _costs(source: Source) -> dict[str, list[Any]]:
    functions = {f["code"]: f for f in source.read("kostra_functions.json")["functions"]}
    out = {}
    for service_id, service in source.read("section_services.json")["services"].items():
        if found := [functions[code] for code in service["kostra_functions"] if code in functions]:
            out[service_id.split(":", 1)[1]] = [", ".join(f["label"] for f in found), round(sum(f["net_operating_expenditure"] or 0 for f in found) / 1e6, 2)]
    return out


def duty_counts(ministries: dict[str, Any], rules: dict[str, int]) -> tuple[dict[int, int], list[int | None]]:
    """The sections of each law and regulation that may put a duty on a kommune, from both lists, and the totals the page says beside them (issue #1264).

    The first list is ``duty_candidates``, the second ``more_duties`` (null in a build without it). The build holds that no section is on both
    ("more duties: no section is also a duty candidate"), so the two counts of a document are added and no section is counted twice.
    ``lists`` is ``[first, second, found by a model]`` over the documents counted; ``second`` and the last are None when the build has no second list.
    The last is part of the second, stated apart because a count of finds by a model is always said apart."""
    first, more = ministries["duty_candidates"] or {}, ministries.get("more_duties")
    second = {i: m["found"] for i, m in (more or {}).items()}
    duty = {rules[i]: n for i in sorted(first.keys() | second.keys()) if i in rules and (n := first.get(i, 0) + second.get(i, 0))}
    counted = lambda numbers: sum(n for i, n in numbers.items() if i in rules)  # noqa: E731
    by_model = {i: m["found_by_a_model"] for i, m in (more or {}).items()}
    return duty, [counted(first), None if more is None else counted(second), None if more is None else counted(by_model)]


def quarters_note(f: dict[str, Any]) -> str | None:
    """What a figure by quarter is, in words beside it: which four quarters each year's figure is the average of (issue #1525). None for a figure of a year."""
    if not f.get("quarters"):
        return None
    return (f"Snittet av fire kvartaler, regnet ut her fra SSBs tall for hvert kvartal. {f['year']}: {f['period']}. Årene før: de fire kvartalene til og med "
            f"{f['quarters'][-1][5]}. kvartal det året. En kommune som mangler tall for ett av kvartalene, har ikke noe snitt.")


def write_table(files: Files, k: Kommuner, folk: dict[str, Any] | None) -> None:
    source = k.source
    figures_of = {code: source.read(f"kommune_topics/{code}.json")["figures"] for code in k.codes}
    figures, values, topics = [], [], []
    for topic in source.read("topics.json")["topics"]:
        topics.append([topic["label"], [source.rules[law["id"]] for law in topic["laws"] if law["id"] in source.rules]])
        for f in topic["figures"]:
            figures.append([f["id"], SHORT.get(f["id"]) or topic["label"] + ", kr per innb.", f["label"], topic["label"], _group(topic["id"], f), UNITS.get(f["unit"], ""), f["decimals"], f["year"],
                            f["table_number"], f["exact"].startswith("https://data.ssb.no"), quarters_note(f)])
            values.append([(figures_of[code].get(f["id"]) or {}).get("value") for code in k.codes])
    services: dict[str, tuple[int, str]] = {}
    number = lambda service_id, label: services.setdefault(service_id, (len(services), label))[0]  # noqa: E731
    pages, forms, laws, links = [], [], [], {}
    for code in k.codes:
        page = {number(s["id"], s["label"]): s["pages"][0]["url"] for s in k.local[code]["service_pages"] if s["pages"]}
        form: dict[int, str] = {}
        for s in k.local[code]["service_forms"]:
            if s.get("service_type") and s["forms"]:
                form.setdefault(number(s["service_type"]["id"], s["service_type"]["label"]), s["forms"][0]["url"])
        count: dict[int, int] = defaultdict(int)
        for regulation in k.local[code]["local_regulations"]:
            for document_id in {b["document_id"] for b in regulation["legal_basis"]} & source.rules.keys():
                count[source.rules[document_id]] += 1
        pages.append(sorted(page))
        forms.append(sorted(form))
        laws.append(sorted(([law, n] for law, n in count.items()), key=lambda pair: (-pair[1], pair[0])))
        links[code] = {**form, **page}
    duty, lists = duty_counts(source.read("ministries.json"), source.rules)
    files.write("kom.json", {"fig": figures, "v": values, "top": topics, "st": [label for _, label in services.values()], "stid": [i.split(":", 1)[1] for i in services], "page": pages, "form": forms, "law": laws,
                             "use": _users(source, folk), "cost": _costs(source), "duty": duty, "dl": lists})
    files.write("kom-lenker.json", links)


# --- the work surface of one kommune

def _claims(source: Source, claims: list[dict[str, Any]]) -> list[list[Any]]:
    return [[c["text"], [[source.rules[s["document_id"]], s["section_number"]] for s in c["sections"] if s["document_id"] in source.rules]] for c in claims]


def _figure(source: Source, f: dict[str, Any], sizes: int, years: list[str]) -> dict[str, Any]:
    spread: list[list[Any] | None] = []
    for size in range(sizes):
        row = next((s for s in f["sizes"] if s["size"] == size and s["median"] is not None and s["quarter"] is not None), None)
        spread.append([row[name] for name in SPREAD] if row else None)
    ask = f["ask"] or {}
    return {"c": f["country"], "s": spread, "y": years, "cy": [(f["country_years"] or {}).get(year) for year in years], "u": f["exact"],
            **{short: _claims(source, ask[name]["claims"]) if ask.get(name) else None for short, name in (("h", "high"), ("l", "low"))}}


def _outlook_topic(measure: str, topic: str) -> int:
    return OUTLOOK_TOPIC.get(measure, {"climate": 12, "preparedness": 14, "hazard": 14, "supply": 14}.get(topic, 0))


def _span(period: str) -> str:
    """The years of a period as a reader writes them: "2021-01-01/2025-12-31" and "2071-2100" are spans of years."""
    return re.sub(r"^(\d{4})(?:-\d\d-\d\d/|-)(\d{4})(?:-\d\d-\d\d)?$", r"\1–\2", period)


def grant_of(own: dict[str, Any]) -> list[Any]:
    """The state's general grant to one kommune: ``[rammetilskudd, change, per_resident, page_url, changes, annex_url]``, in 1,000 kroner.
    ``changes`` are the ministry's own changes to the proposal, one for each of ``CHANGES`` and in its order, as ``km.json`` ``gk`` names them (issue #1356).
    In a build without the annex every place is null, and the page says that it has no figure."""
    from ..steps.stategrants import CHANGES  # here, since the build's steps import this package through ``privacy``

    grants = own["state_grants"] or {}
    return [*(grants.get(name) for name in ("rammetilskudd", "change", "per_resident", "page_url")),
            [grants[name] for name in CHANGES] if grants else None, grants.get("annex_url")]


def _one(k: Kommuner, code: str, years: list[str], measures: dict[str, list[Any]]) -> dict[str, Any]:
    source, own, topics = k.source, k.own[code], k.source.read(f"kommune_topics/{code}.json")
    outlook = []
    for row in own["outlook"]:
        if not row["figures"]:
            continue
        last, country = row["figures"][-1], (row["country"] or [None])[-1]
        measures.setdefault(row["id"], [row["label"], row["basis"], _outlook_topic(row["id"], row["topic"]), row.get("note"), row.get("page"), row.get("publisher"),
                                        OUTLOOK_UNITS.get(row.get("unit"), row.get("unit") or ""),
                                        next(([source.rules[t["document_id"]], t["section_number"]] for t in row["ties"] if t["kind"] == "law" and t["document_id"] in source.rules), None)])
        # Where there is neither a figure nor an answer, the mark says why: "not mapped" must never look like nothing to see.
        outlook.append([row["id"], next((last[k] for k in ("text", "value", "mark") if last[k] is not None), None), _span(last["period"]), country[1] if country else None, last["url"]])
    place = lambda name: PLACES.index(name) if name in PLACES else -1  # noqa: E731
    buildings = (own["buildings"] or [None])[-1]
    return {"z": topics["size"], "f": {i: [place(f["place"]), place(f["place_before"]), [f["years"].get(year) for year in years], int(bool(f["doubtful"])), f["value"]] for i, f in topics["figures"].items()},
            "o": outlook, "g": grant_of(own), "rb": on_robek(own),
            "b": [buildings[name] for name in ("year", "owned_m2", "maintenance_per_m2", "maintenance_per_m2_without_oslo")] if buildings else None}


def write_work_surface(files: Files, k: Kommuner) -> None:
    source, content = k.source, k.source.read("topics.json")
    years = [str(int(k.year) - i) for i in reversed(range(YEARS))]
    fields = {service["field"] for service in source.service_types}
    topics, figures = [], {}
    for topic in content["topics"]:
        for f in topic["figures"]:
            figures[f["id"]] = _figure(source, f, len(content["sizes"]), years)
        topics.append({"id": topic["id"], "n": topic["label"], "cov": topic["covers"], "dec": _claims(source, topic["decides"]["claims"]), "mark": topic["decides"]["mark"],
                       "ways": [[*(_claims(source, way[side]) for side in ("what", "for", "against")), way["mark"]] for way in topic["ways"]],
                       "gr": [[g[k] for k in ("title", "publisher", "url", "says", "money", "deadline", "ends_on", "read_on")] for g in topic.get("grants", [])],
                       "ah": [[g[k] for k in ("title", "publisher", "url", "says", "said_on", "read_again")] for g in topic.get("ahead", [])],
                       "laws": [source.rules[law["id"]] for law in topic["laws"] if law["id"] in source.rules], "f": [f["id"] for f in topic["figures"]],
                       "area": [name for name in FIELDS.get(topic["label"], ()) if name in fields]})
    measures: dict[str, list[Any]] = {}
    counties: dict[str, dict[str, Any]] = defaultdict(dict)
    for code in k.codes:
        counties[code[:2]][code] = _one(k, code, years, measures)
    from ..steps.stategrants import CHANGES  # here, since the build's steps import this package through ``privacy``

    files.write("km.json", {"t": topics, "f": figures, "o": measures, "z": content["sizes"], "gk": list(CHANGES.values())})
    for county, kommuner in counties.items():
        files.write(f"km-{county}.json", kommuner)
