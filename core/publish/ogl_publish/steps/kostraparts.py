"""What the spending on one KOSTRA function is made of, and what the function contains (the whole country).

A KOSTRA function is the smallest service the accounts have. This step takes it apart as far as open figures go, and says where they stop:

- **up**: the service areas SSB sums the function into, with the other functions there. Which functions an area has is not in SSB's table;
  ``AREAS`` says it, and an area is shown only while its functions add up to SSB's own sum for it.
- **how the money was used**: wages, purchases, depreciation, services bought from others and transfers. The parts add up to the gross
  spending; the little that is left over is a row of its own.
- **the parts of running a building**, for the six functions that are buildings, held against the kommune's own production.
- **what SSB counts inside the function** when it gives no kroner for the parts. A count is never turned into kroner here: an hour or a day
  does not cost the same in every part, and nobody has published what it costs.
- **what the function contains**, in the words of the ministry's guide to the accounts for the same year.

**What does not add up is left out, not shown.** SSB corrects its figures through the year. An area, a split or a building whose parts no longer
come to SSB's own sum is left out of the tables and named in the build's note, so that a correction does not stop the build.

The pension functions (170 to 173) and SSB's group of them (FGK1c) only move costs between years and are left out.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table
from .kostrafunctions import INPUT, _lines

BREAKDOWN = "function_breakdown"   # the type of the connector's records this step reads
GUIDE = "kostra_guide"
GUIDE_FILE = Path(__file__).resolve().parents[2] / "sources" / "kostra_guide.json"
GUIDE_ATTRIBUTION = "Kilde: Kommunal- og distriktsdepartementet, Veileder til kontoplanen i KOSTRA."
PENSION = frozenset({"170", "171", "172", "173", "FGK1c"})
LARGEST_REST, LARGEST_REST_SHARE = 50_000, 0.03   # 1000 kroner, and the share of the gross spending: a larger rest means a part is missing
SLACK = 1_000   # 1000 kroner: SSB's own sums differ by less than this from the parts of a building

# SSB's groups of functions (table 12367) -> the functions in each. Held against SSB's sums in the build.
AREAS = {
    "FGK7": "201 211 221", "FGK8b": "202 213 215 222 223", "FGK9": "232 233 234 241 253 254 255 256 257 258 261", "FGK12": "242 243 273 275 276 281",
    "FGK13": "244 251 252", "FGK14": "340 345 350 353 354 355", "FGK15": "390 392 393", "FGK16": "265 283 315", "FGK17": "338 339", "FGK1a": "100 110", "FGK1b": "120 121 130",
    "FGK2": "231 370 373 375 377 380 381 383 385 386", "FGK3": "301 302 303 304 305 335 360 365", "FGK4": "320 321 322 325 329", "FGK5": "330 332",
    "FGK6a": "121 130 221 222 261 381 386"}

# (part, SSB's code, the words on the portal, the part it is inside)
USE = (
    ("wages", "AG16", "Lønn, pensjon og arbeidsgiveravgift, etter refusjon for sykefravær", None), ("purchases", "AGD50", "Kjøp av varer og tjenester til egen drift", None),
    ("depreciation", "A590", "Avskrivninger", None), ("distributed", "AGD59", "Fordelt fra andre deler av kommunen", None),
    ("bought", "AGD51", "Hele tjenester kjøpt av andre", None), ("bought_private", "A370", "Fra private", "bought"), ("bought_public", "AG2", "Fra andre offentlige", "bought"),
    ("bought_own", "AG3", "Fra foretak og selskaper kommunen eier", "bought"), ("transfers", "AG34", "Penger gitt videre: stønad og tilskudd", None))
REST = ("rest", "Resten")
BUILDING = (
    ("running", "AGD39", "Løpende drift", None), ("cleaning", "AGD38", "Renhold", "running"), ("energy", "AG1", "Energi", "running"), ("maintenance", "AGD36", "Vedlikehold", None),
    ("depreciation", "A590", "Avskrivninger", None), ("rent", "A190", "Leie av lokaler", None))
RUNNING_REST = ("running_rest", "Annen løpende drift, for eksempel vaktmester, vann og avløp")
ROADS = (("maintenance", "KOSntodrutgvedl0000", "Vedlikehold av veier og gater", None), ("lighting", "KOSbtodrutglysko0000", "Gatelys", None))

# The counts: the read -> its heading, the unit, whether the parts are shares of one whole, what a reader has to know, and the words for SSB's codes.
COUNTS: dict[str, dict[str, Any]] = {
    "teaching-hours": {"title": "Timer til undervisning i året", "unit": "timer", "whole": True,
                       "note": "Timene gjelder både kommunale og private skoler. Regnskapet gjelder bare kommunen. Derfor kan timene ikke gjøres om til kroner.",
                       "parts": {"KOStund0000": "Vanlig undervisning", "KOStspesukp0000": "Individuelt tilrettelagt opplæring (spesialundervisning)", "KOStsnkp0000": "Forsterket opplæring i norsk",
                                 "KOSttspkp0000": "Tospråklig fagopplæring", "KOStmmkp0000": "Morsmålsopplæring", "KOSttegnsp0000": "Tegnspråk", "KOStfinsk0000": "Finsk som andrespråk"}},
    "barnehage-places": {"title": "Barn etter hvem som eier barnehagen", "unit": "barn", "whole": True,
                         "note": "SSB har regnet om barna etter alder og oppholdstid. De private barnehagene får tilskudd fra kommunen. Det står under «Hele tjenester kjøpt av andre» over.",
                         "parts": {"1": "Kommunal barnehage", "4": "Privat barnehage", "5": "Barnehage eid av fylkeskommunen eller staten"}},
    "institution-days": {"title": "Døgn i institusjon i året", "unit": "døgn", "whole": True,
                         "note": "Et kort opphold kan koste mer per døgn enn et langt. Derfor kan døgnene ikke gjøres om til kroner.", "parts": {"long": "Langtidsopphold", "KOSliggedogntids0000": "Tidsbegrenset opphold"}},
    "home-hours": {"title": "Timer i uken til hver bruker, i snitt", "unit": "timer i uken", "whole": False,
                   "note": "Tallene gjelder alle hjemmetjenester samlet, både i omsorgsboliger med fast personale og hjemme hos folk. SSB deler dem ikke mellom de to.",
                   "parts": {"KOSgjtimerprakti0000": "Praktisk bistand", "KOSgjtimerhjsyk0000": "Helsetjenester i hjemmet"}},
    "doctors": {"title": "Årsverk av leger", "unit": "årsverk", "whole": True, "note": None,
                "parts": {"privatfastlege": "Fastleger som driver for seg selv", "ansattkommunal": "Leger ansatt i kommunen", "turnusl": "Leger i spesialisering, første del (turnus)", "utenavtale": "Leger uten avtale med kommunen"}},
    "physiotherapists": {"title": "Årsverk av fysioterapeuter", "unit": "årsverk", "whole": True, "note": None,
                         "parts": {"tilskudd": "Med driftsavtale", "fastlonnet": "Ansatt i kommunen", "turnus": "I turnus"}},
    "assistance": {"title": "Utbetalt sosialhjelp", "unit": "1000 kr", "whole": True, "note": "Dette er SSBs egen telling av utbetalingene, ikke regnskapet. Derfor er summen litt lavere enn tallet øverst.",
                   "parts": {"Bidrag": "Bidrag, som ikke skal betales tilbake", "Laan": "Lån"}},
}
DAYS, SHORT = "KOSinstoppholdsd0000", "KOSliggedogntids0000"

_FUNCTION = Column("function", nullable=False, description="SSB's code for the function, or for a group of SSB's")
KOSTRA_AREA_FUNCTION = Table(
    name="kostra_area_function", sources=(INPUT,), description="Which KOSTRA functions SSB sums into each of its groups. The list is this project's, and the functions add up to SSB's own sum for the group.",
    key=("area", "function"), columns=(Column("area", nullable=False, description="SSB's code for the group, for example FGK8b"), _FUNCTION))
KOSTRA_FUNCTION_PART = Table(
    name="kostra_function_part", sources=(INPUT,), description="What the gross spending on a function is made of in the whole country, as SSB gives it.",
    key=("function", "split", "part"),
    columns=(_FUNCTION, Column("split", nullable=False, description="use (how the money was used), building (the parts of running a building) or roads"), Column("part", nullable=False),
             Column("ordinal", "integer", nullable=False), Column("inside", description="the part this one is inside of; empty for a part that stands by itself"),
             Column("label", nullable=False, description="this project's words for the part"), Column("ssb_label", description="SSB's own name for the figure; empty for a part worked out as what is left"),
             Column("amount", "integer", nullable=False, description="1000 kr"), Column("year", nullable=False), Column("ssb_table", nullable=False)))
KOSTRA_FUNCTION_COUNT = Table(
    name="kostra_function_count", sources=(INPUT,), description="What SSB counts inside a function where it gives no kroner for the parts. Never turned into kroner.",
    key=("function", "count_id", "part"),
    columns=(_FUNCTION, Column("count_id", nullable=False), Column("ordinal", "integer", nullable=False), Column("title", nullable=False), Column("part", nullable=False),
             Column("label", nullable=False), Column("ssb_label", description="SSB's own name; empty for a part worked out as the difference between two of SSB's"), Column("value", "real", nullable=False), Column("unit", nullable=False),
             Column("of_a_whole", "integer", nullable=False, description="1 when the parts are shares of one sum"), Column("note", description="what a reader has to know"), Column("year", nullable=False), Column("ssb_table", nullable=False)))
KOSTRA_FUNCTION_CONTENT = Table(
    name="kostra_function_content", sources=(GUIDE,), description="What is booked on a function, in the words of the ministry's guide to the accounts.",
    key=("function", "ordinal"),
    columns=(_FUNCTION, Column("ordinal", "integer", nullable=False), Column("level", "integer", nullable=False, description="1, or 2 for an item under the one before"), Column("text", nullable=False),
             Column("guide", nullable=False), Column("edition", nullable=False), Column("publisher", nullable=False), Column("guide_url", nullable=False), Column("read_on", nullable=False)))
TABLES = (KOSTRA_AREA_FUNCTION, KOSTRA_FUNCTION_PART, KOSTRA_FUNCTION_COUNT, KOSTRA_FUNCTION_CONTENT)


def _use(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    """How the money was used. What the parts leave of the gross spending is a row of its own, below zero when they come to more."""
    parts, rows = record["parts"], _rows(record, "use", USE)
    left = parts.get("AGD10", 0) - sum(r["amount"] for r in rows if not r["inside"])
    return [*rows, _row(record, "use", len(USE), REST[0], None, REST[1], None, left)] if left else rows


def _building(record: Mapping[str, Any], rent: Mapping[str, Any] | None, use: Mapping[str, Any]) -> list[dict[str, Any]]:
    joined = {**record, "parts": {**record["parts"], "A590": use["parts"].get("A590", 0), **(rent or {}).get("parts", {})}, "names": {**use["names"], **record["names"], **(rent or {}).get("names", {})}}
    rows = _rows(joined, "building", BUILDING)
    for row in rows:   # each amount says the table it is from
        row["ssb_table"] = {"depreciation": use["table"], "rent": (rent or record)["table"]}.get(row["part"], record["table"])
    named = {r["part"]: r["amount"] for r in rows}
    left = named.get("running", 0) - named.get("cleaning", 0) - named.get("energy", 0)
    return [*rows, _row(record, "building", len(BUILDING), RUNNING_REST[0], "running", RUNNING_REST[1], None, left)]


def _row(record: Mapping[str, Any], split: str, ordinal: int, part: str, inside: str | None, label: str, ssb_label: str | None, amount: int) -> dict[str, Any]:
    return {"function": record["function"], "split": split, "part": part, "ordinal": ordinal, "inside": inside, "label": label, "ssb_label": ssb_label, "amount": amount, "year": record["year"], "ssb_table": record["table"]}


def _rows(record: Mapping[str, Any], split: str, parts: Iterable[tuple]) -> list[dict[str, Any]]:
    return [_row(record, split, n, part, inside, label, record["names"].get(code), record["parts"][code]) for n, (part, code, label, inside) in enumerate(parts) if record["parts"].get(code)]


def _counts(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    spec, values, names = COUNTS[record["read"]], dict(record["parts"]), dict(record["names"])
    if DAYS in values and SHORT in values:   # SSB gives the whole and the short stays; the long ones are the difference
        values["long"], names["long"] = values.pop(DAYS) - values[SHORT], None
    return [{"function": record["function"], "count_id": record["read"], "ordinal": n, "title": spec["title"], "part": code, "label": label, "ssb_label": names.get(code), "value": values[code], "unit": spec["unit"],
             "of_a_whole": int(spec["whole"]), "note": spec["note"], "year": record["year"], "ssb_table": record["table"]} for n, (code, label) in enumerate(spec["parts"].items()) if values.get(code)]


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = [r for r in _lines(build.input(INPUT).path) if r.get("type") == BREAKDOWN and r["function"] not in PENSION]
    if not records:   # an older copy of SSB's figures has none: the build then has no such tables, and the page says so
        return
    by = {(r["read"], r["function"]): r for r in records}
    functions = {r["code"]: r for r in build.rows("kostra_function")}
    use = {code: r for (read, code), r in by.items() if read == "use" and functions.get(code, {}).get("gross_operating_expenditure")}
    use = {code: r for code, r in use.items() if (r["parts"].get("AGD10"), r["year"]) == (functions[code]["gross_operating_expenditure"], functions[code]["year"])}
    left_out: list[str] = []

    def whole(adds_up: bool, name: str) -> bool:
        if not adds_up:
            left_out.append(name)
        return adds_up

    fields = ("gross_operating_expenditure", "net_operating_expenditure")
    areas = {area: [code for code in listed.split() if code in use] for area, listed in AREAS.items() if area in use}
    areas = {area: codes for area, codes in areas.items() if whole(all(sum(functions[c][f] or 0 for c in codes) == functions[area][f] for f in fields), f"area {area}")}
    parts: list[dict[str, Any]] = []
    for code, r in use.items():
        bought = r["parts"].get("AGD51", 0) - sum(r["parts"].get(a, 0) for a in ("A370", "AG2", "AG3"))
        rows = _use(r)
        rest = next((row["amount"] for row in rows if row["part"] == REST[0]), 0)
        if whole(abs(bought) <= SLACK and abs(rest) <= max(LARGEST_REST, LARGEST_REST_SHARE * abs(r["parts"]["AGD10"])), f"use {code}"):
            parts += rows
    for (read, code), r in by.items():
        if read == "building" and code in use:
            rows = _building(r, by.get(("rent", code)), use[code])
            own = use[code]["parts"].get("AGD4", 0) - sum(row["amount"] for row in rows if not row["inside"])
            if whole(abs(own) <= SLACK and all(row["amount"] >= 0 for row in rows), f"building {code}"):
                parts += rows
        elif read == "roads" and code in use:
            parts += _rows(r, "roads", ROADS)
    counts = [row for r in records if r["read"] in COUNTS and r["function"] in use for row in _counts(r)]
    guide = json.loads(Path(build.input(GUIDE).path).read_text("utf-8"))
    said = {"guide": guide["title"], "edition": guide["edition"], "publisher": guide["publisher"], "guide_url": guide["url"], "read_on": guide["read_on"]}
    build.add(KOSTRA_AREA_FUNCTION, [{"area": area, "function": code} for area, codes in areas.items() for code in codes])
    build.add(KOSTRA_FUNCTION_PART, parts)
    build.add(KOSTRA_FUNCTION_COUNT, counts)
    build.add(KOSTRA_FUNCTION_CONTENT, [{"function": f["function"], "ordinal": n, **p, **said} for f in guide["functions"] if f["function"] in use for n, p in enumerate(f["paragraphs"])])

    # Held a second way, over the rows that are written.
    top: dict[str, int] = {}
    for p in parts:
        if p["split"] == "use" and not p["inside"]:
            top[p["function"]] = top.get(p["function"], 0) + p["amount"]
    build.check_none("kostra parts: the parts of a function add up to its gross spending", [code for code, amount in top.items() if amount != functions[code]["gross_operating_expenditure"]])
    build.check_none("kostra parts: a count is above zero", [f"{c['function']} {c['part']}" for c in counts if c["value"] <= 0])
    build.check_none("kostra parts: no pension function is taken apart", sorted(PENSION & {p["function"] for p in parts}))
    build.notes["kostra_parts"] = {"functions": sum(1 for c in use if c.isdigit()), "areas": len(areas), "with_the_parts_of_a_building": len({p["function"] for p in parts if p["split"] == "building"}),
                                   "with_counts_inside": len({c["function"] for c in counts}), "described_in_the_guide": len({f["function"] for f in guide["functions"]} & set(use)),
                                   "left_out_because_it_did_not_add_up": sorted(left_out), "guide_edition": guide["edition"],
                                   "what_is_not_here": "kroner for the tasks inside a function, such as special education; nobody publishes them"}
