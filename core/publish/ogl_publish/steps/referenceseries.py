"""Oil and gas, and electricity, year by year, with the publishers' own forecasts, as tables (issue #1120). What they are: ``ogl_publish.referenceseries``.

A source that could not be read leaves its series out and gets a line among what is not here. It never stops the rest of the portal.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import referenceseries as own
from ..build import Build
from ..tables import Column, Table
from .ministries import SSB

INPUT = "reference_series_"   # and the name of the source
COVERS = "the source's series with what it states of its licence; not when they were read"


def records(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines()]


def sources_in(path: str | Path) -> list[dict[str, Any]]:
    """The sources that were read, as the connector wrote them."""
    return [r for r in records(path) if r["type"] == "reference_source" and r["read"]]


def records_sha256(path: str | Path, source: str) -> str:
    kept = [{k: v for k, v in r.items() if k != "read_on"} for r in records(path) if r["source"] == source]
    return hashlib.sha256(json.dumps(kept, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def tables(sources: tuple[str, ...]) -> tuple[Table, Table, Table]:
    return (
        Table(name=own.VALUES, sources=sources, key=("series", "year"), description="Oil and gas, and electricity: one figure for one series and year, measured or the publisher's own forecast. This project makes no forecast.",
              columns=(Column("series", nullable=False), Column("year", "integer", nullable=False), Column("value", "real", nullable=False), Column("unit", nullable=False),
                       Column("kind", nullable=False, description="measured, or forecast: always the publisher's own"), Column("publisher", nullable=False),
                       Column("url", nullable=False, description="where a person can open it"), Column("read_on", nullable=False, description="the day it was read"))),
        Table(name=own.SERIES, sources=sources, key=("id",), description="What each reference series is of, who says so and what a reader must know about it.",
              columns=(Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("source", nullable=False), Column("sector", nullable=False), Column("group", nullable=False, description="series that belong in one picture"),
                       Column("title", nullable=False), Column("unit", nullable=False), Column("publisher", nullable=False), Column("page", nullable=False), Column("data_url", description="the file or extract that was read, when it has an address of its own"),
                       Column("scenario", description="the publisher's name for the future it describes, when it has several"), Column("edition", description="the publisher's analysis, or the day it updated the figures"),
                       Column("note"), Column("summed", description="what this project has added up; null when every figure stands so in the source"), Column("read_on", nullable=False))),
        Table(name=own.GAP, sources=sources, key=("id",), description="What was looked for and is not among the reference series, with why and where to look.",
              columns=(Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("sector", nullable=False), Column("title", nullable=False), Column("text", nullable=False), Column("url", nullable=False))))


def run(build: Build, options: Mapping[str, Any]) -> None:
    inputs = {i.name: i for i in build.inputs}
    read = [name for name in own.SOURCES if INPUT + name in inputs]
    series = [r for name in read for r in records(inputs[INPUT + name].path) if r["type"] == "reference_series" and r["source"] == name]
    if SSB in inputs:
        found = own.ssb_series(json.loads(line) for line in Path(inputs[SSB].path).read_text("utf-8").splitlines() if '"type": "reference_line"' in line)
        series += found
        read += [own.SSB] if found else []
    if not series:
        build.notes["reference_series"] = {"made": False, "not_read": list(own.SOURCES)}
        return
    order = list(own.SECTORS)
    series.sort(key=lambda s: (order.index(s["sector"]), list(own.SOURCES).index(s["source"])))   # stable: the order of the source within it
    about, values = own.rows(series)
    not_read = [name for name in own.SOURCES if name not in read]
    gaps = [{"id": f"not-read-{name}", "sector": own.SOURCES[name][0], "title": f"Tallene fra {own.SOURCES[name][1]}", "text": "Vi fikk ikke lest tallene denne gangen.", "url": own.PAGES[name]} for name in not_read] + [dict(g) for g in own.GAPS]
    value_table, about_table, gap_table = tables(tuple(SSB if name == own.SSB else INPUT + name for name in own.SOURCES if name in read))
    build.add(value_table, values)
    build.add(about_table, about)
    build.add(gap_table, [{**g, "ordinal": n} for n, g in enumerate(gaps)])
    build.check_none("reference series: every figure is measured or the publisher's own forecast, and has a unit, a publisher, an address and a day",
                     [f"{v['series']} {v['year']}" for v in values if v["kind"] not in (own.MEASURED, own.FORECAST) or not (v["unit"] and v["publisher"] and v["url"].startswith("https://") and v["read_on"])])
    last = {s["id"]: max((v["year"] for v in s["values"] if v["kind"] == own.MEASURED), default=0) for s in series}
    build.check_none("reference series: no year is a forecast before the last one that was measured", [f"{v['series']} {v['year']}" for v in values if v["kind"] == own.FORECAST and v["year"] <= last[v["series"]]])
    build.check_none("reference series: no year that was measured is still to come", [f"{v['series']} {v['year']}" for v in values if v["kind"] == own.MEASURED and v["year"] >= int(v["read_on"][:4])])
    build.notes["reference_series"] = {"made": True, "series": len(about), "figures": len(values), "forecast": sum(v["kind"] == own.FORECAST for v in values), "not_read": not_read}
