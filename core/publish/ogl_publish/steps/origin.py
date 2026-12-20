"""Where an act came from: the proposal, the committee's recommendation and Stortinget's law decision (issue #119, value case 4).

Lovdata writes one line in the header of every law it announces in Norsk Lovtidend, for example "Prop. 42 L
(2025–2026), Innst. 372 L (2025–2026), Lovvedtak 72 (2025–2026). Stortingets første og andre gangs behandling hhv.
4. og 8. juni 2026. Fremmet av Kunnskapsdepartementet." The connector ``lovtidend`` reads that line. This step puts
it into a table, one row per act, so that the acts named in the note under a section (``section_change``) and in a
document's header (``document_change``) can each be shown with the Storting decision behind them.

**It is Lovdata's statement.** Nothing is inferred and Stortinget is not asked. The id of the law decision is built
the way Stortinget numbers them (``vedtak-202526-072``, and ``beso-200001-015`` for the Odelsting before October
2009), and so is the address at stortinget.no for a person to open; both shapes were opened and found on
20 December 2026. The text of the documents named is not here.

**From 2001 only.** Lovtidend's open packs start on 1 January 2001. An act announced before that has no row, and the
page says so; it does not say that the act had no decision.

**Who put the proposal forward** is kept only when the line names a ministry or Stortinget. Anything else after
"Fremmet av" is left out, and so are those words of the line.

**Licence.** The packs are from Lovdata's open data. Lovdata's list of the files names no licence for them, so the
input has ``licence_verified: false``. The owner decided on 20 December 2026 that the source is used and named.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "law_origin"
FIRST_YEAR = 2001
# The packs held 3,103 laws on 19 December 2026. Far fewer means a pack was not read whole.
FEWEST_ACTS = 2_500
# Of the laws of the build announced from 2001 on, all 437 had a row on 19 December 2026. Fewer than this share
# means the packs of Lovtidend and the pack of current laws do not belong together.
SMALLEST_SHARE = 0.95
COVERS = "the records, in the file's order, without the time of fetching and the checksum of the pack each was read from"

_ACT = re.compile(r"^law:(\d{4})-\d{2}-\d{2}-\d+$")
_DECISION = re.compile(r"^(vedtak|beso)-(\d{4})(\d{2})-\d{3}$")
_PART = re.compile(r"^[A-Za-zÆØÅæøå]+-,?$")
_LAST = re.compile(r"^[A-Za-zÆØÅæøå]*departement(?:et)?$", re.IGNORECASE)


def is_body(value: str) -> bool:
    """A ministry by its name ("Justis- og politidepartementet", "Departementet"), or Stortinget. Nothing else is kept.

    Every word but the last must be "og" or a part of a compound name ("Barne-,", "likestillings-"); the last must end
    in "departement" or "departementet". A sentence that only holds the word is not a name of that shape.
    """
    words = value.split()
    return value == "Stortinget" or (bool(words) and bool(_LAST.match(words[-1])) and all(w == "og" or _PART.match(w) for w in words[:-1]))


_PROPOSED = re.compile(r"\s*Frem(?:met|ja) av\b.*$", re.DOTALL)
KIND = {"prop": "proposal", "ot_prp": "proposal", "dokument_8": "proposal", "representantforslag": "proposal", "dokument": "proposal",
        "innst": "recommendation", "innst_o": "recommendation", "lovvedtak": "law_decision", "besl_o": "law_decision"}

ACT_ORIGIN = Table(
    name="act_origin", sources=(INPUT,),
    description="An act announced in Norsk Lovtidend from 2001 on, with the proposal, the recommendation and the law decision Lovdata's header names for it.",
    key=("act_id",), indexes=(("law_decision_id",),),
    columns=(
        Column("act_id", nullable=False, description="law:{date}-{number}, the same id a note or a header names the act by"),
        Column("title"), Column("short_title"),
        Column("in_build", "boolean", nullable=False, description="whether the act is itself a document of this build; an act that only changes other laws is not"),
        Column("proposal", description="the proposals the line names, as written: a proposition, or a proposal from members of Stortinget"),
        Column("recommendation", description="the committee's recommendations the line names, as written"),
        Column("law_decision", nullable=False, description="the law decisions the line names, as written"),
        Column("law_decision_id", nullable=False, description="Stortinget's id of the first law decision, built from the line"),
        Column("law_decision_url", nullable=False, description="that decision's address at stortinget.no, for a person to open"),
        Column("named", "json", nullable=False, description="every document the line names, in order: kind, part (proposal, recommendation, law_decision or other), text, session, and for a law decision its id and address"),
        Column("handling", description="the line's words on when Stortinget dealt with it, as written"),
        Column("proposed_by", description="the ministry the line says put it forward, or Stortinget; empty when the line names anything else"),
        Column("laws_changed", "integer", nullable=False, description="how many laws the act's header says it changes"),
        Column("source_file", nullable=False, description="the file in Lovtidend's pack the line was read from"),
    ))

TABLES = (ACT_ORIGIN,)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what the lines say, not of when or from which night's pack they were read."""
    digest = hashlib.sha256()
    for record in _lines(path):
        if isinstance(record.get("provenance"), dict):
            record = dict(record, provenance={k: v for k, v in record["provenance"].items() if k not in ("retrieved_at", "pack_sha256")})
        digest.update(json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def decision_url(publication_id: str) -> str | None:
    """The decision's page at stortinget.no. ``None`` when the id is of a shape that has not been opened and seen."""
    found = _DECISION.match(publication_id or "")
    if not found:
        return None
    kind, start, end = found.groups()
    if int(start) % 100 + 1 != int(end) and not (start.endswith("99") and end == "00"):
        return None
    session = f"{start}-{int(start) + 1}"
    return f"https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/{'Lovvedtak' if kind == 'vedtak' else 'Odelstinget'}/{session}/{publication_id}/"


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = _lines(build.input(INPUT).path)
    documents = {r["id"]: r for r in build.rows("document")}
    rows: list[dict[str, Any]] = []
    left_out = 0
    for record in records:
        decisions = {(d["kind"], d["number"], d["session"]): d["stortinget_publication_id"] for d in record["law_decisions"]}
        named = []
        for citation in record["citations"]:
            entry = {"kind": citation["kind"], "part": KIND.get(citation["kind"], "other"), "text": citation["text"], "session": citation["session"]}
            publication = decisions.get((citation["kind"], citation["number"], citation["session"]))
            if publication:
                entry["id"], entry["url"] = publication, decision_url(publication)
            named.append(entry)
        of = {part: ", ".join(n["text"] for n in named if n["part"] == part) or None for part in ("proposal", "recommendation", "law_decision")}
        first = next((n for n in named if n.get("id")), {})
        proposed = (record.get("proposed_by") or "").strip().rstrip(".") or None
        if proposed and not is_body(proposed):
            proposed, left_out = None, left_out + 1
        rows.append({
            "act_id": record["law"], "title": record.get("title"), "short_title": record.get("short_title"), "in_build": record["law"] in documents,
            "proposal": of["proposal"], "recommendation": of["recommendation"], "law_decision": of["law_decision"],
            "law_decision_id": first.get("id"), "law_decision_url": first.get("url"), "named": named,
            "handling": _PROPOSED.sub("", record.get("handling_text") or "").strip() or None, "proposed_by": proposed,
            "laws_changed": len(record.get("changes_laws") or []), "source_file": (record.get("provenance") or {}).get("file"),
        })
    build.add(ACT_ORIGIN, rows)
    newest = max((r["act_id"][4:14] for r in rows if _ACT.match(r["act_id"] or "")), default=None)
    if newest:
        build.state(INPUT, as_of=newest)

    build.check("origin: the packs of Lovtidend were read whole", len(rows) >= FEWEST_ACTS, f"{len(rows)} acts; at least {FEWEST_ACTS}")
    build.check_none("origin: every act has the id of a law, dated 2001 or later",
                     [r["act_id"] for r in rows if not (found := _ACT.match(r["act_id"] or "")) or int(found.group(1)) < FIRST_YEAR])
    build.check_none("origin: no act is there twice", [a for a, n in Counter(r["act_id"] for r in rows).items() if n > 1])
    build.check_none("origin: every act names a law decision, with Stortinget's id and an address of a shape that has been opened",
                     [r["act_id"] for r in rows if not r["law_decision"] or not r["law_decision_id"] or not r["law_decision_url"]])
    build.check_none("origin: every law decision named has an id and an address",
                     [r["act_id"] for r in rows if any(n["part"] == "law_decision" and not (n.get("id") and n.get("url")) for n in r["named"])])
    build.check_none("origin: who put it forward is a ministry or Stortinget, or is left out",
                     [r["act_id"] for r in rows if r["proposed_by"] and not is_body(r["proposed_by"])])
    build.check_none("origin: the words on the handling do not hold who put it forward", [r["act_id"] for r in rows if r["handling"] and re.search(r"Frem(met|ja) av", r["handling"])])
    have = {r["act_id"] for r in rows}
    laws_since = [key for key, d in documents.items() if d["kind"] == "law" and (found := _ACT.match(key)) and int(found.group(1)) >= FIRST_YEAR]
    with_row = sum(1 for key in laws_since if key in have)
    build.check("origin: the laws of the build announced from 2001 on have a row",
                not laws_since or with_row / len(laws_since) >= SMALLEST_SHARE, f"{with_row} of {len(laws_since)}; at least {SMALLEST_SHARE:.0%}")

    # How far the origin reaches into what the build already says about change: the acts the notes and headers name.
    in_notes = {r["act_id"] for r in build.rows("section_change") if r["act_id"] and r["act_id"].startswith("law:")}
    since = {a for a in in_notes if (found := _ACT.match(a)) and int(found.group(1)) >= FIRST_YEAR}
    build.notes["origin"] = {
        "acts": len(rows), "first_year": FIRST_YEAR, "newest_act": newest,
        "acts_that_are_documents_of_the_build": sum(1 for r in rows if r["in_build"]),
        "laws_of_the_build_from_2001_on": len(laws_since), "laws_of_the_build_with_an_origin": with_row,
        "acts_named_in_notes": len(in_notes), "acts_named_in_notes_from_2001_on": len(since), "acts_named_in_notes_with_an_origin": len(since & have),
        "acts_named_in_notes_from_before_2001": len(in_notes - since),
        "acts_with_two_law_decisions": sum(1 for r in rows if sum(1 for n in r["named"] if n["part"] == "law_decision") > 1),
        "acts_without_a_proposal_in_the_line": sum(1 for r in rows if not r["proposal"]),
        "proposed_by_left_out": left_out,
        "what_is_not_here": "acts announced before 2001; the text of the documents named; the Storting case and its votes; anything Stortinget itself says",
    }
