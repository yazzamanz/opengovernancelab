"""Who the state's own services reach, how many people work for the state, and how many people of each age there are and are expected (issue #634).

Three kinds of record, each SSB's own cells for the whole country:

- ``state_observation``: one line of ``SERIES`` for one age group (or the whole, where SSB gives no ages), with every year asked for;
- ``state_staff``: one unit in SSB's table on the state's employees: a ministry with everything under it, and the state in all;
- ``national_age``: the residents of one age on 1 January, registered or in one of SSB's projections. Women and men are added.

The connector does not say which ministry a line belongs to, and works nothing out from the ages: both are done in the build.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .population import LICENCE

OBSERVATION, STAFF, AGE = "state_observation", "state_staff", "national_age"
REGISTERED, PROJECTED = "07459", "14740"
STAFF_TABLE = "12623"
STAFF_CONTENTS = ("AvtalteArsverk", "Ansatte")
ALTERNATIVES = ("MMM", "LLL", "HHH")
PROJECTED_YEARS = ("2026", "2027", "2030", "2035", "2040")
WHOLE = {"KOKkommuneregion0000": ["EAK"]}
LAST_TEN = "top(10)"

# The id of a line -> SSB's table, the contents code, the value codes of the other variables, and which variable holds the ages with the first and last age of each code.
SERIES: dict[str, dict[str, Any]] = {
    "ufoeretrygd": {"table": "11857", "contents": "UforetrygdPers", "select": {"Uforegrad": ["00"], "ArbeidsIntensitet": ["00"]},
                    "ages": ("Alder", {"18-34": (18, 34), "35-44": (35, 44), "45-54": (45, 54), "55-61": (55, 61), "62-67": (62, 67)})},
    "aap": {"table": "13061", "contents": "AapMottakere", "select": {"Region": ["0"]}, "ages": ("Alder", {"18-34": (18, 34), "35-54": (35, 54), "55-67": (55, 67)})},
    "arbeidsledige": {"table": "14454", "contents": "Arbeidsledige", "select": {"Kjonn": ["0"], "Alder": ["15-74"], "ArbSokNAV": ["_T"]}},
    "barnevern": {"table": "12275", "contents": "KOSbvbarntiltaka0000", "select": {**WHOLE, "KOKbvfunksjon0000": ["0"]}, "ages": ("KOKalder0000", {"F000-017": (0, 17)})},
    "sykehus-pasienter": {"table": "14825", "contents": "Pasient", "select": {"Region": ["0"], "Kjonn": ["0"], "Aktor": ["_T"], "InnvandrKat": ["A-G"]},
                          "ages": ("Alder", {"00-17": (0, 17), "18-29": (18, 29), "30-49": (30, 49), "50-66": (50, 66), "67-79": (67, 79), "80-89": (80, 89), "90+": (90, None)})},
    "sykehus-liggedoegn": {"table": "14825", "contents": "OppholdDogn", "select": {"Region": ["0"], "Kjonn": ["0"], "Aktor": ["_T"], "InnvandrKat": ["A-G"]},
                           "ages": ("Alder", {"00-17": (0, 17), "18-29": (18, 29), "30-49": (30, 49), "50-66": (50, 66), "67-79": (67, 79), "80-89": (80, 89), "90+": (90, None)})},
    "psykisk-helsevern": {"table": "14821", "contents": "Pasient", "select": {"Kjonn": ["0"], "Aktor": ["_T"], "InnvandrKat": ["A-G"]},
                          "ages": ("Alder", {"18-29": (18, 29), "30-49": (30, 49), "50-66": (50, 66), "67+": (67, None)})},
    "barnehage": {"table": "14522", "contents": "KOSbhgbarn0000", "select": {**WHOLE, "KOKeierforhold0000": ["0"], "KOKoppholdstid0000": ["0000"]}, "ages": ("KOKalder0000", {"F001-005": (1, 5)})},
    "grunnskole": {"table": "11980", "contents": "KOSelev0000", "select": {**WHOLE, "KOKeierfh0000": ["KP"], "KOKtrinn0000": ["0"]}, "all_ages": (6, 15)},
    "studenter": {"table": "14217", "contents": "Studenter", "select": {"Kjonn": ["0"]},
                  "ages": ("Alder", {"019": (19, 19), "020": (20, 20), "021": (21, 21), "022": (22, 22), "023": (23, 23), "024": (24, 24), "025": (25, 25), "026": (26, 26), "027": (27, 27),
                                     "028": (28, 28), "029": (29, 29), "30-34": (30, 34), "35-39": (35, 39), "40-44": (40, 44), "45-49": (45, 49)})},
    "studenter-i-alt": {"table": "08585", "contents": "Studenter", "select": {"Kjonn": ["0"], "UtdHogLerested": ["000"]}},
    "lovbrudd-etterforsket": {"table": "09406", "contents": "LovbruddEtterforsket", "select": {"LovbruddKrim": ["1AAAAA-9ZZZZZ"]}},
    "oppklaringsprosent": {"table": "09406", "contents": "Oppklaringsprosent", "select": {"LovbruddKrim": ["1AAAAA-9ZZZZZ"]}},
    "nyinnsettelser": {"table": "10535", "contents": "Nyinnsettelser", "select": {"FengslingType": ["0-8"], "Alder": ["0-991"], "Kjonn": ["1-2"]}},
    "skattepliktige": {"table": "08603", "contents": "PersBelop", "select": {"Region": ["0"], "InntektFormue": ["99b"]}},
    "bedrifter": {"table": "07091", "contents": "Bedrifter", "select": {"Region": ["0"], "NACE2007": ["01-99"], "AntAnsatte": ["99"]}},
    "bedrifter-uten-ansatte": {"table": "07091", "contents": "Bedrifter", "select": {"Region": ["0"], "NACE2007": ["01-99"], "AntAnsatte": ["00"]}},
    "jordbruksbedrifter": {"table": "12659", "contents": "Jordbruksbedrifter", "select": {"Region": ["0N"], "Driftsform": ["00"]}},
    "jordbruksareal": {"table": "12659", "contents": "Jordbruksareal", "select": {"Region": ["0N"], "Driftsform": ["00"]}},
    "togpassasjerer": {"table": "13482", "contents": "Passasjerer", "select": {}, "quarters": True},
    "trafikkdrepte": {"table": "06752", "contents": "SkaddDrept", "select": {"Skadegrad": ["01"]}},
    "klimagasser": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {"UtslpTilLuft": ["0"], "UtslpEnergivare": ["VT0"], "UtslpKomp": ["A10"]}},
    "klimagasser-jordbruk": {"table": "13931", "contents": "UtslippCO2ekvival", "select": {"UtslpTilLuft": ["7"], "UtslpEnergivare": ["VT0"], "UtslpKomp": ["A10"]}},
    "vernet-areal": {"table": "08936", "contents": "VernetAreal", "select": {"Region": ["0"], "VerneOmrader": ["0"]}},
    "stroemforbruk": {"table": "14489", "contents": "Forbruk", "select": {"Forbrukargruppe": ["0"]}},
    "stroemforbruk-husholdninger": {"table": "14489", "contents": "Forbruk", "select": {"Forbrukargruppe": ["4"]}},
    "kinobesoek": {"table": "11817", "contents": "KOSbesokkinosaml0000", "select": WHOLE},
    "kulturskole-elever": {"table": "14523", "contents": "KOSmusikkelev0000", "select": WHOLE},
    "digital-veiledning-har": {"table": "14025", "contents": "VeiledningFysisk", "select": {"TiltakStatus": ["01"], "ForvaltningsNivaa": ["01"]}},
}


def _provenance(url: str, dataset: Mapping[str, Any], retrieved_at: str) -> dict[str, Any]:
    return {"source": "ssb", "source_url": url, "table_updated": dataset.get("updated"), "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"],
            "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}


def _asked(get, table: str, select: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    url = pxweb.data_url(table, select)
    dataset = get(url)
    pxweb.check(dataset, table)
    return url, dataset


def series(retrieved_at: str, get=pxweb.ask, lines: Mapping[str, Mapping[str, Any]] = SERIES) -> list[dict[str, Any]]:
    """One record for each line and age group. A year SSB leaves without a figure is ``None`` with SSB's mark, never zero."""
    records = []
    for name, line in lines.items():
        variable, ages = line.get("ages", (None, {}))
        select = {**line["select"], **({variable: list(ages)} if variable else {}), "ContentsCode": [line["contents"]], "Tid": "top(41)" if line.get("quarters") else LAST_TEN}
        url, dataset = _asked(get, line["table"], select)
        label, marks = pxweb.labels(dataset, "ContentsCode").get(line["contents"], line["contents"]), pxweb.statuses(dataset)
        groups: dict[str | None, dict[str, Any]] = {}
        for position, (codes, value) in enumerate(pxweb.cells(dataset)):
            cell = dict(zip(dataset["id"], codes))
            group = groups.setdefault(cell.get(variable) if variable else None, {"years": {}, "status": {}})
            if "Kjonn" in cell and "Kjonn" not in line["select"]:
                raise SourceError(f"SSB table {line['table']}: {name} came back split by sex")
            group["years"][cell["Tid"]] = value
            if position in marks:
                group["status"][cell["Tid"]] = marks[position]
        if set(groups) != (set(ages) or {None}):
            raise SourceError(f"SSB table {line['table']}: {name} lacks an age group that was asked for")
        for code, group in groups.items():
            low, high = ages[code] if code else line.get("all_ages", (None, None))
            records.append({"type": OBSERVATION, "id": f"ssb:state:{name}:{code or 'all'}", "line": name, "table": line["table"], "table_label": dataset.get("label"), "contents_code": line["contents"],
                            "contents_label": label, "age_code": code, "age_from": low, "age_to": high, "years": dict(sorted(group["years"].items())), "status": group["status"],
                            "cell": {k: v for k, v in line["select"].items()}, "provenance": _provenance(url, dataset, retrieved_at)})
    return records


def staff(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    """The state in all and every ministry "med underliggende enheter", under the name SSB gives it."""
    url, dataset = _asked(get, STAFF_TABLE, {"StatligEnhet": "*", "ContentsCode": list(STAFF_CONTENTS), "Tid": LAST_TEN})
    names = pxweb.labels(dataset, "StatligEnhet")
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for codes, value in pxweb.cells(dataset):
        cell = dict(zip(dataset["id"], codes))
        unit = cell["StatligEnhet"]
        if unit == "0" or unit.endswith(".01.00") and unit.count(".") == 2:
            found.setdefault(unit, {}).setdefault(cell["ContentsCode"], {})[cell["Tid"]] = value
    return [{"type": STAFF, "id": f"ssb:state-staff:{unit}", "unit_code": unit, "unit_name": names[unit], "table": STAFF_TABLE, "fte": years["AvtalteArsverk"], "employees": years["Ansatte"],
             "provenance": _provenance(url, dataset, retrieved_at)} for unit, years in sorted(found.items())]


def ages(retrieved_at: str, get=pxweb.ask) -> list[dict[str, Any]]:
    """The residents of every age: registered the last eleven years, and projected in the main, the low and the high alternative."""
    records = []
    for status, table, select in (("registered", REGISTERED, {"Region": ["0"], "Kjonn": ["1", "2"], "Alder": "*", "ContentsCode": ["Personer1"], "Tid": "top(11)"}),
                                  ("projected", PROJECTED, {"Kjonn": ["1", "2"], "Alder": "*", "InnvandrLandbakgr": ["00"], "Framskriv": list(ALTERNATIVES), "ContentsCode": ["Folkemengde"],
                                                            "Tid": list(PROJECTED_YEARS)})):
        url, dataset = _asked(get, table, select)
        found: dict[tuple[str, str], dict[str, int]] = {}
        for codes, value in pxweb.cells(dataset):
            if value is None:
                raise SourceError(f"SSB table {table}: a number of residents is missing")
            cell = dict(zip(dataset["id"], codes))
            years = found.setdefault((cell.get("Framskriv", ""), cell["Alder"]), {})
            years[cell["Tid"]] = years.get(cell["Tid"], 0) + value
        for (alternative, age), years in sorted(found.items()):
            records.append({"type": AGE, "id": f"ssb:national-age:{alternative or 'registered'}:{age}", "status": status, "alternative": alternative or None, "age": int(age.rstrip("+")), "and_older": age.endswith("+"),
                            "table": table, "years": dict(sorted(years.items())), "provenance": _provenance(url, dataset, retrieved_at)})
    return records
