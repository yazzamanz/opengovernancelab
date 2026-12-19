"""Kommune accounts from SSB's KOSTRA tables, latest year (issue #13, first part).

Two tables, fetched with the same code as the service-user tables and written
down unchanged, in 1000 kroner:

* **12367**: the operating accounts of the kommune group (``kommunekonsern``)
  per service function and type of spending or income.
* **12364**: what the kommune is financed by: free income (general grant plus
  tax), other state transfers, property tax, and the totals.

These are accounts, not budgets. Which functions belong to which service area
is decided in ``ogl_ontology.groups.costs``, not here.
"""

from __future__ import annotations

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

TABLES: dict[str, dict[str, Any]] = {
    "12367": {"contents": ["KOSbelop0000"],
              "select": {"KOKregnskapsomfa0000": [SCOPE], "KOKfunksjon0000": FUNCTIONS, "KOKart0000": list(ARTS)}},
    "12364": {"contents": ["KOSbelop0000"], "select": {"KOKartkap0000": list(FINANCING)}},
}
