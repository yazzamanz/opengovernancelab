"""The KOSTRA cells that speak to a duty of the kommuner, for the latest year (issue #233).

Which section each cell belongs to is not said here. It stands in two unreviewed drafts:
``core/ontology/ogl_ontology/duties/data/kostra_indicators.json`` for the build, and
``core/ontology/lab/report_requirements/menon2022_kostra.json`` for the lab record. This module only names the cells to
fetch. They are written down unchanged by ``users.build``, one record per kommune and cell, with SSB's mark
where SSB gives no figure.
"""

from __future__ import annotations

from typing import Any

TABLES: dict[str, dict[str, Any]] = {
    "11787": {"contents": ["KOSVREGVannverk0000", "KOSVREGSikkerhet0001"], "select": {}},
    "12594": {"contents": ["KOSomfplanbehand0026", "KOSomfplanbehand0017"], "select": {}},
    "13026": {"contents": ["KOSbehandletsokn0000", "KOSgjennomsnitts0000"], "select": {"KOKctype0000": ["5", "7"]}},
    "13124": {"contents": ["KOStilsynbyggsak0027", "KOStilsynbyggsak0028"], "select": {"KOKftilsyn0000": ["aialt"]}},
    "13533": {"contents": ["KOSergoaarsverk0000", "KOSjordmortilbud0000", "KOSpsykologtilbu0000", "KOShfutilbudtxt0000"], "select": {}},
}
