"""What the kommuner spend on each KOSTRA function, set next to the service types that name it (issue #191, step 1).

SSB sums the whole country's operating accounts per KOSTRA function (table 12367, region "Landet", the kommune with
its own enterprises). This step writes those figures down as SSB gives them and says, for each function, which of the
project's draft service types name it. It answers "which services do the kommuner spend the most on, and which of
them has the project not yet described": a count in kroner, not a score.

- **SSB's own groups are kept apart.** Codes that are not three digits (for example ``FGK9`` Helse og omsorg) are SSB's
  sums over several functions. They are rows of kind ``group`` and are never added to the functions.
- **A cell without a figure is empty**, with SSB's mark (``.`` not possible for that year); it is never read as zero.
- **The tie to a service type is the project's draft** (``service_type.kostra_functions``), unreviewed like the
  service types themselves. A function no service type names is "not described yet"; nothing more is claimed.
- **How many a service reaches** (``service_count``) is SSB's count for the whole country. Which service a count belongs to
  is a model's draft, unreviewed, and comes with ``--model-drafts``; without it there is no such table.
- **The fylkeskommuner's functions are in a table of their own** (``kostra_function_fylkeskommune``, SSB's table 12368, region
  "Landet", where Oslo is both). They are never added to the kommuner's. A file without them gives no such table.

**Licence.** SSB states CC BY 4.0; the contract does not mark it verified. The owner decided on 20 December 2026 that
SSB is used and named.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from ..build import Build
from ..modeltext import marking_faults
from ..tables import Column, Table
from .modeltext import INPUT as DRAFTS, drafts_of

INPUT = "kostra_function_totals"
COVERS = "the records, in the file's order, without the time and the address of the fetch"
# KOSTRA has had about a hundred kommune functions and groups; far fewer means the table was not read whole.
FEWEST_ROWS = 60

KOSTRA_FUNCTION = Table(
    name="kostra_function", sources=(INPUT,),
    description="What the kommuner in the whole country spent on one KOSTRA function in one year, as SSB sums it, "
                "with the project's draft service types that name the function.",
    key=("code",), indexes=(("kind", "net_operating_expenditure"),),
    columns=(
        Column("code", nullable=False, description="SSB's code: three digits for a function, otherwise SSB's group of functions"),
        Column("label", nullable=False, description="SSB's name for the function or group"),
        Column("kind", nullable=False, description="function (three digits) or group (SSB's own sum over functions; never added to the functions)"),
        Column("year", nullable=False, description="the accounting year"),
        Column("unit", nullable=False, description="1000 kr"),
        Column("net_operating_expenditure", "integer", description="net operating expenditure (art AGD2); empty when SSB gives no figure"),
        Column("gross_operating_expenditure", "integer", description="gross operating expenditure (art AGD10); empty when SSB gives no figure"),
        Column("ssb_marks", "json", nullable=False, description="SSB's mark for each figure it leaves empty, for example '.' (not possible)"),
        Column("service_types", "json", nullable=False, description="the ids of the project's draft service types that name the function; empty for a group"),
        Column("source_url", nullable=False, description="the address the figures were read from"),
        Column("table_updated", description="when SSB last updated the table"),
    ))
COUNT = "service_count"   # the type of a record that counts people in a service
SPENDING = None           # a record of what was spent on a function has no type; ``kostraparts`` reads those that take it apart
FYLKE_TABLE = "12368"   # SSB's table for the fylkeskommuner's accounts
KOSTRA_FUNCTION_FYLKE = replace(
    KOSTRA_FUNCTION, name="kostra_function_fylkeskommune",
    description="What the fylkeskommuner in the whole country spent on one KOSTRA function in one year, as SSB sums it (table 12368), "
                "with the project's draft service types that name the function.")
SERVICE_COUNT = Table(
    name="service_count", sources=(INPUT, DRAFTS),
    description="How many people, households or cases SSB counts in the whole country for a service, in one year, with the draft service types it is tied to.",
    key=("id",),
    columns=(
        Column("id", nullable=False), Column("count", "integer", nullable=False, description="SSB's figure for the whole country"),
        Column("words", nullable=False, description="who or what is counted, in this project's words (a model's draft)"),
        Column("contents_label", nullable=False, description="SSB's own name for the figure"),
        Column("part_label", description="SSB's own name for the part of it that is counted, such as one kind of care service; null when the figure is the whole"),
        Column("ssb_table", nullable=False), Column("year", nullable=False),
        Column("service_types", "json", nullable=False, description="the draft service types the project ties the count to"),
        Column("source_url", nullable=False), Column("table_updated"),
        Column("link_class", nullable=False, description="curated on every row"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
        Column("generated_by", "json", nullable=False, description="the model and version that chose the count, wrote the words and tied it"), Column("drafted", nullable=False),
    ))
TIE_LINE = "service_count_tie"   # a line of this kind in the drafts (--model-drafts) ties one of SSB's counts to services
TIE_FIELDS = {"id", "kind", "count_id", "words", "service_types", "written_on", "generated_by", "review_status"}
COUNTS_MARKED = "service counts: every tie from a count to a service is a draft, and says which model wrote it"
TABLES = (KOSTRA_FUNCTION, KOSTRA_FUNCTION_FYLKE, SERVICE_COUNT)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when SSB was asked."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def read_on(path: str | Path) -> str | None:
    """The day SSB's figures were read, in UTC. The page shows it: a build can use an earlier copy (issue #547)."""
    return min((at[:10] for record in _lines(path) if (at := (record.get("provenance") or {}).get("retrieved_at"))), default=None)


def is_function(code: str) -> bool:
    return len(code) == 3 and code.isdigit()


def _rows(records: list[Mapping[str, Any]], named: Mapping[str, list[str]]) -> list[dict[str, Any]]:
    rows = []
    for record in records:
        code = str(record["function"])
        rows.append({
            "code": code, "label": record["function_label"], "kind": "function" if is_function(code) else "group",
            "year": str(record["year"]), "unit": record["unit"],
            "net_operating_expenditure": record.get("net_operating_expenditure"), "gross_operating_expenditure": record.get("gross_operating_expenditure"),
            "ssb_marks": dict(record.get("marks") or {}), "service_types": sorted(named.get(code, [])) if is_function(code) else [],
            "source_url": record["provenance"]["source_url"], "table_updated": record["provenance"].get("table_updated"),
        })
    return rows


def tie_faults(lines: list[Any], known: set[str]) -> list[tuple[str, list[str]]]:
    """What is wrong with the lines a model wrote: how each is marked (AGENTS.md, rule 4), a field that is not one of theirs, an unknown service, a count tied twice."""
    found, seen = [], set()
    for line in lines:
        faults = list(marking_faults(line))
        if set(line) != TIE_FIELDS:
            faults.append("fields: " + ", ".join(sorted(set(line) ^ TIE_FIELDS)))
        else:
            if not str(line["words"]).strip():
                faults.append("words")
            if not line["service_types"] or not set(line["service_types"]) <= known:
                faults.append("service_types")
            if line["count_id"] in seen:
                faults.append("tied twice")
            seen.add(line["count_id"])
        if faults:
            found.append((str(line.get("id")), faults))
    return found


def _service_counts(build: Build, records: list[Mapping[str, Any]], lines: list[Any]) -> None:
    """SSB's counts that the draft ties to a service of this build. A count SSB gives no figure for, or gives as 0 for the whole
    country (a code no longer in use), is left out and named in the note: neither says that nobody has the service."""
    broken = tie_faults(lines, {r["id"] for r in build.rows("service_type")})
    build.check_none("service counts: every tie a model proposed names its model and version, its day, words and known services", broken)
    draft = {} if broken else {line["count_id"]: line for line in lines}
    rows, without = [], []
    for record in records:
        entry = draft.get(record["id"])
        if not record["count"] or not entry:
            without.append(record["id"])
            continue
        rows.append({
            "id": record["id"], "count": record["count"], "words": entry["words"], "contents_label": record["contents_label"].strip(), "part_label": record.get("part_label"), "ssb_table": record["table"],
            "year": record["year"], "service_types": entry["service_types"], "source_url": record["provenance"]["source_url"], "table_updated": record["provenance"].get("table_updated"),
            "link_class": "curated", "review_status": entry["review_status"], "generated_by": entry["generated_by"], "drafted": entry["written_on"]})
    build.add(SERVICE_COUNT, rows)
    build.check_none(COUNTS_MARKED, [r["id"] for r in rows if (r["link_class"], r["review_status"]) != ("curated", "unreviewed") or not r["drafted"]
                                     or not all(r["generated_by"].get(k) for k in ("model", "version"))])
    build.notes["service_counts"] = {"counts": len(rows), "service_types_with_a_count": len({t for r in rows for t in r["service_types"]}), "read_and_left_out": sorted(without)}


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = _lines(build.input(INPUT).path)
    records = [r for r in lines if r.get("type") is SPENDING]
    count_ties = drafts_of(build, TIE_LINE)
    if count_ties and any(r.get("type") == COUNT for r in lines) and "service_type" in build.tables:
        _service_counts(build, [r for r in lines if r.get("type") == COUNT], count_ties)
    named: dict[str, list[str]] = {}
    if "service_type" in build.tables:
        for row in build.rows("service_type"):
            for code in row["kostra_functions"]:
                named.setdefault(str(code), []).append(row["id"])
    rows = _rows([r for r in records if r.get("table") != FYLKE_TABLE], named)
    fylke = _rows([r for r in records if r.get("table") == FYLKE_TABLE], named)
    build.add(KOSTRA_FUNCTION, rows)

    if fylke:
        build.add(KOSTRA_FUNCTION_FYLKE, fylke)
        build.check("kostra functions, fylkeskommuner: SSB's table was read whole", len(fylke) >= FEWEST_ROWS, f"{len(fylke)} functions and groups; at least {FEWEST_ROWS}")
        build.check("kostra functions, fylkeskommuner: all figures are for one year", len({r["year"] for r in fylke}) == 1, ", ".join(sorted({r["year"] for r in fylke})))
        build.check_none("kostra functions, fylkeskommuner: no function is there twice, and none is a kommune's",
                         [k for k, n in Counter(r["code"] for r in (*rows, *fylke)).items() if n > 1])
        build.check_none("kostra functions, fylkeskommuner: a figure that is empty carries SSB's mark",
                         [f"{r['code']} {field}" for r in fylke for field in ("net_operating_expenditure", "gross_operating_expenditure")
                          if r[field] is None and field not in r["ssb_marks"]])
    functions = [r for r in rows if r["kind"] == "function"]
    build.check("kostra functions: SSB's table was read whole", len(rows) >= FEWEST_ROWS, f"{len(rows)} functions and groups; at least {FEWEST_ROWS}")
    build.check_none("kostra functions: no function is there twice", [k for k, n in Counter(r["code"] for r in rows).items() if n > 1])
    build.check("kostra functions: all figures are for one year", len({r["year"] for r in rows}) == 1, ", ".join(sorted({r["year"] for r in rows})))
    build.check_none("kostra functions: a figure that is empty carries SSB's mark",
                     [f"{r['code']} {field}" for r in rows for field in ("net_operating_expenditure", "gross_operating_expenditure")
                      if r[field] is None and field not in r["ssb_marks"]])
    build.check_none("kostra functions: a group of SSB's is not tied to a service type", [r["code"] for r in rows if r["kind"] == "group" and r["service_types"]])

    net = [r for r in functions if r["net_operating_expenditure"] is not None]
    total = sum(r["net_operating_expenditure"] for r in net)
    described = sum(r["net_operating_expenditure"] for r in net if r["service_types"])
    in_table = {r["code"] for r in functions}
    build.notes["kostra_functions"] = {
        "year": rows[0]["year"] if rows else None, "functions": len(functions), "groups": len(rows) - len(functions),
        "functions_with_a_service_type": sum(1 for r in functions if r["service_types"]),
        "net_operating_expenditure_1000_kr": total, "of_which_on_functions_with_a_service_type": described,
        "service_type_functions_not_in_the_table": sorted(code for code in named if is_function(code) and code not in in_table),
        "what_is_not_here": "the fylkeskommuner's functions, which have a table of their own; how the spending on a function splits over several services; "
                            "any judgement of which services matter most beyond the kroner SSB counts",
    }
