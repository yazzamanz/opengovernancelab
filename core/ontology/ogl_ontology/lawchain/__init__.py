"""From a law to the Stortinget case it came from (law chain, steps 1 and 2).

Two statements by two sources are put together, and nothing is inferred:

* Lovdata says which law decision a law came from (``law_decision_link`` from the ``lovtidend`` connector).
* Stortinget says which case a law decision belongs to: in the list of publications of a
  ``storting_law_case``, or in the case's reference text ("Lovvedtak 91-96 (2024-2025)"). Each row says which
  of the two named it (``named_in``). For cases from before October 2009 Stortinget names the law decision
  in neither place, so those laws reach a decision and no case this way.

The join is on the id of the law decision, ``storting:publication:vedtak-202526-072``, which Stortinget gives
and which the ``lovtidend`` connector builds from Lovdata's line. Where the sessions read hold Stortinget's own
list of law decisions, the view also says whether each built id is in that list.

Dates are set next to each other and not explained. A case has events with codes Stortinget does not document.
The view reports how often an event code carries the same date as the law's id; it does not say what the
event is.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any


def _session_of(publication: str) -> str | None:
    """``2025-2026`` from ``storting:publication:vedtak-202526-072``."""
    parts = publication.rsplit(":", 1)[-1].split("-")
    if len(parts) != 3 or len(parts[1]) != 6 or not parts[1].isdigit():
        return None
    start = int(parts[1][:4])
    return f"{start}-{start + 1}"


def law_chain(links: Iterable[Mapping[str, Any]], law_cases: Iterable[Mapping[str, Any]],
              publications: Iterable[Mapping[str, Any]], origins: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """One row per law whose law decision is from a session that was read from Stortinget."""
    law_cases, publications = list(law_cases), list(publications)
    sessions = sorted({c["session"] for c in law_cases} | {p["session"] for p in publications})
    listed = {p["id"] for p in publications if p["publication_type"] == "lovvedtak"}
    sessions_with_list = {p["session"] for p in publications if p["publication_type"] == "lovvedtak"}
    cases_of: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    named_in: dict[tuple[str, str], list[str]] = {}
    for case in law_cases:  # a case carried over is read under two sessions; it is one case
        for decision in sorted({*case["law_decision_ids"], *case.get("law_decision_ids_in_reference", [])}):
            if (decision, case["id"]) not in seen:
                seen.add((decision, case["id"]))
                cases_of[decision].append(case)
                named_in[(decision, case["id"])] = [where for where, ids in (
                    ("publications", case["law_decision_ids"]),
                    ("reference", case.get("law_decision_ids_in_reference", []))) if decision in ids]
    titles = {o["law"]: o.get("short_title") or o.get("title") for o in origins}
    rows, outside = [], 0
    same_date: Counter[str] = Counter()
    events_seen: Counter[str] = Counter()
    for link in sorted(links, key=lambda l: (l["from"], l["to"])):
        session = _session_of(link["to"])
        if session not in sessions:
            outside += 1
            continue
        law_date = link["from"].split(":", 1)[1][:10]
        found = cases_of.get(link["to"], [])
        cases = []
        for case in found:
            dated = [e for e in case["events"] if e["date"]]
            for code in {e["code"] for e in dated}:
                events_seen[code] += 1
            for code in {e["code"] for e in dated if e["date"] == law_date}:
                same_date[code] += 1
            cases.append({
                "id": case["id"], "title": case["title"], "reference": case["reference"], "finished": case["finished"],
                "named_in": named_in[(link["to"], case["id"])],
                "proposition_ids": case["proposition_ids"],
                "publications": [p["publication_id"] for p in case["publications"] if p["publication_id"]],
                "first_dated_event": min((e["date"] for e in dated), default=None),
                "last_dated_event": max((e["date"] for e in dated), default=None),
                "events_on_the_laws_date": sorted({e["code"] for e in dated if e["date"] == law_date}),
                "votes": len(case["votes"]),
            })
        rows.append({
            "law": link["from"], "law_title": titles.get(link["from"]), "law_date": law_date,
            "law_decision": link["to"], "decision_session": session,
            "in_stortingets_list": (link["to"] in listed) if session in sessions_with_list else None,
            "cases": cases,
            "status": "one_case" if len(cases) == 1 else "no_case_found" if not cases else "more_than_one_case",
            "evidence": link["evidence"],
        })
    with_law = {r["law_decision"] for r in rows}
    by_status = Counter(r["status"] for r in rows)
    with_case = [r for r in rows if r["cases"]]
    return {
        "type": "law_chain", "sessions_read_from_stortinget": sessions, "rows": rows,
        "the_join_is": "Lovdata names the law decision of a law; Stortinget names the law decision of a case",
        "summary": {
            "links_in_the_sessions_read": len(rows), "links_from_other_sessions": outside,
            "laws": len({r["law"] for r in rows}), "by_status": dict(sorted(by_status.items())),
            # Stortinget lists the decision and no law in the Lovtidend packs names it. The packs may be older than
            # the list, or the law may not be announced yet; the view does not say which.
            "law_decisions_in_stortingets_list_that_no_law_names": sorted(listed - with_law),
            "law_decision_in_stortingets_list": dict(sorted(Counter(str(r["in_stortingets_list"]) for r in rows).items())),
            "cases_with_a_proposition": sum(bool(c["proposition_ids"]) for r in with_case for c in r["cases"]),
            "cases_with_votes": sum(c["votes"] > 0 for r in with_case for c in r["cases"]),
            "event_codes_on_the_laws_date": {code: {"cases": same_date[code], "of_cases_with_that_event_dated": events_seen[code]}
                                             for code in sorted(same_date)},
            "event_codes_note": "Stortinget does not document the event codes. The counts say how often a code "
                                "has the date in the law's id; they do not say what the event is.",
        },
    }


def section_history(part: str, amendment_links: Iterable[Mapping[str, Any]],
                    origins: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The acts Lovdata's note under one part of a law names, each with where that act came from.

    ``amendment_links`` are ``HAR_ENDRINGSLOV`` links from ``law_graph_agent.section_notes``; ``origins`` maps a
    law id to its ``law_origin`` record. An act from before 2001 has no origin record, because the open
    Lovtidend packs start there. The list is what the note says. It is not a claim that the note is complete.
    """
    acts = []
    for link in sorted((l for l in amendment_links if l["from"] == part), key=lambda l: l["to"]):
        origin = origins.get(link["to"])
        acts.append({
            "act": link["to"], "note_starts": link["note_starts"],
            "act_title": (origin or {}).get("short_title") or (origin or {}).get("title"),
            "origin": "not_in_lovtidend_packs" if origin is None else "found",
            "origin_text": (origin or {}).get("origin_text"),
            "law_decisions": [f"storting:publication:{d['stortinget_publication_id']}" for d in (origin or {}).get("law_decisions", [])
                              if d["stortinget_publication_id"]],
            "propositions": [c["text"] for c in (origin or {}).get("citations", []) if c["kind"] in ("prop", "ot_prp")],
        })
    return {"type": "section_history", "part": part, "acts": acts,
            "evidence": next((l["evidence"] for l in amendment_links if l["from"] == part), None),
            "is": "the acts named in Lovdata's note under this part, with the origin Lovdata gives each act",
            "is_not": "a complete list back in time, or a statement of who wrote a change"}


def amendment_coverage(amendment_links: Iterable[Mapping[str, Any]], origins: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """How many of the acts the notes name can be followed to a law decision."""
    links = list(amendment_links)
    acts = {l["to"] for l in links}
    found = {a for a in acts if a in origins}
    return {
        "amendment_links": len(links), "parts": len({l["from"] for l in links}), "amending_acts": len(acts),
        "amending_acts_with_an_origin": len(found), "amendment_links_whose_act_has_an_origin": sum(l["to"] in found for l in links),
        "amending_acts_from_2001_on_without_an_origin": sorted(a for a in acts - found if a[4:8] >= "2001"),
        "amending_acts_before_2001": sum(a[4:8] < "2001" for a in acts),
        "note": "The open Lovtidend packs start in 2001, so an older act has no origin record.",
    }


CHANGE_LINK_TYPE = "ENDRER_DEL"  # the act changes this part of a law, by the marking Lovdata puts in the act


def _change_link_id(act: str, node: str, change: str) -> str:
    import hashlib
    return "link:" + hashlib.sha256(f"{CHANGE_LINK_TYPE}\n{act}\n{node}\n{change}".encode()).hexdigest()[:20]


def change_links(changes: Iterable[Mapping[str, Any]], documents: Iterable[str],
                 find_sections: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Links from an act to the sections it changes, where the section is a node of the law graph.

    ``changes`` are ``law_change`` records from the ``lovtidend`` connector. ``documents`` are the ids of the
    documents in the graph, and ``find_sections(document, number)`` returns the graph's section nodes with that
    number (``LawGraph.find_sections``). The section is looked up; it is never built from the path. Each
    change gets a status, and only ``section_in_graph`` gives a link:

    * ``document_not_listed_by_the_act``: the act's header does not list the document the marking names.
    * ``document_not_in_graph``: the changed law is not in the graph (repealed since, or not a current law).
    * ``not_a_section``: the marking names a chapter, a part or the whole law.
    * ``section_number_changed_since``: the same act, or a later one, moves a whole section from or to that
      number in that law. The number in the path may then mean another section than the one with that number
      today, and the format does not say whether a path in a renumbering act means the number before or after.
    * ``section_not_in_graph``: the law is in the graph and has no section with that number today.
    * ``section_number_ambiguous``: more than one section of the law has that number.

    For a move the section is the one moved from. Several changes inside one section give one link per kind
    of change, with every path kept.
    """
    documents = set(documents)
    changes = list(changes)

    def order(act: str) -> tuple[str, int]:
        date, _, number = act.split(":", 1)[1].rpartition("-")
        return date, int(number) if number.isdigit() else 0

    # Whole-section moves: (law, section number) to the acts that move a section from or to that number.
    renumbered: dict[tuple[str, str], list[tuple[str, int]]] = defaultdict(list)
    for change in changes:
        target = change.get("moved_to")
        if (change["change"] == "move" and target and change["unit_kind"] == "section" and not change["steps"]
                and target["unit_kind"] == "section" and not target["steps"]):
            renumbered[(change["document"], change["unit"])].append(order(change["act"]))
            renumbered[(target["document"], target["unit"])].append(order(change["act"]))
    links: dict[str, dict[str, Any]] = {}
    statuses: Counter[str] = Counter()
    by_year: dict[str, Counter[str]] = defaultdict(Counter)
    for change in sorted(changes, key=lambda c: (c["act"], c["id"])):
        if not change["document_in_the_acts_list"]:
            status, node = "document_not_listed_by_the_act", None
        elif change["document"] not in documents:
            status, node = "document_not_in_graph", None
        elif change["unit_kind"] != "section":
            status, node = "not_a_section", None
        elif any(moved >= order(change["act"]) for moved in renumbered.get((change["document"], change["unit"]), ())):
            status, node = "section_number_changed_since", None
        else:
            found = find_sections(change["document"], change["unit"])
            status = "section_in_graph" if len(found) == 1 else "section_not_in_graph" if not found else "section_number_ambiguous"
            node = found[0] if len(found) == 1 else None
        statuses[status] += 1
        by_year[change["act"][4:8]][status] += 1
        if node is None:
            continue
        identity = _change_link_id(change["act"], node, change["change"])
        link = links.setdefault(identity, {
            "type": CHANGE_LINK_TYPE, "id": identity, "link_class": "asserted", "method": "source_asserted",
            "asserted_by": "lovdata", "from": change["act"], "to": node, "change": change["change"], "paths": [],
            "changes": [], "confidence": None, "review_status": None, "provenance": change["provenance"]})
        link["changes"].append(change["id"])
        if change["path"] not in link["paths"]:
            link["paths"].append(change["path"])
    out = sorted(links.values(), key=lambda l: (l["from"], l["to"], l["change"]))
    return out, {
        "changes": sum(statuses.values()), "by_status": dict(sorted(statuses.items())),
        "by_year_of_the_act": {year: dict(sorted(counts.items())) for year, counts in sorted(by_year.items())},
        "links": len(out), "acts": len({l["from"] for l in out}), "sections": len({l["to"] for l in out}),
        "links_by_change": dict(sorted(Counter(l["change"] for l in out).items())),
        "coverage_note": "Lovdata marks changes this way from 2022 on, and for most acts only from 2024 on. "
                         "No link from an act is not a statement that the act changed nothing.",
        "whole_section_moves": sum(len(acts) for acts in renumbered.values()) // 2,
        "laws_with_a_whole_section_move": len({document for document, _ in renumbered}),
        "section_lookup_note": "A section is looked up by its number in today's law. A change to a number that the "
                               "same act or a later act moves a whole section from or to gets no link, because the "
                               "number may mean another section today. A section an act added and a later act "
                               "repealed, or one in a law that is no longer in force, has no node and no link.",
    }


def every_act_marked_from(by_year: Mapping[str, Mapping[str, int]]) -> str | None:
    """The first year from which every act that lists the laws it changes also marks the parts it changes.

    ``by_year`` is the ``by_year`` of the manifest ``python -m lovtidend changes`` writes. A year with no such act
    does not count either way. None when the last year read is not covered.
    """
    first = None
    for year in sorted(by_year):
        counts = by_year[year]
        listing = counts.get("laws_that_list_documents_they_change", 0)
        if listing and counts.get("laws_with_change_markings", 0) < listing:
            first = None
        elif listing and first is None:
            first = year
    return first


def notes_against_markings(amendment_links: Iterable[Mapping[str, Any]], change_links: Iterable[Mapping[str, Any]],
                           by_year: Mapping[str, Mapping[str, int]]) -> dict[str, Any]:
    """Whether the note under a section names every act that, by its own marking, changed that section.

    ``amendment_links`` are ``HAR_ENDRINGSLOV`` links (the note names the act as one that changed the part),
    ``change_links`` are ``ENDRER_DEL`` links (the act marks the section as one it changes), and ``by_year`` is the
    manifest's coverage of the markings. Both kinds of link are Lovdata's; the check sets one against the other per
    act and section and counts. It says nothing of acts that mark no section, which before 2024 is most of them.
    """
    named = defaultdict(set)
    for link in amendment_links:
        named[link["from"]].add(link["to"])
    pairs: dict[tuple[str, str], list[str]] = defaultdict(list)
    for link in change_links:
        pairs[(link["from"], link["to"])].append(link["change"])
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    missing = []
    for (act, section), kinds in sorted(pairs.items()):
        year = counts[act[4:8]]
        year["marked"] += 1
        if act in named[section]:
            year["named_in_the_note"] += 1
        else:
            year["not_named_in_the_note"] += 1
            missing.append({"act": act, "section": section, "changes": sorted(set(kinds))})
    return {
        "type": "notes_against_markings",
        "every_act_marked_from": every_act_marked_from(by_year),
        "by_year_of_the_act": {y: {k: c[k] for k in ("marked", "named_in_the_note", "not_named_in_the_note")} for y, c in sorted(counts.items())},
        "not_named_in_the_note": missing,
        "counted": "one per act and section the act marks and the law graph has; a section is named when the note under it names the act as one that changed it",
        "is_not": "a reason why a note leaves an act out, or a check of acts that mark no section",
    }


RESULT_LINK_TYPE = "HAR_HORINGSRESULTAT"  # the consultation has this result, by the ministry's own link on its page
_LOVDATA_RE = __import__("re").compile(
    r"^https?://(?:www\.)?lovdata\.no/(?:dokument/)?(?:[A-Za-z]+/)?(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?:[/?#].*)?$")
_REGJERINGEN_PAGE_RE = __import__("re").compile(r"^https://www\.regjeringen\.no/(?P<path>[^?#]*)/id(?P<id>\d+)/?(?:[?#].*)?$")
_PROPOSITION_ADDRESS_RE = __import__("re").compile(r"/prop\.-(?P<number>\d+)-(?P<letter>[a-z]{1,2})-(?P<start>\d{4})(?P<end>\d{4})/")


def result_target(href: str) -> dict[str, Any]:
    """What a link under "Høringsresultat" points to, read from its address alone.

    A law or regulation on lovdata.no gets the id the law graph uses. A page on regjeringen.no gets
    ``regjeringen:page:{id}`` with the number in its address; when the address is that of a proposition
    (``…/prop.-42-l-20252026/id…/``) the number, letter and session written in the address are given too.
    They are what the address says. No title is read, and nothing is looked up.
    """
    found = _LOVDATA_RE.match(href)
    if found:
        number = found["number"]
        if found["kind"] == "lov":
            return {"kind": "law", "id": f"law:{found['date']}-{int(number) if number else 0}", "proposition": None}
        return {"kind": "regulation", "id": f"forskrift:{found['date']}-{number}" if number else f"forskrift:{found['date']}",
                "proposition": None}
    found = _REGJERINGEN_PAGE_RE.match(href)
    if found:
        named = _PROPOSITION_ADDRESS_RE.search("/" + found["path"] + "/")
        proposition = None
        if named and int(named["end"]) == int(named["start"]) + 1:
            proposition = {"number": int(named["number"]), "letter": named["letter"].upper(),
                           "session": f"{named['start']}-{named['end']}"}
        return {"kind": "proposition_page" if proposition else "government_page", "id": f"regjeringen:page:{found['id']}",
                "proposition": proposition}
    return {"kind": "other", "id": None, "proposition": None}


def consultation_result_links(pages: Iterable[Mapping[str, Any]],
                              documents: Iterable[str] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """One link per document a consultation page links to under "Høringsresultat".

    The ministry states the link on the consultation's own page. Nothing is matched on titles, dates or names.
    A consultation whose page states no result has no link; that says what the page shows, not what became of
    the consultation. The other direction, a proposition's page that names its consultation, is not read.

    ``documents`` are the ids of the laws and regulations in the law graph. When they are given, a link to a law
    or a regulation says in ``target_in_graph`` whether that document is there (a regulation of a municipality,
    or one since repealed, is not). Without them, and for a page on regjeringen.no, the field is null.
    """
    import hashlib

    known = set(documents) if documents is not None else None

    links: dict[str, dict[str, Any]] = {}
    other, pages_read, with_section, with_link = [], 0, 0, 0
    for page in sorted(pages, key=lambda p: p["id"]):
        pages_read += 1
        with_section += "horingsresultat" in page["sections"]
        found = False
        for stated in page["result_links"]:
            target = result_target(stated["href"])
            if target["id"] is None:
                other.append({"consultation": page["id"], "href": stated["href"]})
                continue
            found = True
            identity = "link:" + hashlib.sha256(f"{RESULT_LINK_TYPE}\n{page['id']}\n{target['id']}".encode()).hexdigest()[:20]
            links.setdefault(identity, {
                "type": RESULT_LINK_TYPE, "id": identity, "link_class": "asserted", "method": "source_asserted",
                "asserted_by": "regjeringen", "from": page["id"], "to": target["id"], "target_kind": target["kind"],
                "target_in_graph": (target["id"] in known) if known is not None and target["kind"] in ("law", "regulation") else None,
                "proposition_in_the_address": target["proposition"], "direction": "consultation_page_to_result",
                "stated_on": page["url"], "href": stated["href"], "text_as_written": stated["text"],
                "confidence": None, "review_status": None, "provenance": page["provenance"]})
        with_link += found
    out = sorted(links.values(), key=lambda l: (l["from"], l["to"]))
    targets = Counter(l["to"] for l in out)
    return out, {
        "consultation_pages_read": pages_read, "pages_with_a_result_section": with_section,
        "pages_with_a_stated_result_link": with_link, "pages_without_a_stated_result_link": pages_read - with_link,
        "links": len(out), "links_by_target_kind": dict(sorted(Counter(l["target_kind"] for l in out).items())),
        "consultations_with_more_than_one_result": sum(1 for n in Counter(l["from"] for l in out).values() if n > 1),
        "results_named_by_more_than_one_consultation": sum(1 for n in targets.values() if n > 1),
        "law_and_regulation_targets_checked_against_the_graph": known is not None,
        "law_and_regulation_targets_in_the_graph": sum(l["target_in_graph"] is True for l in out),
        "law_and_regulation_targets_not_in_the_graph": sum(l["target_in_graph"] is False for l in out),
        "result_links_to_something_else": other,
        "the_link_is": "stated by the ministry under Høringsresultat on the consultation's page",
        "direction": "from the consultation page to the result. A proposition's page that names its consultation is not read.",
        "without_a_link": "A page without a stated result link says nothing about what became of the consultation: "
                          "the section is filled in by hand, and no proposition was looked for by any other method.",
    }
