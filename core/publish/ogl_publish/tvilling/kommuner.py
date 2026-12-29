"""The kommuner: the parts ``kom`` and ``geo`` of ``data.json``, the residents by age (``lag-folk.json``) and each kommune's own regulations (``lok-*.json``)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from functools import cached_property
from typing import Any

from .common import Files, Source, key
from .texts import Documents

COUNTIES = {"03": "Oslo", "11": "Rogaland", "15": "Møre og Romsdal", "18": "Nordland", "31": "Østfold", "32": "Akershus", "33": "Buskerud", "34": "Innlandet", "39": "Vestfold", "40": "Telemark",
            "42": "Agder", "46": "Vestland", "50": "Trøndelag", "55": "Troms", "56": "Finnmark"}
# Counties a law can still name, by the first digits of the kommuner that lie there now.
EARLIER_COUNTIES = {"Hedmark": "34", "Oppland": "34", "Hordaland": "46", "Sogn og Fjordane": "46", "Aust-Agder": "42", "Vest-Agder": "42", "Sør-Trøndelag": "50", "Nord-Trøndelag": "50"}
SINCE = 2014
# What a kommune uses on each group of services, by KOSTRA function. What is in none of them is "Teknisk, kultur og annet".
USES = (("Barnehage", ("201", "211", "221")), ("Skole og SFO", ("202", "213", "215", "222", "223")), ("Omsorg", ("234", "253", "256", "257", "258", "261")),
        ("Helse og sosialt", ("232", "233", "241", "242", "243", "265", "275", "276", "281", "283")), ("Barnevern", ("244", "251", "252")))
CARE = ("234", "253", "257", "258", "261")
ADMINISTRATION = "120"
MEASURES = ("climate-sea-level", "climate-precipitation", "fh-low-income-children", "fh-loneliness", "fh-neet", "fh-living-alone-75")
KEY_FIGURES = ("free_reserve", "net_loan_debt", "net_operating_result")


class Kommuner:
    """Every kommune's own files of the export, read once."""

    def __init__(self, source: Source) -> None:
        self.source, self.codes = source, source.kommune_codes
        self.at = {code: i for i, code in enumerate(self.codes)}
        spending = source.read("kommune_spending.json")
        self.spending = spending["functions"]
        self.year, self.people_year = spending["year"], spending["residents_year"]
        self.names = {code: name.split(" - ") for code, name, _ in spending["kommuner"]}
        self.people = {code: people for code, _, people in spending["kommuner"]}
        self.own = {code: source.read(f"kommune/{code}.json") for code in self.codes}

    @cached_property
    def local(self) -> dict[str, dict[str, Any]]:
        empty = {"service_pages": [], "service_forms": [], "local_regulations": []}
        return {code: self.source.read(f"kommune_local/{code}.json") if self.source.has(f"kommune_local/{code}.json") else empty for code in self.codes}

    def per_resident(self, code: str, functions: tuple[str, ...]) -> int | None:
        """Kroner for each resident; the figures are in 1000 kroner. None when SSB has none of them."""
        found = [self.spending[f][self.at[code]] for f in functions if f in self.spending]
        found = [n for n in found if n is not None]
        return round(sum(found) * 1000 / self.people[code]) if found else None


def _last_year(period: str) -> str | None:
    """2022-2024 as 2024, and 2023/24-2025/26 as 2026: the last year of the period."""
    m = re.search(r"(\d{4}|\d\d)$", period)
    return ("20" + m[1])[-4:] if m else None


def _population(k: Kommuner, pack: dict[str, Any]) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]], dict[str, dict[str, list[int]]]]:
    """The share of 80 and older and the change since this year, in per cent, and the residents in four ages. Every year from the pack; without it the four years the build has."""
    ages = pack.get("ages")
    old, change, groups = {}, {}, {}
    for code in k.codes:
        if ages:
            four = {str(ages["from"] + i): [sum(year[:18]), sum(year[18:67]), sum(year[67:80]), sum(year[80:])] for i, year in enumerate(ages["kommuner"][code])}
            groups["k" + code] = four
            everyone, eighty = {y: sum(n) for y, n in four.items()}, {y: n[3] for y, n in four.items()}
        else:
            rows = [r for r in k.own[code]["population"] if r["series"] in ("registered", "MMMM")]
            everyone, eighty = ({r["year"]: r["residents"] for r in rows if r["group_id"] == f"group:age:{g}"} for g in ("all", "80+"))
        first = everyone[min(everyone)]
        old[code] = {y: round(100 * eighty[y] / n, 1) for y, n in sorted(everyone.items())}
        change[code] = {y: round(100 * (n / first - 1), 1) for y, n in sorted(everyone.items())}
    return old, change, groups


def _measures(k: Kommuner, pack: dict[str, Any]) -> tuple[dict[str, dict[str, dict[str, Any]]], dict[str, Any]]:
    m: dict[str, dict[str, dict[str, Any]]] = {name: {} for name in (*KEY_FIGURES, *MEASURES, "ros", "grant", "care", "adm")}
    m["old"], m["people"], ages = _population(k, pack)
    administration = pack.get("administration") or {}
    for code in k.codes:
        own = k.own[code]
        for name in KEY_FIGURES:
            if found := {r["year"]: r["value"] for r in own["key_figures"] if r["figure"] == name and r["value"] is not None}:
                m[name][code] = found
        for row in own["outlook"]:
            if row["id"] in MEASURES:
                if found := {_last_year(f["period"]): f["value"] for f in row["figures"] or [] if f["value"] is not None and _last_year(f["period"])}:
                    m[row["id"]][code] = found
            elif row["id"] == "dsb-ku-ros-year":
                if found := {_last_year(f["period"]): int(f["text"]) for f in row["figures"] or [] if re.fullmatch(r"\d{4}", f["text"] or "")}:
                    m["ros"][code] = found
        grants = own["state_grants"]
        if grants and grants["change"] is not None:
            m["grant"][code] = {str(grants["year"]): round(grants["change"] * 1000 / k.people[code])}
        for name, functions in (("care", CARE), ("adm", (ADMINISTRATION,))):
            if (kroner := k.per_resident(code, functions)) is not None:
                m[name][code] = {k.year: kroner}
        if code in administration:
            m["adm"][code] = {**administration[code], **m["adm"].get(code, {})}
    return m, ages


def on_robek(own: dict[str, Any]) -> bool | None:
    """Whether the kommune is on ROBEK. None when the build has not read the register: "not on the list" would then be a guess."""
    return own["robek"]["listed"] if own.get("robek") else None


def robek_of(own: dict[str, Any]) -> dict[str, Any]:
    """The day the list is of, and where it was read: a copy is named as one (AGENTS.md rule 2). The register is the same for every kommune."""
    register = own.get("robek") or {}
    return {"robek_on": (register.get("as_of") or "")[:10] or None, "robek_from": [register[name] for name in ("read_from", "read_from_url", "register_url")] if register else None}


def kom(k: Kommuner, pack: dict[str, Any]) -> dict[str, Any]:
    measures, ages = _measures(k, pack)
    bydeler = pack.get("bydeler") or {"rows": [], "measures": {name: {} for name in ("b-old", "b-small", "b-school", "b-people")}, "ages": {}}
    uses = {}
    for code in k.codes:
        named = [k.per_resident(code, functions) or 0 for _, functions in USES]
        rest = tuple(f for f in k.spending if f != ADMINISTRATION and not any(f in functions for _, functions in USES))
        uses["k" + code] = [*named, k.per_resident(code, rest) or 0]
    return {"rows": [[code, k.names[code][0], COUNTIES[code[:2]], k.people[code], listed if (listed := on_robek(k.own[code])) is None else int(listed)] for code in k.codes],
            **robek_of(k.own[k.codes[0]]), "bydel": bydeler["rows"], "m": {**measures, **bydeler["measures"]}, "age": {**ages, **bydeler["ages"]},
            "use": {"names": [name for name, _ in USES] + ["Teknisk, kultur og annet"], "k": uses}}


# --- which kommuner a national rule names, and which have rules of their own under it

def _alternatives(names: Any) -> str:
    return "(?:" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + ")"


def _places(k: Kommuner, before: dict[str, list[str]]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """The kommuner by every name they have or have had, and the counties by their first digits. An earlier name that led to kommuner in two counties says nothing for sure and is left out."""
    now = {name: {code} for code, names in k.names.items() for name in names}
    earlier: dict[str, set[str]] = defaultdict(set)
    for code, own in k.own.items():
        for row in own["earlier_numbers"]:
            earlier[row["old_name"].split(" - ")[0]].add(code)
    for name, codes in before.items():  # the pack's: every name since 1994, where the build has the newest changes only
        earlier[name] |= set(codes) & k.at.keys()
    return {**{name: codes for name, codes in earlier.items() if name not in now and len({c[:2] for c in codes}) == 1}, **now}, {**{name: code for code, name in COUNTIES.items()}, **EARLIER_COUNTIES}


def _named(k: Kommuner, documents: Documents, before: dict[str, list[str]]) -> dict[int, list[list[Any]]]:
    """``{document: [[kommune, section number], …]}``, only where the words say that it is a kommune or a county: "Alta kommune", "kommunene Røros og Tydal", "Finnmark fylke"."""
    kommuner, counties = _places(k, before)
    one, county = _alternatives(kommuner), _alternatives(counties)
    several = lambda name: name + r"(?:(?:, og |, | og | eller )" + name + ")*"  # noqa: E731
    before, after = r"(?<![\wæøåÆØÅ-])", r"(?![\wæøåÆØÅ-])"
    patterns = ((re.compile(before + "(" + several(one) + r")(?: herreds)? (?:kommune|kommuner|kommunar)(?![\wæøå])"), False),
                (re.compile(r"kommun(?:ene|ane) (" + several(one) + ")" + after), False),
                (re.compile(before + "(" + several(county) + r") (?:fylke|fylker|fylkeskommune|fylkeskommuner)(?![\wæøå])"), True),
                (re.compile(r"fylk(?:ene|a) (" + several(county) + ")" + after), True),
                (re.compile(r"i (Finnmark|Troms|Nordland)" + after + "(?! og Troms fylkesting)"), True))
    name_of = {False: re.compile(one), True: re.compile(county)}
    out = {}
    for document_id, number in k.source.rules.items():
        found: dict[int, str] = {}
        for section_number, _, text, *_ in documents.texts[key(document_id)]["s"]:
            if not text or not re.search(r"kommun|fylke|i Finnmark|i Troms|i Nordland", text):
                continue
            for pattern, is_county in patterns:
                for m in pattern.finditer(text):
                    for name in name_of[is_county].findall(m[1]):
                        for code in (c for c in k.codes if c[:2] == counties[name]) if is_county else sorted(kommuner[name]):
                            found.setdefault(k.at[code], section_number)
        if found:
            out[number] = [[i, n] for i, n in found.items()]
    return out


def geo(k: Kommuner, documents: Documents, pack: dict[str, Any]) -> dict[str, Any]:
    labels = {f["code"]: f["label"] for f in k.source.read("kostra_functions.json")["functions"]}
    under: dict[int, Counter[int]] = defaultdict(Counter)
    years = []
    for i, code in enumerate(k.codes):
        regulations = k.local[code]["local_regulations"]
        for regulation in regulations:
            for document_id in {b["document_id"] for b in regulation["legal_basis"]} & k.source.rules.keys():
                under[k.source.rules[document_id]][i] += 1
        years.append([sum(1 for r in regulations if r["date"][:4] <= str(year)) for year in range(SINCE, k.source.last_day.year + 1)])
    return {"named": _named(k, documents, pack.get("earlier_names") or {}), "local": {number: [[i, n] for i, n in count.items()] for number, count in sorted(under.items())}, "year": years,
            "fn": [[code, labels.get(code, code), [k.per_resident(c, (code,)) for c in k.codes]] for code in k.spending],
            "grant": [(k.own[code]["state_grants"] or {}).get("rammetilskudd") for code in k.codes]}


# --- the files

def write_regulations(files: Files, k: Kommuner) -> None:
    """One file for each county: ``{kommune: [[title, date, id at Lovdata, what it rests on]]}``, newest first."""
    counties: dict[str, dict[str, Any]] = defaultdict(dict)
    for code in k.codes:
        rows = sorted(k.local[code]["local_regulations"], key=lambda r: r["date"], reverse=True)
        counties[code[:2]][code] = [[r["title"], r["date"], r["dokid"], [[key(b["document_id"]) if b["document_id"] else None, b["section_number"], b["document_short_title"] or b["document_title"]]
                                                                         for b in r["legal_basis"][:3]]] for r in rows]
    for county, kommuner in counties.items():
        files.write(f"lok-{county}.json", kommuner)


def folk(source: Source, pack: dict[str, Any]) -> dict[str, Any] | None:
    """The residents by age for every kommune and year, joined where no service, tax or pension tells two ages apart. None without the pack."""
    if not pack.get("ages"):
        return None
    ages, money = pack["ages"], pack.get("money_by_age") or {}
    services = source.read("service_use.json")["services"]
    cuts = {0, 6, 20, 67, 80, *(a["age_from"] for s in services for a in s["ages"]), *(a["age_to"] + 1 for s in services for a in s["ages"] if a["age_to"] is not None),
            *(edge for rows in money.values() for a, b, _ in rows["ages"] for edge in (a, None if b is None else b + 1) if edge is not None)}
    cuts = sorted(c for c in cuts if c < 105)
    join = lambda year: [sum(year[a:b]) for a, b in zip(cuts, [*cuts[1:], None])]  # noqa: E731
    out = {"cuts": cuts, "y": ages["from"], "k": {code: [join(year) for year in years] for code, years in ages["kommuner"].items()},
           "s": [{"id": s["service"], "n": s["title"], "one": s["kroner_for_one"], "many": s["many"], "what": s["what"], "links": [[link["words"], link["url"]] for link in s["links"]],
                  "ages": [[a["age_from"], a["age_to"], a["users"]] for a in s["ages"]]} for s in services]}
    for name in ("tax", "pen"):
        if name in money:
            out[name] = {"y": money[name]["year"], "rate": [next((n for a, b, n in money[name]["ages"] if a <= cut and (b is None or cut <= b)), 0) for cut in cuts]}
    return out


