"""Which Stortinget case made each change to the state budget (issue #11).

DFØ's file has one row per decision on a post. A change during the year carries a short text that names the
documents behind it: ``2025.06.20 Prp: p146/24-25 i540/24-25`` is Prop. 146 (2024-2025) and Innst. 540
(2024-2025). Stortinget's case list gives each case a reference that names the same documents:
``Prop. 146 S (2024-2025), Innst. 540 S (2024-2025)``.

This module reads both and joins them on kind of document, number and session. That is all it does:

* nothing is matched on titles, dates or amounts;
* a row whose text names no document ("lønnsoppgj", "VedtakDok8") is said to name none, and is not linked;
* where a row names both a proposition and a recommendation and they are in different cases, the row is
  marked and linked to neither;
* where a document is in several cases, the row is linked to all of them and says so. The budget proposition,
  Prop. 1 S, is in one case per committee recommendation.

The adopted budget itself ("Saldert budsjett") names no document in DFØ's file and is not linked here.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

LINK_TYPE = "VEDTATT_I_SAK"
RECORD_TYPE = "budget_decision_link"
KINDS = {"p": "proposition", "i": "recommendation", "v": "decision"}
STATUSES = ("one_case", "several_cases", "no_case_in_the_sessions_read", "documents_in_different_cases", "names_no_document", "session_not_read")
# "p146/24-25", "i540/24-25", "i42S/21-22", "v332/21-22"
_REF_RE = re.compile(r"(?<![a-zæøå])([piv])(\d+)([A-Z]{0,2})/(\d{2})-(\d{2})(?!\d)", re.IGNORECASE)
_PREFIX_RE = re.compile(r"^\d{4}\.\d{2}\.\d{2}\s+Prp:\s*")
# "Prop. 146 S (2024-2025)", "Prop. 1 LS (2025-2026)", "Innst. 540 S (2024-2025)"
_CASE_DOC_RE = re.compile(r"\b(Prop|Innst)\.\s*(\d+)\s*([A-Z]{0,2})\s*\((\d{4})-(\d{4})\)")
WAGE_RE = re.compile(r"l[øo]nnsoppg", re.IGNORECASE)


def session_of(first: str, second: str) -> str | None:
    """``24``, ``25`` to ``2024-2025``. None when the two years do not follow each other."""
    start, end = int(first), int(second)
    if (start + 1) % 100 != end:
        return None
    century = 1900 if start >= 90 else 2000
    return f"{century + start}-{century + start + 1}"


def read_label(label: str) -> dict[str, Any]:
    """The documents a change row names, as written, and what kind of text it is when it names none."""
    text = _PREFIX_RE.sub("", label)
    documents = []
    for match in _REF_RE.finditer(text):
        session = session_of(match.group(4), match.group(5))
        documents.append({"kind": KINDS[match.group(1).lower()], "number": int(match.group(2)), "letters_as_written": match.group(3) or None,
                          "session": session, "as_written": match.group(0)})
    if documents:
        kind = "documents"
    elif WAGE_RE.search(text):
        kind = "wage_settlement"
    else:
        kind = "other_text"
    return {"text_as_written": text, "reads_as": kind, "documents": documents}


def case_index(cases: Iterable[Mapping[str, Any]]) -> tuple[dict[tuple[str, int, str], list[str]], dict[str, Mapping[str, Any]], set[str]]:
    """``(kind, number, session) -> case ids`` from each case's own reference, the cases by id, and the sessions read."""
    index: dict[tuple[str, int, str], list[str]] = defaultdict(list)
    by_id: dict[str, Mapping[str, Any]] = {}
    sessions: set[str] = set()
    for case in cases:
        by_id[case["id"]] = case
        if case.get("session"):
            sessions.add(case["session"])
        for match in _CASE_DOC_RE.finditer(str(case.get("reference") or "")):
            key = ("proposition" if match.group(1) == "Prop" else "recommendation", int(match.group(2)), f"{match.group(4)}-{match.group(5)}")
            if case["id"] not in index[key]:
                index[key].append(case["id"])
    return index, by_id, sessions


def link_id(budget_line: str, label: str, case: str) -> str:
    digest = hashlib.sha256(f"{LINK_TYPE}\n{budget_line}\n{label}\n{case}".encode()).hexdigest()
    return f"link:{digest[:20]}"


def _decide(read: Mapping[str, Any], index: Mapping[tuple[str, int, str], list[str]], sessions: set[str]) -> tuple[str, list[str], list[str]]:
    """Status, the cases, and notes for one change row."""
    documents = [d for d in read["documents"] if d["kind"] in ("proposition", "recommendation") and d["session"]]
    if not documents:
        return "names_no_document", [], (["names_only_a_decision_number"] if read["documents"] else [])
    found = {d["as_written"]: set(index.get((d["kind"], d["number"], d["session"]), [])) for d in documents}
    by_kind = {kind: set().union(*(found[d["as_written"]] for d in documents if d["kind"] == kind)) for kind in ("proposition", "recommendation")
               if any(d["kind"] == kind for d in documents)}
    notes = [f"no_case_names_{d['kind']}_{d['as_written']}" for d in documents if not found[d["as_written"]]]
    if not any(by_kind.values()):
        # A document of a session whose cases were not read cannot be found; say that apart from "not found".
        if all(d["session"] not in sessions for d in documents):
            return "session_not_read", [], notes
        return "no_case_in_the_sessions_read", [], notes
    if len(by_kind) == 2 and all(by_kind.values()):
        both = by_kind["proposition"] & by_kind["recommendation"]
        if not both:
            return "documents_in_different_cases", [], notes
        cases = sorted(both)
    else:
        cases = sorted(set().union(*by_kind.values()))
    return ("one_case" if len(cases) == 1 else "several_cases"), cases, notes


def decision_links(lines: Iterable[Mapping[str, Any]], cases: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """One record per change row of the budget file, with the cases its documents are in, and a report."""
    index, by_id, sessions = case_index(cases)
    rows: list[dict[str, Any]] = []
    for line in lines:
        seen: Counter[str] = Counter()
        for decision in line["decisions"]:
            if decision["kind"] != "change":
                continue
            seen[decision["label"]] += 1
            read = read_label(decision["label"])
            status, found, notes = _decide(read, index, sessions)
            rows.append({
                "type": "budget_decision", "id": f"{line['id']}#{hashlib.sha256((decision['label'] + chr(10) + str(seen[decision['label']])).encode()).hexdigest()[:12]}",
                "budget_line": line["id"], "year": line["year"], "date": decision["date"], "amount": decision["amount"],
                "label_as_written": decision["label"], "reads_as": read["reads_as"], "documents": read["documents"],
                "status": status, "cases": found, "notes": notes,
                "links": [{"id": link_id(line["id"], decision["label"], case), "type": LINK_TYPE, "link_class": "asserted", "method": "source_asserted",
                           "asserted_by": ["dfo", "stortinget"], "from": line["id"], "to": case, "confidence": None, "review_status": None,
                           # A row whose document is in several cases gets one link per case. Each says so, so that a
                           # reader of the links alone does not count one decision as several.
                           "row_status": status, "cases_the_row_is_linked_to": len(found),
                           "case_reference_as_written": by_id[case].get("reference")} for case in found],
            })
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("two change rows got the same id")
    return {"records": rows, "report": report(rows, sessions)}


def report(rows: list[Mapping[str, Any]], sessions: set[str]) -> dict[str, Any]:
    naming = [r for r in rows if r["reads_as"] == "documents" and r["status"] != "names_no_document"]
    linked = [r for r in naming if r["cases"]]

    def share(part: int, whole: int) -> float | None:
        return round(part / whole, 4) if whole else None

    per_year = {}
    for year in sorted({r["year"] for r in rows}):
        ours = [r for r in naming if r["year"] == year]
        per_year[str(year)] = {"change_rows": sum(r["year"] == year for r in rows), "naming_a_document": len(ours),
                               "linked": sum(bool(r["cases"]) for r in ours), "share_linked": share(sum(bool(r["cases"]) for r in ours), len(ours))}
    not_linked = Counter(d["as_written"] for r in naming if not r["cases"] for d in r["documents"])
    return {
        "type": "budget_decision_links_report", "sessions_read": sorted(sessions), "change_rows": len(rows),
        "by_what_the_text_reads_as": dict(Counter(r["reads_as"] for r in rows)),
        "rows_naming_a_proposition_or_recommendation": len(naming),
        "linked_to_at_least_one_case": len(linked), "share_linked": share(len(linked), len(naming)),
        "by_status": dict(Counter(r["status"] for r in rows)),
        "distinct_texts": len({r["label_as_written"].split(" ", 1)[-1] for r in rows}),
        "distinct_cases_linked": len({case for r in rows for case in r["cases"]}),
        "amount_in_rows_linked": sum(r["amount"] for r in linked), "amount_in_rows_naming_a_document": sum(r["amount"] for r in naming),
        "per_year": per_year,
        "documents_in_most_rows_not_linked": [{"document": name, "rows": count} for name, count in not_linked.most_common(15)],
        "what_is_not_linked": "The adopted budget names no document in DFØ's file. Rows about wage settlements and rows with other text name none either.",
    }
