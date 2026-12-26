"""Where a kommune itself publishes what a reader of its page needs: today its meetings and case papers.

The input is a small file kept in the repository, ``core/publish/sources/kommune_sources.jsonl``: one line per kommune and kind
of source, with the address, the page of the kommune's own that links to it, and the day that was read. A program found the
first ones, and tips from readers and from the kommune add to them (docs/design/2026-12-24-sources-from-the-kommune.md).

**Only the address is kept.** Case papers can name private persons, so nothing of what stands behind the link is read into the
build (AGENTS.md rule 3). A kommune with no line is one we have found no address for, never one that publishes nothing.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..build import Build
from ..outsidelinks import host_of, is_under
from ..tables import Column, Table

INPUT = "kommune_sources"
FILE = Path(__file__).resolve().parents[2] / "sources" / "kommune_sources.jsonl"
SOURCE = "kommune_own_sites"
ATTRIBUTION = "Lenker til kommunenes egne nettsider, samlet av prosjektet."
KINDS = ("meetings",)  # the calendar of the kommune's political meetings, with the case papers
# The systems kommuner publish meetings in whose robots.txt said no to every program on 24 December 2026. A person can open them.
# innsyn.onacos.no answers 403 to a program that asks for robots.txt, which we read as a no.
CLOSED_TO_PROGRAMS = ("elementscloud.no", "innsynpluss.onacos.no", "innsyn.onacos.no", "opengov.360online.com", "documaster.no")
FIELDS = {"region_code", "kind", "url", "found_on", "read_on"}
# What stopped a program that asked the address on 26 December 2026 (issue #822). A line has it only when something did.
STOPPED = {
    "own_site": "the kommune's own robots.txt closes the page to programs",
    "leads_on": "the page itself can be read, but it links to one of the closed systems",
}

KOMMUNE_SOURCE = Table(
    name="kommune_source", sources=(INPUT,),
    description="An address where a kommune publishes something about itself. The address only: nothing of what stands there is in the build.",
    key=("region_code", "kind"),
    columns=(
        Column("region_code", nullable=False), Column("kind", nullable=False, description="meetings: the calendar of political meetings, with the case papers"),
        Column("url", nullable=False), Column("found_on", nullable=False, description="the page of the kommune's own that links to the address"),
        Column("read_on", nullable=False, description="the day that page was read (YYYY-MM-DD)"),
        Column("stopped_by", description="what keeps a program from reading the meetings: system (the address is in a closed system), leads_on (" + STOPPED["leads_on"] + "), own_site (" + STOPPED["own_site"] + "); empty when nothing known does"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (KOMMUNE_SOURCE,)


def _is_address(url: Any) -> bool:
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and "." in (parts.hostname or "") and not (parts.username or parts.password or parts.port or parts.fragment)
    except (AttributeError, TypeError, ValueError):
        return False


def fault(line: Mapping[str, Any]) -> str | None:
    """Why a line cannot be used, or None."""
    if set(line) - {"stopped_by"} != FIELDS or line.get("stopped_by", "own_site") not in STOPPED:
        return "fields"
    if not re.fullmatch(r"\d{4}", str(line["region_code"])) or line["kind"] not in KINDS:
        return "kommune or kind"
    if not _is_address(line["url"]) or not _is_address(line["found_on"]):
        return "address"
    return None if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(line["read_on"])) else "day"


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines = [json.loads(line) for line in Path(build.input(INPUT).path).read_text("utf-8").splitlines() if line.strip()]
    build.check_none("kommune sources: every line has a kommune, a known kind, two public addresses and a day",
                     [(line.get("region_code"), why) for line in lines if (why := fault(line))])
    build.check_none("kommune sources: no kommune has two of one kind",
                     [key for key, n in Counter((line.get("region_code"), line.get("kind")) for line in lines).items() if n > 1])
    known = {r["region_code"] for r in build.rows("kommune_population")}
    rows = []
    for line in lines:
        if not fault(line) and line["region_code"] in known:
            closed = any(is_under(host_of(line["url"]), name) for name in CLOSED_TO_PROGRAMS)
            rows.append({**line, "stopped_by": "system" if closed else line.get("stopped_by"), "review_status": "unreviewed"})
    build.add(KOMMUNE_SOURCE, rows)
    build.notes["kommune_sources"] = {"kommuner": len(known), "with_meetings": len(rows), "closed_to_programs": sum(r["stopped_by"] == "system" for r in rows),
                                      "lines_for_no_kommune_in_the_build": sorted(line["region_code"] for line in lines if line.get("region_code") not in known)}
