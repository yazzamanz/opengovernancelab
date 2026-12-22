"""A directorate's own comments to the sections of a law, set under each section (issue #191, step 2; issue #152).

Helsedirektoratet publishes some laws and regulations "med kommentarer": under each section, the directorate's
comment on how it reads the section. The connector ``helsedirektoratet`` reads those pages; this step keeps the
comments whose section is in the law graph and puts each one under its section.

- **The words are the directorate's.** Nothing is shortened, summarised or judged here. A comment is shown as the
  directorate wrote it, with the date the directorate gives for its last change and the address of its page.
- **A comment is tied to a section by the link the directorate itself gives** (the Lovdata address in the page's
  markup), never by a guess from the heading. A block with no such link is not read (the connector lists them).
- **A section with no comment here has no comment from these pages.** It does not mean the directorate has not
  written about it elsewhere (in a veileder, a letter or another rundskriv).

**Licence.** Helsedirektoratet states NLOD for the content of its open data APIs (om-oss/apne-data-api). The rundskriv
pages are ordinary web pages, not API content, so the licence is not marked as verified (rule 6).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "helsedirektoratet_commentaries"
COVERS = "the records, in the file's order, without the time of the fetch and the checksum of each page"
ISSUER = "Helsedirektoratet"
ADDRESS_START = "https://www.helsedirektoratet.no/rundskriv/"
# On 21 Dec 2026 the pages held 232 commented sections over five rundskriv; far fewer means the pages were not read whole.
FEWEST_ROWS = 100

RUNDSKRIV_COMMENT = Table(
    name="rundskriv_comment", sources=(INPUT,),
    description="A directorate's own comment to one section of a law or regulation, from its rundskriv 'med kommentarer', "
                "in the directorate's words.",
    key=("id",), indexes=(("section_id",), ("document_id",)),
    columns=(
        Column("id", nullable=False, description="issuer, rundskriv, document and section anchor"),
        Column("issuer", nullable=False, description="the directorate that wrote the comment"),
        Column("rundskriv", nullable=False, description="the rundskriv's short name in the directorate's address"),
        Column("rundskriv_title", description="the rundskriv's own title, as the breadcrumb of the directorate's page names it; empty when the page gave none, and the portal then shows the short name"),
        Column("chapter_heading", description="the first heading of the directorate's page: the chapter the comment stands in; empty when the page gave none"),
        Column("document_id", nullable=False, description="the law or regulation the section is in"),
        Column("section_id", nullable=False, description="the section the comment is to, from the Lovdata link the directorate gives"),
        Column("heading", nullable=False, description="the section's heading as the directorate's page shows it"),
        Column("comment", nullable=False, description="the directorate's comment, as text, in its own words"),
        Column("comment_characters", "integer", nullable=False, description="the length of the comment in characters"),
        Column("last_changed", description="the date the directorate gives for the last change of the page's content"),
        Column("page_url", nullable=False, description="the directorate's page the comment is on"),
        Column("section_url", nullable=False, description="the address of the section on the directorate's page"),
    ))
TABLES = (RUNDSKRIV_COMMENT,)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the records say, not of when the pages were fetched."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = _lines(build.input(INPUT).path)
    sections = {row["id"] for row in build.rows("section")} if "section" in build.tables else None
    rows, without_comment, not_in_graph = [], [], []
    for record in records:
        if not (record.get("comment") or "").strip():
            without_comment.append(record["id"])
            continue
        if sections is not None and record["section_id"] not in sections:
            not_in_graph.append(record["id"])
            continue
        rows.append({
            "id": record["id"], "issuer": ISSUER, "rundskriv": record["rundskriv"],
            "rundskriv_title": " ".join((record.get("rundskriv_title") or "").split()) or None,
            "chapter_heading": " ".join((record.get("chapter_heading") or "").split()) or None, "document_id": record["document_id"],
            "section_id": record["section_id"], "heading": record["heading"], "comment": record["comment"],
            "comment_characters": len(record["comment"]), "last_changed": record.get("last_changed"),
            "page_url": record["page_url"], "section_url": record["section_url"],
        })
    build.add(RUNDSKRIV_COMMENT, rows)

    fewest = int(options.get("fewest_rundskriv_comments") or FEWEST_ROWS)
    build.check("rundskriv comments: the directorate's pages were read whole", len(rows) >= fewest, f"{len(rows)} comments; at least {fewest}")
    build.check_none("rundskriv comments: no comment is there twice", [k for k, n in Counter(r["id"] for r in rows).items() if n > 1])
    build.check_none("rundskriv comments: the length is the comment's own", [r["id"] for r in rows if r["comment_characters"] != len(r["comment"])])
    build.check_none("rundskriv comments: each comment's section is in its document",
                     [r["id"] for r in rows if not r["section_id"].startswith("section:" + r["document_id"].split(":", 1)[1] + ":")])
    build.check_none("rundskriv comments: every address is the directorate's own page under " + ADDRESS_START,
                     [r["id"] for r in rows if not (r["page_url"].startswith(ADDRESS_START) and r["section_url"].startswith(ADDRESS_START))])
    build.notes["rundskriv_comments"] = {
        "issuer": ISSUER, "comments": len(rows), "sections": len({r["section_id"] for r in rows}),
        "documents": len({r["document_id"] for r in rows}), "by_rundskriv": dict(sorted(Counter(r["rundskriv"] for r in rows).items())),
        "blocks_without_a_comment": len(without_comment), "sections_not_in_the_graph": sorted(not_in_graph),
        "what_is_not_here": "the directorate's veiledere and letters; other directorates' rundskriv; any judgement of what a comment means",
    }
