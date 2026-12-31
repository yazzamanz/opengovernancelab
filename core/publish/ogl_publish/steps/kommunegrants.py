"""Money a kommune can apply for, beside the choices of a topic (issue #636).

The input is ``outlook_grants.json`` from ``python -m kommune_outlook grants``: schemes whose own page still says, word for word, what is held
here of what they give and when the deadline is. The words are the publisher's. Which schemes stand here, and under which topic, is this
project's choice, ``curated`` and ``unreviewed``. The list is not whole, and the pages say so.

**A deadline that has passed is never shown as open.** The build leaves out a scheme whose day was over when it was read, and the pages look at
the reader's own day too, since a page can stand for a while after it was made.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ogl_ontology.groups.topics import load_topics

from ..build import Build
from ..tables import Column, Table

INPUT = "kommune_grants"
TYPE = "kommune_grants"
SOURCE = "grants-for-kommuner"

KOMMUNE_GRANT = Table(
    name="kommune_grant", sources=(INPUT,), key=("id",), indexes=(("topic_id",),),
    description="A scheme a kommune can apply to for money, in the publisher's own words, under the topic it bears on. Not every scheme there is.",
    columns=(
        Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("topic_id", nullable=False), Column("title", nullable=False, description="the heading of the page"),
        Column("publisher", nullable=False), Column("url", nullable=False), Column("says", nullable=False, description="what one can apply for, word for word"),
        Column("money", "json", nullable=False, description="what it covers and what the kommune pays, sentences word for word"), Column("deadline", nullable=False, description="word for word"),
        Column("ends_on", description="YYYY-MM-DD, for a deadline that comes once"), Column("yearly", description="MM-DD, for a deadline that comes every year"),
        Column("read_on", nullable=False, description="the day the page was read"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row: nobody outside the project has gone through the choice of schemes"),
    ))
TABLES = (KOMMUNE_GRANT,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    whole = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    build.check("kommune grants: the connector's own checks passed", whole["ok"], "; ".join(whole["failures"]))
    read_on, topics = whole["retrieved_at"][:10], {t.id for t in load_topics()}
    over = [r["id"] for r in whole["rows"] if r["ends_on"] and r["ends_on"] < read_on]
    rows = [{**{k: r[k] for k in ("id", "title", "publisher", "url", "says", "money", "deadline", "ends_on", "yearly")}, "topic_id": r["topic"], "ordinal": n, "read_on": read_on,
             "link_class": "curated", "review_status": "unreviewed"} for n, r in enumerate(r for r in whole["rows"] if r["id"] not in over)]
    build.check_none("kommune grants: every scheme stands under a topic the pages have", [r["id"] for r in rows if r["topic_id"] not in topics])
    build.check_none("kommune grants: every scheme has an address on the web and one deadline",
                     [r["id"] for r in rows if not r["url"].startswith("https://") or not r["deadline"] or (r["ends_on"] is None) == (r["yearly"] is None)
                      or not re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{2}-\d{2}", r["ends_on"] or r["yearly"])])
    build.add(KOMMUNE_GRANT, rows)
    build.notes["kommune_grants"] = {"schemes": len(rows), "deadline_over": over, "missed": whole["notes"]["missed"]}
