"""Changes on their way for the kommuner that no decided law shows yet, on the topic they bear on (issue #636).

The input is ``outlook_ahead.json`` from ``python -m kommune_outlook ahead``. The sentences are the publisher's, word for word, and still stood
on its page when it was read. Which items stand here, and under which topic, is this project's choice, ``curated`` and ``unreviewed``; the
heading is only the name of the subject. The list is not whole, and the pages say so.

**Old news is not shown as news.** After ``read_again`` an item is left out until somebody has read what became of it: by the build, and by
the pages on the reader's own day.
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

INPUT = "kommune_ahead"
TYPE = "kommune_ahead"
SOURCE = "changes-ahead"

KOMMUNE_AHEAD = Table(
    name="kommune_ahead", sources=(INPUT,), key=("id",), indexes=(("topic_id",),),
    description="A change on its way for every kommune that is not decided, in the publisher's own words, under the topic it bears on. Not every such change.",
    columns=(
        Column("id", nullable=False), Column("ordinal", "integer", nullable=False), Column("topic_id", nullable=False),
        Column("title", nullable=False, description="the name of the subject"), Column("publisher", nullable=False), Column("url", nullable=False),
        Column("says", "json", nullable=False, description="sentences word for word"), Column("said_on", nullable=False, description="YYYY-MM-DD"),
        Column("read_again", nullable=False, description="YYYY-MM-DD: after this day it is not shown before somebody has read what became of it"),
        Column("read_on", nullable=False, description="the day the page was read"),
        Column("link_class", nullable=False, description="curated on every row"), Column("review_status", nullable=False, description="unreviewed on every row: nobody outside the project has gone through the choice"),
    ))
TABLES = (KOMMUNE_AHEAD,)


def run(build: Build, options: Mapping[str, Any]) -> None:
    whole = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    build.check("kommune ahead: the connector's own checks passed", whole["ok"], "; ".join(whole["failures"]))
    read_on, topics = whole["retrieved_at"][:10], {t.id for t in load_topics()}
    old = [r["id"] for r in whole["rows"] if r["read_again"] < read_on]
    rows = [{**{k: r[k] for k in ("id", "title", "publisher", "url", "says", "said_on", "read_again")}, "topic_id": r["topic"], "ordinal": n, "read_on": read_on,
             "link_class": "curated", "review_status": "unreviewed"} for n, r in enumerate(r for r in whole["rows"] if r["id"] not in old)]
    build.check_none("kommune ahead: every change stands under a topic the pages have", [r["id"] for r in rows if r["topic_id"] not in topics])
    build.check_none("kommune ahead: every change has words, an address on the web and two days",
                     [r["id"] for r in rows if not r["says"] or not r["url"].startswith("https://") or not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[k]) for k in ("said_on", "read_again"))])
    build.add(KOMMUNE_AHEAD, rows)
    build.notes["kommune_ahead"] = {"changes": len(rows), "to_be_read_again": old, "missed": whole["notes"]["missed"]}
