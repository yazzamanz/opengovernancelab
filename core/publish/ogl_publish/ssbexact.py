"""The address of exactly the figure a text names, at SSB: the kommune, the row and the year, and nothing else (issue #582).

A link to the front of a table leaves the reader to find the kommune, the row and the year among thousands. SSB's open API
answers a plain page for a selection, so a link can open on the one figure. The address is made here and put in the build;
nothing is asked for, neither by the build nor by the page. The reader opens it, or does not.

Each part is ``{"label", "url", "value", "rows"}``: what the reader finds there, the address, our own figure for it, and how many
rows the address gives. With more than one, SSB does not print the figure: their sum is ours, and the label says so. ``scripts/exact_figures.py`` holds the two against
each other. A figure this module has no selection for gets no part, and keeps its link to the whole table.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from urllib.parse import parse_qsl, quote, urlsplit

BASE = "https://data.ssb.no/api/pxwebapi/v2/tables/"
REGISTERED, PROJECTED, ACCOUNTS, KEY_FIGURES = "07459", "14746", "12367", "12143"
NATIONAL = "14740"   # the projection for the whole country, whose alternatives have three letters
COUNTRY_OF_KOMMUNER = "EAK"  # SSB's code for all the kommuner in its accounts
_CONTENTS = {"MMMM": "Personer", "LLML": "Personer1", "HHMH": "Personer2"}  # SSB's alternatives in table 14746
_SERIES = {"MMMM": "hovedalternativet", "LLML": "lav vekst", "HHMH": "høy vekst"}
# SSB's own groups of ages, so that the reader meets one row and not one for each age: (from, to) -> (SSB's grouping, its code there).
_GROUPS = {("80", None): ("agg_Funksjonell5", "F6"), ("6", "15"): ("agg_Funksjonell1a", "F302"), ("1", "5"): ("agg_Funksjonell4", "F312"), ("0", "17"): ("agg_Funksjonell8", "I340")}
# A column of service_area_cost_kommune -> SSB's type of spending or income, and its name in words.
ARTS = {"net": ("AGD2", "netto utgift"), "gross": ("AGD10", "brutto utgift"), "own_production": ("AGD4", "egen produksjon"), "purchased_production": ("AGD51", "kjøp fra andre"),
        "transfers": ("AG34", "overføringer"), "user_fees": ("A600", "brukerbetaling"), "operating_income": ("AGD14", "driftsinntekter")}
KEYS = {"net_operating_result": ("AGD23", "netto driftsresultat"), "free_reserve": ("56", "disposisjonsfond"), "net_loan_debt": ("KG31", "netto lånegjeld"),
        "uncovered_overspending": ("5900", "merforbruk i driftsregnskapet"), "net_interest": ("AGD97", "netto renter")}

# A line of cost -> SSB's table of its users, the figure, and the choice in every other variable. As ``ssb_pxweb.users`` reads them.
USERS = {"cost:barnehage": ("14522", "KOSbhgbarn0000", {"KOKalder0000": "F001-005", "KOKeierforhold0000": "0", "KOKoppholdstid0000": "0000"}, "barn i barnehage")}
_STATBANK = re.compile(r"https://www\.ssb\.no/statbank/table/(\d{5})")


def _address(table: str, select: Sequence[tuple[str, str]]) -> str:
    # Written out by hand: brackets, a plus and the letters of a code must reach SSB as they are.
    said = [("lang", "no"), ("outputFormat", "html"), ("outputFormatParams", "IncludeTitle"), *select]
    return BASE + table + "/data?" + "&".join(f"{quote(k, safe='')}={quote(v, safe=',')}" for k, v in said)


def _in_words(group: str) -> str:
    if group == "all":
        return "Innbyggere i alt"
    first, last = _ages(group)
    return f"Innbyggere {first} år og eldre" if last is None else f"Innbyggere {first} år" if first == last else f"Innbyggere {first}–{last} år"


def _ages(group: str) -> tuple[str, str | None]:
    if group.endswith("+"):
        return group[:-1], None
    first, _, last = group.partition("-")
    return first, last


def residents(region: str, group: str, year: str, value: float, alternative: str | None = None) -> dict[str, Any] | None:
    """Residents of one age group (``80+``, ``6-15`` or ``all``) in one year: registered, or in one of SSB's alternatives."""
    contents = _CONTENTS.get(alternative) if alternative else "Personer1"
    if contents is None:
        return None
    select = [("valueCodes[Region]", region)]
    label, rows = _in_words(group), 1
    if group != "all":  # left out, SSB sums every age, as it sums women and men
        first, last = _ages(group)
        if (first, last) in _GROUPS:
            grouping, code = _GROUPS[(first, last)]
            select += [("codelist[Alder]", grouping), ("outputValues[Alder]", "aggregated"), ("valueCodes[Alder]", code)]
        else:
            ages = [f"{age:03d}" for age in range(int(first), int(last or 104) + 1)] + ([] if last else ["105+"])
            select.append(("valueCodes[Alder]", ",".join(ages)))
            label, rows = label + ", alder for alder", len(ages)
    select += [("valueCodes[ContentsCode]", contents), ("valueCodes[Tid]", year)]
    return {"label": f"{label}, {year}" + (f", {_SERIES[alternative]}" if alternative else ""), "url": _address(PROJECTED if alternative else REGISTERED, select), "value": value, "rows": rows}


def national_ahead(group: str, year: str, value: float) -> dict[str, Any]:
    """Residents of the whole country of one age group in a coming year, in SSB's main alternative (table 14740). SSB adds women and men; the ages are rows."""
    select = [("valueCodes[InnvandrLandbakgr]", "00"), ("valueCodes[Framskriv]", "MMM"), ("valueCodes[ContentsCode]", "Folkemengde"), ("valueCodes[Tid]", year)]
    label, rows = _in_words(group), 1
    if group != "all":
        first, last = _ages(group)
        ages = [f"{age:03d}" for age in range(int(first), int(last or 104) + 1)] + ([] if last else ["105+"])
        select, rows = [("valueCodes[Alder]", ",".join(ages)), *select], len(ages)
        label += ", alder for alder" if rows > 1 else ""
    return {"label": f"{label}, {year}, {_SERIES['MMMM']}", "url": _address(NATIONAL, select), "value": value, "rows": rows}


def as_asked(asked: str, label: str, times: Sequence[str], value: float) -> dict[str, Any] | None:
    """The figure behind the very question the connector asked SSB (``asked``, its address), for ``times`` and no others (the four quarters of a year are added up). None when another choice than the time is open:
    then the address would give more than the figure."""
    chosen = [(k, v) for k, v in parse_qsl(urlsplit(asked).query, keep_blank_values=True) if k.startswith("valueCodes[") and k != "valueCodes[Tid]"]
    table = re.search(r"/tables/(\d{5})/data$", urlsplit(asked).path)
    if not table or not chosen or not times or any(not v or re.search(r"[*?()]", v) for _, v in chosen):
        return None
    rows = len(times)
    for _, v in chosen:
        rows *= len(v.split(","))
    return {"label": label + (f", {rows} kvartaler som legges sammen" if rows == len(times) > 1 else f", {rows} rader som legges sammen" if rows > 1 else ""), "url": _address(table[1], [*chosen, ("valueCodes[Tid]", ",".join(times))]), "value": value, "rows": rows}


def spending(region: str, functions: Sequence[str], column: str, year: str, value: float) -> dict[str, Any] | None:
    """What the kommune spent on the KOSTRA functions of one line of cost, in 1000 kroner."""
    if column not in ARTS or not functions:
        return None
    art, words = ARTS[column]
    return {"label": f"{words[0].upper()}{words[1:]}, {year}" + (f", {len(functions)} rader som legges sammen" if len(functions) > 1 else ""),
            "url": _address(ACCOUNTS, [("valueCodes[KOKkommuneregion0000]", region), ("valueCodes[KOKregnskapsomfa0000]", "A"), ("valueCodes[KOKfunksjon0000]", ",".join(functions)),
                                       ("valueCodes[KOKart0000]", art), ("valueCodes[ContentsCode]", "KOSbelop0000"), ("valueCodes[Tid]", year)]), "value": value, "rows": len(functions)}


def key_figure(region: str, figure: str, year: str, value: float) -> dict[str, Any] | None:
    """One key figure of the kommune's economy, in per cent of its income; ``EAK`` is all the kommuner."""
    if figure not in KEYS:
        return None
    code, words = KEYS[figure]
    return {"label": f"{words[0].upper()}{words[1:]}, {year}" + (", landet" if region == COUNTRY_OF_KOMMUNER else ""),
            "url": _address(KEY_FIGURES, [("valueCodes[KOKkommuneregion0000]", region), ("valueCodes[KOKartkap0000]", code), ("valueCodes[ContentsCode]", "KOSbelopbrinv0000"), ("valueCodes[Tid]", year)]),
            "value": value, "rows": 1}


def topic_country(contents: str) -> str:
    """SSB's code for the whole country in the table of a topic's figure. KOSTRA's codes for figures start with KOS, and no others do."""
    return COUNTRY_OF_KOMMUNER if contents.startswith("KOS") else "0"


def topic_figure(region: str, table: str, contents: str, choice: Mapping[str, Sequence[str]], years: Iterable[str]) -> dict[str, Any]:
    """One key figure of a topic for the last five of ``years``, the years SSB has it for: SSB answers 400 to a year the table does not have (issue #801).
    ``choice`` is the values of the table's own variables. A share has two rows a year, the part and the whole. No value is given: the reader sees several years."""
    asked = sorted(years)[-5:]
    if all(re.match(r"^\d{4}K[1-4]$", y) for y in asked):   # the four quarters of an average (issue #1525)
        label = f"De fire kvartalene {asked[0]} til {asked[-1]}"
    else:
        label = f"Tallet de siste årene, til {asked[-1]}" if len(asked) > 1 else f"Tallet for {asked[-1]}"
    where = "KOKkommuneregion0000" if topic_country(contents) == COUNTRY_OF_KOMMUNER else "Region"
    cells = len(contents.split(","))
    for values in choice.values():
        cells *= len(values)
    return {"label": label, "value": None, "rows": len(asked) * cells,
            "url": _address(table, [(f"valueCodes[{where}]", region), *((f"valueCodes[{name}]", ",".join(values)) for name, values in choice.items()), ("valueCodes[ContentsCode]", contents), ("valueCodes[Tid]", ",".join(asked))])}


def maintenance(region: str, year: str, value: float) -> dict[str, Any]:
    """What the kommune spent on maintenance per square metre of the buildings it owns, in kroner."""
    return {"label": f"Vedlikehold per kvadratmeter, {year}", "value": value, "rows": 1,
            "url": _address("12051", [("valueCodes[KOKkommuneregion0000]", region), ("valueCodes[ContentsCode]", "KOSvedlikeholdpe0000"), ("valueCodes[Tid]", year)])}


def owned_area(region: str, year: str, value: float) -> dict[str, Any]:
    """The square metres of buildings the kommune owns."""
    return {"label": f"Areal kommunen eier, {year}", "value": value, "rows": 1,
            "url": _address("11906", [("valueCodes[KOKkommuneregion0000]", region), ("valueCodes[KOKeieform0000]", "eid"), ("valueCodes[KOKfunksjon0000]", "FGK6"),
                                      ("valueCodes[ContentsCode]", "KOSareal0000"), ("valueCodes[Tid]", year)])}


def maintenance_spending(region: str, year: str, value: float) -> dict[str, Any]:
    """What the kommune spent on maintenance of the buildings it owns, in 1000 kroner."""
    return {"label": f"Vedlikehold i alt, {year}", "value": value, "rows": 1,
            "url": _address("12905", [("valueCodes[KOKkommuneregion0000]", region), ("valueCodes[KOKart0000]", "AGD36"), ("valueCodes[KOKfunksjon0000]", "FGK6"),
                                      ("valueCodes[ContentsCode]", "KOSbelop0000"), ("valueCodes[Tid]", year)])}


def users(region: str, cost_id: str, year: str, value: float) -> dict[str, Any] | None:
    """How many used the service in the kommune, for the lines of cost whose count is one row at SSB."""
    if cost_id not in USERS:
        return None
    table, contents, choice, words = USERS[cost_id]
    return {"label": f"{words[0].upper()}{words[1:]}, {year}", "url": _address(table, [("valueCodes[KOKkommuneregion0000]", region), *((f"valueCodes[{k}]", v) for k, v in choice.items()), ("valueCodes[ContentsCode]", contents), ("valueCodes[Tid]", year)]), "value": value, "rows": 1}


def is_look(look: Any, url: str, region: str) -> bool:
    """Whether ``look`` says which figures of the KOSTRA table at ``url`` a sentence was read from: which figures, whose, and for which years. It holds no figure itself.

    The kommune is the one the text is about (``region``), alone or beside the country."""
    return bool(_STATBANK.fullmatch(url)) and isinstance(look, Mapping) and set(look) == {"contents", "regions", "years"} and all(
        isinstance(look[k], list) and look[k] and all(isinstance(v, str) and re.fullmatch(form, v) for v in look[k])
        for k, form in (("contents", r"KOS\w+"), ("regions", rf"\d{{4}}|{COUNTRY_OF_KOMMUNER}"), ("years", r"\d{4}"))) and set(look["regions"]) <= {region, COUNTRY_OF_KOMMUNER}


def looked_at(look: Mapping[str, Any], url: str) -> dict[str, Any]:
    """The address of the figures a sentence was read from, on one page. ``value`` is null: the sentence tells them in words, and we show no figure to hold against SSB's."""
    whose = "kommunen og landet" if len(look["regions"]) > 1 else "landet" if look["regions"] == [COUNTRY_OF_KOMMUNER] else "kommunen"
    return {"label": f"{whose}, {' og '.join(look['years'])}", "url": _address(_STATBANK.fullmatch(url).group(1), [("valueCodes[KOKkommuneregion0000]", ",".join(look["regions"])),
            ("valueCodes[ContentsCode]", ",".join(look["contents"])), ("valueCodes[Tid]", ",".join(look["years"]))]), "value": None, "rows": len(look["contents"]) * len(look["regions"]) * len(look["years"])}


def parts_of(table: str, column: str, row: Mapping[str, Any], line: Mapping[str, Any], of_today: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The parts behind one figure of the build: ``row`` holds it, ``line`` is its row in service_area_cost, and ``of_today`` its kommune's row in service_area_cost_kommune."""
    region, group = row["region_code"], (line.get("group_id") or "").removeprefix("group:age:")
    then = [residents(region, group, row["year"], row["residents"], row["alternative"])] if table == "service_area_forecast_kommune" and group else []
    if column == "residents" and then:
        return [p for p in then if p]
    today = [residents(region, group, line["residents_year"], of_today["residents"])] if group and line.get("residents_year") and of_today.get("residents") is not None else []
    spent = [spending(region, line.get("functions") or (), "net" if column not in ARTS else column, line["year"], of_today["net" if column not in ARTS else column])] if line.get("year") and of_today else []
    if table == "service_area_cost_kommune" and column == "users":
        found = [users(region, row["cost_id"], line["users_year"], row["users"])] if line.get("users_year") else []
    elif table == "service_area_cost_kommune":
        found = today if column == "residents" else spent if column in ARTS else [*spent, *today] if column == "net_kroner_per_resident" else []
    else:
        found = [*spent, *today, *then]  # a sum of ours: what was spent, on how many, and how many there will be
    return [p for p in found if p and p["value"] is not None]
