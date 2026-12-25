"""The state's general grant to each kommune next year, as it stands after Stortinget has voted.

The amounts are the ministry's own (KDD): annex 1 to its circular H-3, which comes every December. It starts at the government's proposal of
October, corrects it, adds what Stortinget changed, and gives the grant that will be paid. For 2027 the correction matters to every kommune: the
ministry had found an error in the cost key behind the proposal, so the amounts in Grønt hefte are not the kommune's grant.

regjeringen.no does not answer programs from where the build runs, so the annex is kept in the repository, ``core/publish/sources/state_grant.json``,
as ``scripts/state_grant_from_annex.py`` writes it. Nothing is worked out here but sums that check the table.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "state_grant"
FILE = Path(__file__).resolve().parents[2] / "sources" / "state_grant.json"
SOURCE = "ministry-circulars"
ATTRIBUTION = "Kilde: Kommunal- og distriktsdepartementet, rundskriv H-3 om statsbudsjettet, vedlegg 1."
FEWEST = 350
# What the annex adds to the proposal, in its own order: the field and the words the pages use.
CHANGES = {"correction": "Rettelse av feil i regjeringens forslag", "per_resident": "Mer penger, likt per innbygger", "tax_changes": "Mer tilskudd fordi skatten blir lavere",
           "schools": "Høyere tilskudd per grunnskole", "sfo_private_schools": "Trekk for SFO ved private skoler", "sfo_fourth_grade": "Gratis SFO 12 timer på 4. trinn",
           "kindergarten": "Lavere foreldrebetaling i barnehagen"}
AMOUNTS = ("proposed_innbyggertilskudd", "proposed", *CHANGES, "change", "innbyggertilskudd", "rammetilskudd")
ROOM = 10   # thousand kroner: the annex rounds the parts and the sum apart, 6 apart for Oslo
NATIONAL = ("growth_billion", "demography_billion", "room_billion")

_COLUMNS = (
    Column("proposed_innbyggertilskudd", "integer", nullable=False, description="innbyggertilskudd in the government's proposal"), Column("proposed", "integer", nullable=False, description="the whole general grant in the proposal, as in Grønt hefte"),
    *(Column(f, "integer", nullable=False, description=words) for f, words in CHANGES.items()),
    Column("change", "integer", nullable=False, description="the sum of the changes, as the annex gives it"), Column("innbyggertilskudd", "integer", nullable=False, description="innbyggertilskudd after the vote and the correction"),
    Column("rammetilskudd", "integer", nullable=False, description="the whole general grant after the vote and the correction, without what is handed out during the year"))
STATE_GRANT_YEAR = Table(
    name="state_grant_year", sources=(INPUT,),
    description="The budget year: the circular the amounts are from, and the sums for all kommuner in 1,000 kroner. One row.",
    key=("year",),
    columns=(Column("year", "integer", nullable=False), Column("circular", nullable=False), Column("title", nullable=False), Column("dated", nullable=False), Column("voted_on", nullable=False, description="the day Stortinget voted the grant"),
             Column("read_on", nullable=False), Column("page_url", nullable=False), Column("annex", nullable=False), Column("annex_url", nullable=False), Column("kommuner", "integer", nullable=False),
             Column("correction_quote", description="the ministry's own words on the error it corrected"),
             Column("growth_billion", "real", nullable=False, description="billion kroner: how much more free income all kommuner get, prices taken out, as the circular gives it"),
             Column("demography_billion", "real", nullable=False, description="billion kroner: how much of it goes to more people who need services"),
             Column("room_billion", "real", nullable=False, description="billion kroner: what is left"), *_COLUMNS))
STATE_GRANT_KOMMUNE = Table(
    name="state_grant_kommune", sources=(INPUT,),
    description="The state's general grant to each kommune, from the government's proposal to what is to be paid, in 1,000 kroner.",
    key=("region_code", "year"),
    columns=(Column("region_code", nullable=False), Column("region_name", nullable=False), Column("year", "integer", nullable=False), *_COLUMNS))
TABLES = (STATE_GRANT_YEAR, STATE_GRANT_KOMMUNE)
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def rows_of(source: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [dict(zip(source["columns"], row, strict=True)) for row in source["kommuner"]]


def faults(source: Mapping[str, Any], fewest: int = FEWEST) -> list[str]:
    """What is wrong with the file, in words. Empty when it can be used."""
    about, rows, whole = source["about"], rows_of(source), dict(zip(AMOUNTS, source["all"], strict=True))
    found = [] if tuple(source["columns"]) == ("region_code", "region_name", *AMOUNTS) else ["the columns are not the ones known"]
    found += [f"{f} is no day" for f in ("dated", "voted_on", "read_on") if not _DAY.fullmatch(str(about[f]))]
    found += [f"{f} is not at regjeringen.no" for f in ("page_url", "annex_url") if not str(about[f]).startswith("https://www.regjeringen.no/")]
    if len(rows) != about["count"] or len(rows) < fewest:
        found.append(f"{len(rows)} kommuner, and the file says {about['count']}")
    found += [f"{code} is there {n} times" for code, n in Counter(r["region_code"] for r in rows).items() if n > 1]
    if found:
        return found
    for r in [*rows, {"region_code": "all", **whole}]:
        if abs(sum(r[f] for f in CHANGES) - r["change"]) > ROOM:
            found.append(f"{r['region_code']}: the changes do not add up")
        if r["proposed"] + r["change"] != r["rammetilskudd"] or r["proposed_innbyggertilskudd"] + r["change"] != r["innbyggertilskudd"]:
            found.append(f"{r['region_code']}: the proposal and the changes are not the grant")
    # Each part is rounded to 1,000 kroner in each row, so a column can be off by a few; the sums the annex rounds itself are not.
    found += [f"{f}: the kommuner add up to {got}, and the annex says {whole[f]}" for f in AMOUNTS if abs((got := sum(r[f] for r in rows)) - whole[f]) > (len(rows) / 2 if f in CHANGES else 0)]
    return found


def run(build: Build, options: Mapping[str, Any]) -> None:
    source = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    wrong = faults(source, options.get("fewest_state_grants", FEWEST))
    build.check_none("state grant: every kommune once, the proposal and the changes add up to the grant, and the kommuner add up to the annex's own sums", wrong)
    if wrong:
        return
    about, rows = source["about"], rows_of(source)
    known = {r["region_code"]: r["region_name"] for r in build.rows("kommune_population")} if "kommune_population" in build.tables else {}
    build.add(STATE_GRANT_YEAR, [{**{c.name: about[c.name] for c in STATE_GRANT_YEAR.columns if c.name in about}, "kommuner": len(rows), **dict(zip(AMOUNTS, source["all"], strict=True))}])
    build.add(STATE_GRANT_KOMMUNE, [{**r, "region_name": known.get(r["region_code"], r["region_name"]), "year": about["year"]} for r in rows])
    build.notes["state_grants"] = {"year": about["year"], "circular": about["circular"], "kommuner": len(rows), "not_in_the_build": sorted(r["region_code"] for r in rows if known and r["region_code"] not in known)}
