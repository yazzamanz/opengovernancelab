"""The Storting case behind a law decision: its documents, the steps of its handling and its votes (issue #121, value case 8).

Stortinget's data service gives every law case of a session: the documents of the case (the proposition, the
committee's recommendation, the law decision), the dated events of its handling, and its votes with the counts for
and against. The connector ``stortinget`` reads them (``python -m stortinget law-cases``). This step puts the cases of
the sessions that were read into tables and sets each next to the law decision it names.

**Two sources say one thing each, and nothing is inferred.** Lovdata says which law decision a law came from
(``act_origin``). Stortinget says which case a law decision belongs to. The join is on the id of the law decision.

**Only the sessions that were read.** A build reads the newest sessions, not all of them. Every answer says which,
and a law decision of another session has no case here; that says nothing about the decision.

**Stortinget does not document the codes of the events.** They are kept as given, with the name Stortinget gives
the step each belongs to, and no meaning is added. A date Stortinget has not set is empty.

**Votes are counts.** Who voted what is not read by the connector. Stortinget's vote data starts in session 2011-2012.

**Members of Stortinget are named where Stortinget names them in its own words.** The title of a case that is a
members' bill names the members ("Representantforslag fra stortingsrepresentantene …"), and a vote's topic can name a
party. These are Stortinget's texts about people in an official role, and they are kept as written. No field, id,
index or count is made per person.

**A law decision can become more than one law.** Each act that names the decision has its own row. For many votes Stortinget gives -1 where a count would stand. What that says is not
documented, so such a count is empty here and the page says that Stortinget gives no count. It is never read as
"nobody" and never as "everybody".

**The committee is the committee.** The case names the committee Stortinget gives it to (issue #1364). Its rapporteur, a member of
Stortinget, is not read: no field is made per person.

**The consultation is not here.** No source says which of the ministries' consultations led to which proposal. The
committees' own hearings are in ``steps/hearings.py``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "storting_law_cases"
# One session has about a hundred law cases. A build reads at least the session before the current one whole.
FEWEST_CASES = 50
# Of the acts whose law decision is of a session read, all had a case on 19 December 2026. Fewer than this share
# means the cases and the acts do not belong together.
SMALLEST_SHARE = 0.9
COVERS = "the records, in the file's order, without the time and the checksum of each fetch"
CASE_URL = "https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p={}"

_DECISION = re.compile(r"^storting:publication:((?:vedtak|beso)-(\d{4})\d{2}-\d{3})$")
_SESSION = re.compile(r"^\d{4}-\d{4}$")

STORTING_CASE = Table(
    name="storting_case", sources=(INPUT,),
    description="A case in Stortinget that is a law case, or that names a law decision, in one of the sessions this build read.",
    key=("id",), indexes=(("session", "id"),),
    columns=(
        Column("id", nullable=False, description="storting:case:{Stortinget's id of the case}"),
        Column("title", nullable=False), Column("case_type", description="the kind of case, as Stortinget names it"),
        Column("session", nullable=False, description="the newest session read whose list has the case; a case carried over is in two lists and is one case"),
        Column("reference", description="Stortinget's reference text for the case, naming its documents"),
        Column("procedure", description="the procedure, as Stortinget names it"),
        Column("committee", description="the committee's name, as Stortinget writes it; empty when it names none or was not read (note law_cases.committee_read)"),
        Column("finished", "boolean", description="whether Stortinget marks the case as finished"),
        Column("summary", description="Stortinget's short text on what was decided, as written"),
        Column("url", nullable=False, description="the case's page at stortinget.no, for a person to open"),
        Column("documents", "json", nullable=False, description="the documents Stortinget lists for the case, in its order: kind, text and address; minutes of meetings are left out"),
        Column("events", "json", nullable=False, description="the dated events of the handling, in Stortinget's order: the step's name, Stortinget's code for the event, the date"),
        Column("first_event", description="the earliest date among the events"), Column("last_event", description="the latest date among the events"),
        Column("votes", "integer", nullable=False, description="how many votes the case has in storting_vote"),
        Column("law_decisions", "integer", nullable=False, description="how many law decisions the case names"),
    ))

CASE_DECISION = Table(
    name="storting_case_decision", sources=(INPUT, "law_origin"),
    description="A law decision a case names, and the act Lovdata says came from that decision. Stortinget's statement on the one side, Lovdata's on the other.",
    key=("case_id", "law_decision_id", "ordinal"), indexes=(("law_decision_id", "case_id", "ordinal"), ("act_id",)),
    columns=(
        Column("case_id", nullable=False), Column("law_decision_id", nullable=False, description="Stortinget's id of the law decision, for example vedtak-202526-072"),
        Column("ordinal", "integer", nullable=False, description="1 for the first act that names the decision, in the order of the acts' ids; a decision that became two laws has two rows"),
        Column("session", nullable=False, description="the session of the law decision"),
        Column("named_in", nullable=False, description="where Stortinget names it: publications (the case's list of documents), reference (its reference text), or both"),
        Column("act_id", description="an act whose header in Norsk Lovtidend names this decision; empty when no act in the packs names it"),
        Column("law_decision_url", description="the decision's page at stortinget.no"),
    ))

STORTING_VOTE = Table(
    name="storting_vote", sources=(INPUT,),
    description="One vote in a case: what was voted on and the counts. Who voted what is not read. A vote taken for two cases handled together is a row under each.",
    key=("case_id", "id"), indexes=(("case_id", "time"),),
    columns=(
        Column("id", nullable=False), Column("case_id", nullable=False), Column("time", description="when the vote was taken"),
        Column("topic", description="what was voted on, as Stortinget writes it"), Column("adopted", "boolean", description="whether it was adopted"),
        Column("votes_for", "integer", description="empty when Stortinget gives no count"), Column("votes_against", "integer", description="empty when Stortinget gives no count"),
        Column("absent", "integer", description="empty when Stortinget gives no count"),
        Column("alternative_to", description="the vote this one was an alternative to, where Stortinget says so"),
    ))

TABLES = (STORTING_CASE, CASE_DECISION, STORTING_VOTE)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


def records_sha256(path: str | Path) -> str:
    """A checksum of what Stortinget says, not of when it was asked: its answers carry the time they were made."""
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "provenance"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def read_on(path: str | Path) -> str | None:
    """The day Stortinget was read, in UTC: the earliest among the records. The page shows it, so it is a part of the build."""
    return min((record["provenance"]["retrieved_at"][:10] for record in _lines(path)), default=None)


def _count(value: Any) -> int | None:
    """Stortinget writes -1 where it gives no count. That is no number of votes, so it is empty here."""
    return None if value == -1 else value


def run(build: Build, options: Mapping[str, Any]) -> None:
    from .origin import decision_url

    records = _lines(build.input(INPUT).path)
    sessions = sorted({r["session"] for r in records})
    newest: dict[str, dict[str, Any]] = {}
    for record in sorted(records, key=lambda r: r["session"]):  # a case carried over is read under two sessions; the newer answer is kept
        newest[record["id"]] = record
    acts_of: dict[str, list[str]] = defaultdict(list)  # law decision -> the acts whose header names it
    if "act_origin" in build.tables:
        for act in build.rows("act_origin"):
            for named in act["named"]:
                if named.get("id"):
                    acts_of[named["id"]].append(act["act_id"])

    cases, decisions, votes = [], [], []
    for case in newest.values():
        dated = sorted(e["date"] for e in case["events"] if e.get("date"))
        named: dict[str, set[str]] = defaultdict(set)
        for where, ids in (("publications", case.get("law_decision_ids") or []), ("reference", case.get("law_decision_ids_in_reference") or [])):
            for publication in ids:
                named[publication].add(where)
        for publication, where in sorted(named.items()):
            found = _DECISION.match(publication)
            decision = found.group(1) if found else publication
            start = int(found.group(2)) if found else None
            for ordinal, act in enumerate(sorted(set(acts_of.get(decision) or [])) or [None], start=1):
                decisions.append({"case_id": case["id"], "law_decision_id": decision, "ordinal": ordinal, "session": f"{start}-{start + 1}" if start else "",
                                  "named_in": "both" if len(where) == 2 else next(iter(where)), "act_id": act, "law_decision_url": decision_url(decision)})
        for vote in case.get("votes") or []:
            votes.append({"id": vote["id"], "case_id": case["id"], "time": vote.get("time"), "topic": vote.get("topic"),
                          "adopted": vote.get("adopted"), "votes_for": _count(vote.get("for")), "votes_against": _count(vote.get("against")), "absent": _count(vote.get("absent")),
                          "alternative_to": vote.get("alternative_to")})
        cases.append({
            "id": case["id"], "title": case["title"], "case_type": case.get("case_type"), "session": case["session"], "reference": case.get("reference"),
            "procedure": (case.get("procedure") or {}).get("name"), "committee": (case.get("committee") or {}).get("name") or None, "finished": case.get("finished"),
            "summary": (case.get("short_decision") or "").replace("\r\n", "\n").strip() or None, "url": CASE_URL.format(case["source_id"]),
            "documents": [{"kind": p.get("type_name"), "text": p.get("text"), "url": p.get("url")} for p in case.get("publications") or [] if p.get("type_name") != "referat"],
            "events": [{"step": e.get("step_name"), "code": e.get("code"), "date": e["date"]} for e in case["events"] if e.get("date")],
            "first_event": dated[0] if dated else None, "last_event": dated[-1] if dated else None,
            "votes": len(case.get("votes") or []), "law_decisions": len(named),
        })
    unique = decisions  # one row per case, decision and act that names the decision
    more_than_one_act = len({d["law_decision_id"] for d in decisions if d["ordinal"] > 1})
    build.add(STORTING_CASE, cases)
    build.add(CASE_DECISION, unique)
    build.add(STORTING_VOTE, votes)
    # The day Stortinget was read, not the date of an event: an event can be a planned entry into force years ahead (issue #971).
    build.state(INPUT, as_of=read_on(build.input(INPUT).path))

    build.check("law cases: at least one session was read, and each has the shape of a session", bool(sessions) and all(_SESSION.match(s) for s in sessions), ", ".join(sessions))
    build.check("law cases: the sessions were read whole", len(cases) >= FEWEST_CASES, f"{len(cases)} cases; at least {FEWEST_CASES}")
    build.check_none("law cases: every law decision a case names has an id and an address of a shape that has been opened",
                     [f"{d['case_id']} {d['law_decision_id']}" for d in unique if not d["law_decision_url"] or not d["session"]])
    case_ids = {c["id"] for c in cases}
    build.check_none("law cases: every vote belongs to a case that is a row", [v["id"] for v in votes if v["case_id"] not in case_ids])
    build.check_none("law cases: no vote is there twice under one case", [f"{c} {v}" for (c, v), n in Counter((v["case_id"], v["id"]) for v in votes).items() if n > 1])
    build.check_none("law cases: the counts of a vote are whole numbers that are not negative",
                     [v["id"] for v in votes if any(v[k] is not None and (not isinstance(v[k], int) or v[k] < 0) for k in ("votes_for", "votes_against", "absent"))])
    build.check_none("law cases: every event shown has a date", [c["id"] for c in cases if any(not re.match(r"^\d{4}-\d{2}-\d{2}$", e["date"] or "") for e in c["events"])])
    if "act_origin" in build.tables:
        in_sessions = {d for d in acts_of if (found := re.match(r"^(?:vedtak|beso)-(\d{4})", d)) and f"{found.group(1)}-{int(found.group(1)) + 1}" in sessions}
        with_case = in_sessions & {d["law_decision_id"] for d in unique}
        build.check("law cases: the acts whose law decision is of a session read have a case",
                    not in_sessions or len(with_case) / len(in_sessions) >= SMALLEST_SHARE, f"{len(with_case)} of {len(in_sessions)}; at least {SMALLEST_SHARE:.0%}")
    else:
        in_sessions, with_case = set(), set()
    build.notes["law_cases"] = {
        "sessions_read": sessions, "cases": len(cases),
        # Records from a connector older than issue #1364 have no committee field: then an empty committee says nothing.
        "committee_read": all("committee" in c for c in newest.values()), "cases_without_a_committee": sum(1 for c in cases if not c["committee"]), "cases_that_name_a_law_decision": sum(1 for c in cases if c["law_decisions"]),
        "law_decisions_named": len({d["law_decision_id"] for d in unique}), "of_those_named_by_an_act_in_lovtidend": len({d["law_decision_id"] for d in unique if d["act_id"]}),
        "law_decisions_named_by_more_than_one_act": more_than_one_act,
        "acts_whose_law_decision_is_of_a_session_read": len(in_sessions), "of_those_with_a_case": len(with_case),
        "votes": len({v["id"] for v in votes}), "votes_under_more_than_one_case": len(votes) - len({v["id"] for v in votes}),
        "votes_without_a_count_from_stortinget": len({v["id"] for v in votes if v["votes_for"] is None or v["votes_against"] is None}), "cases_with_votes": sum(1 for c in cases if c["votes"]),
        "event_codes": "Stortinget does not document the codes of the events. They are kept as given; no meaning is added.",
        "what_is_not_here": "sessions that were not read; who voted what; the consultation before the proposal; the text of the documents",
    }
