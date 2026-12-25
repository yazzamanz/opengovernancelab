"""Kommune accounts from SSB's KOSTRA tables, latest year (issue #13, first part).

Two tables of the latest year, fetched with the same code as the service-user tables and written
down unchanged, in 1000 kroner:

* **12367**: the operating accounts of the kommune group (``kommunekonsern``)
  per service function and type of spending or income.
* **12364**: what the kommune is financed by: free income (general grant plus
  tax), other state transfers, property tax, and the totals.

And one table over the last five years, each cell beside SSB's figure for the whole country:

* **12143**: five key figures of the kommune's economy in per cent of gross operating income: net operating
  result, the free reserve (disposisjonsfond), net loan debt, the overspending not yet covered (merforbruk, below zero
  when there is any) and net interest. A kommune that got a new number has no figure
  for the years before; SSB's mark for that is kept and it is never read as zero.

Two tables say how the kommune looks after its own buildings (offices, barnehager, schools, institutions, sports and culture), also over five years:

* **12051**: what was spent on maintenance per square metre of the buildings the kommune owns, beside SSB's figure for the
  country without Oslo. Oslo is a tenth of the area and spends about four times as much per square metre as the rest, so the figure with Oslo describes neither.
* **11906**: how many square metres the kommune owns.

And what each kommune spends on **every** function of 12367, net and gross, in one record per kommune (``function_spending``),
so that a sum over services can be made for a kommune and for the country in the same way.

These are accounts, not budgets. Which functions belong to which service area
is decided in ``ogl_ontology.groups.costs``, not here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

SCOPE = "A"  # (Fylkes-)Kommunekonsern: the kommune with its own enterprises and its share of joint ones

# KOSTRA functions for the service areas the project has so far.
FUNCTIONS = ["201", "211", "221", "202", "222", "223", "215", "232", "244", "251", "252",
             "234", "253", "257", "258", "261"]

# Type of spending or income per function, as SSB names them.
ARTS = {
    "AGD10": "gross operating expenditure",
    "AGD4": "corrected gross operating expenditure (the kommune's own production)",
    "AGD51": "purchases that replace the kommune's own production",
    "AG34": "transfers paid, excluding VAT",
    "A470": "transfers to others than public bodies and own enterprises",
    "AGD14": "gross operating income",
    "A600": "user payments",
    "AGD2": "net operating expenditure",
}

# How the kommune as a whole is financed.
FINANCING = {
    "AG11": "free income",
    "A800": "general grant (rammetilskudd)",
    "AG12": "tax on income and wealth, including natural resource tax",
    "A810": "other state transfers",
    "AG10": "property tax",
    "AGD13": "gross operating income, total",
    "AGD9": "gross operating expenditure, total",
    "AGD1": "net operating expenditure, total",
}

# Key figures of the kommune's economy, in per cent of gross operating income, as SSB works them out.
KEY_FIGURES = {
    "AGD23": "net operating result (netto driftsresultat)",
    "56": "free reserve (disposisjonsfond)",
    "KG31": "net loan debt (netto lånegjeld)",
    "5900": "overspending in the operating accounts not yet covered (merforbruk)",
    "AGD97": "net interest (renter, netto)",
}
KEY_FIGURE_YEARS = 5
MAINTENANCE, OWNED_AREA = "KOSvedlikeholdpe0000", "KOSareal0000"  # kroner per square metre; square metres
WITHOUT_OSLO = "EAKUO"  # "Landet uten Oslo" in the KOSTRA tables

TABLES: dict[str, dict[str, Any]] = {
    "12367": {"contents": ["KOSbelop0000"],
              "select": {"KOKregnskapsomfa0000": [SCOPE], "KOKfunksjon0000": FUNCTIONS, "KOKart0000": list(ARTS)}},
    "12364": {"contents": ["KOSbelop0000"], "select": {"KOKartkap0000": list(FINANCING)}},
    "12143": {"contents": ["KOSbelopbrinv0000"], "select": {"KOKartkap0000": list(KEY_FIGURES)},
              "tid": f"top({KEY_FIGURE_YEARS})", "country_beside": True},
    "12051": {"contents": [MAINTENANCE], "select": {}, "tid": f"top({KEY_FIGURE_YEARS})", "country_beside": WITHOUT_OSLO},
    "11906": {"contents": [OWNED_AREA], "select": {"KOKeieform0000": ["eid"], "KOKfunksjon0000": ["FGK6"]}, "tid": f"top({KEY_FIGURE_YEARS})"},
}


# The whole country, every function: what the kommuner spend on each KOSTRA function, summed by SSB itself (issue #191).
# Region EAK is SSB's "Landet" for the kommuner; the sum is SSB's, not this project's.
COUNTRY = "EAK"
TOTAL_ARTS = {"AGD2": "net_operating_expenditure", "AGD10": "gross_operating_expenditure"}
TOTALS_TABLE = "12367"
TOTALS_SELECT = {"KOKkommuneregion0000": [COUNTRY], "KOKregnskapsomfa0000": [SCOPE], "KOKfunksjon0000": "*",
                 "KOKart0000": list(TOTAL_ARTS), "ContentsCode": ["KOSbelop0000"], "Tid": "top(1)"}


# The same for the fylkeskommuner, whose functions are in a table of their own. Region EAFK is SSB's "Landet"; Oslo, which is both, is in it.
FYLKE_TOTALS_TABLE, FYLKE_COUNTRY = "12368", "EAFK"
FYLKE_TOTALS_SELECT = {"KOKfylkesregion0000": [FYLKE_COUNTRY], **{k: v for k, v in TOTALS_SELECT.items() if k != "KOKkommuneregion0000"}}


def function_totals(dataset: dict[str, Any], url: str, retrieved_at: str, table: str = TOTALS_TABLE, country: str = COUNTRY) -> list[dict[str, Any]]:
    """One record per KOSTRA function: SSB's code and label, the year, net and gross expenditure in 1000 kroner.

    A cell SSB leaves without a figure is ``None``, with SSB's own mark; it is never read as zero.
    """
    from .pxweb import cells, labels, statuses

    names = labels(dataset, "KOKfunksjon0000")
    marks = statuses(dataset)
    by_function: dict[tuple[str, str], dict[str, Any]] = {}
    for position, (codes, value) in enumerate(cells(dataset)):
        cell = dict(zip(dataset["id"], codes))
        key = (cell["KOKfunksjon0000"], cell["Tid"])
        record = by_function.setdefault(key, {
            "id": f"ssb:{table}:{country}:{key[1]}:{key[0]}", "table": table, "region": country, "scope": SCOPE,
            "year": key[1], "function": key[0], "function_label": names.get(key[0], key[0]), "unit": "1000 kr", "marks": {},
        })
        field = TOTAL_ARTS[cell["KOKart0000"]]
        record[field] = value
        if value is None and position in marks:
            record["marks"][field] = marks[position]
    provenance = {"source_url": url, "table_updated": dataset.get("updated"), "retrieved_at": retrieved_at}
    return [{**record, "provenance": provenance} for record in by_function.values()]


# The same two amounts on every function for each kommune. One record per kommune, since a record per cell would be about 57,000 records.
SPENDING_TYPE = "kommune_function_spending"
SPENDING_SELECT = {**TOTALS_SELECT, "KOKkommuneregion0000": "*"}


def function_spending(dataset: dict[str, Any], kommuner: Sequence[Mapping[str, str]], retrieved_at: str) -> list[dict[str, Any]]:
    """One record per kommune: function -> net and gross expenditure in 1000 kroner. SSB's own groups of functions are left out.

    A function SSB gives no figure for in the kommune is not in the record, so it can never be read as zero.
    """
    from .population import LICENCE
    from .pxweb import BASE, cells

    fields = {"AGD2": "net", "AGD10": "gross"}
    found: dict[tuple[str, str], dict[str, dict[str, int]]] = {}
    for codes, value in cells(dataset):
        cell = dict(zip(dataset["id"], codes))
        function = cell["KOKfunksjon0000"]
        if value is not None and len(function) == 3 and function.isdigit():
            found.setdefault((cell["KOKkommuneregion0000"], cell["Tid"]), {}).setdefault(function, {})[fields[cell["KOKart0000"]]] = value
    table = f"ssb:table:{TOTALS_TABLE}"
    provenance = {"source": "ssb", "source_url": f"{BASE}/tables/{TOTALS_TABLE}", "licence": LICENCE["claimed"], "licence_verified": LICENCE["verified"],
                  "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
    names = {k["code"]: k for k in kommuner}
    return [{"type": SPENDING_TYPE, "id": f"{table}:functions:{year}:{code}", "table": table, "table_updated": dataset.get("updated"), "region_klass": 131, "region_code": code,
             "region_name": names[code]["name"], "region_valid_from": names[code]["valid_from"], "year": year, "unit": "1000 kr", "functions": functions, "provenance": provenance}
            for (code, year), functions in sorted(found.items()) if code in names]
