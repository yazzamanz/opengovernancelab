"""Court decisions and preparatory works, set under the sections they are about (issues #153 and #151).

**Decisions of Høyesterett** (``court_decision_section``). The court presents each decision at domstol.no with a title, a
summary and most often a line "Rettsområde" that ends in the sections the case was about. The connector ``domstol`` reads
those from 1 November 2021, the day from which the court removes private persons' names from every decision. A row is one
decision and one section. ``link_basis`` says where the section is named: ``court_lists_it`` ("Rettsområde") or
``named_in_the_summary`` (the title or the summary). The citation is read by the same reader as for rundskriv
(``citedin.Linker``), with the same rule on time: a decision from before a section got its number is not tied to it.

**Committees' recommendations** (``preparatory_remark``). Lovdata says which acts have changed a section, and which
recommendation each act came from (``section_change``, ``act_origin``). The connector ``stortinget`` reads the
recommendation and keeps the paragraphs that name a section. A paragraph is set under a section only when

- the recommendation is the one behind an act that changed the section, or behind the law itself, and
- the paragraph names the section's number, with that law's name beside it, or with no law's name when no other law the act
  touches has a section with that number that it changed, and
- the section has not got its number after that act (Lovdata's note under it says so when it has).

A paragraph that seems to name a private person gets no row (``held_back``; AGENTS.md, rule 3); the notes count them.

So "§ 4-5" in the recommendation on a change of opplæringslova is § 4-5 of that act. A section the paragraph only refers
to in passing, and the act did not change, gets no row.

A program made every tie and no person has checked them, so each row is ``suggested`` and ``unreviewed``. A section with no
row may still have decisions and preparatory works: before the first year read, in lower courts, in the proposition itself.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from kudos import people

from .. import citedin
from ..build import NOT_PROTECTED, Build
from ..tables import Column, Table
from .rundskrivcomments import fetched_on, records_sha256

RULINGS, RECOMMENDATIONS = "court_decisions", "storting_recommendations"
REUSE_BASIS = {RULINGS: NOT_PROTECTED, RECOMMENDATIONS: None}  # the court states no licence; Stortinget states NLOD
INPUTS = (RULINGS, RECOMMENDATIONS)
COVERS = "the records, in the file's order, without the time of the fetch"
RULING_START = "https://www.domstol.no/no/hoyesterett/avgjorelser/"
RECOMMENDATION_START = "https://www.stortinget.no/no/Saker-og-publikasjoner/Publikasjoner/Innstillinger/"
FIRST_RULING = "2021-11-01"
FEWEST = {RULINGS: 100, RECOMMENDATIONS: 100}
BASES = ("court_lists_it", "named_in_the_summary")

COURT_DECISION_SECTION = Table(
    name="court_decision_section", sources=(RULINGS,),
    description="A decision of Høyesterett from 1 November 2021 on that names a section, as the court itself presents it at domstol.no. No party, counsel or judge is in it.",
    key=("id",), indexes=(("section_id", "decided"), ("document_id",)),
    columns=(
        Column("id", nullable=False, description="{the decision's number}:{section id}"),
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("court", nullable=False), Column("number", nullable=False, description="the court's number, HR-2026-2500-A"),
        Column("kind", description="the court's word for the decision: Dom, Kjennelse, Beslutning"),
        Column("decided", nullable=False, description="the day of the decision"),
        Column("title", nullable=False, description="the court's own title"),
        Column("summary", description="the court's own summary, word for word; a paragraph that seems to hold a person's name, or that the reader does not know, is left out"),
        Column("paragraphs_left_out", "integer", nullable=False, description="how many paragraphs or lines were left out, for any reason; the page says it beside the summary. The line with the parties is no part of the summary and is not counted"),
        Column("key_paragraphs", description="the paragraphs of the decision the court names as the key ones (\"Nøkkelavsnitt\")"),
        Column("url", nullable=False, description="the court's page, with the link to the whole decision"),
        Column("link_basis", nullable=False, description="court_lists_it: the court lists the section under \"Rettsområde\"; named_in_the_summary: the title or the summary names it"),
        Column("cited_as", nullable=False, description="the citation as the court writes it"),
        Column("section_changed_since", description="the latest day the section was changed after the decision, from Lovdata's note; empty when it names none, and always for a regulation"),
        Column("link_class", nullable=False), Column("review_status", nullable=False),
    ))
PREPARATORY_REMARK = Table(
    name="preparatory_remark", sources=(RECOMMENDATIONS, "law_origin", "laws_pack"),
    description="A paragraph, word for word, of the recommendation of Stortinget's committee behind an act, that names a section the act made or changed.",
    key=("id",), indexes=(("section_id", "act_date"), ("document_id",)),
    columns=(
        Column("id", nullable=False, description="{publication id}:{place of the paragraph}:{section id}"),
        Column("section_id", nullable=False), Column("document_id", nullable=False),
        Column("act_id", nullable=False, description="the act the recommendation led to"), Column("act_date", nullable=False),
        Column("act_title", description="the act's title in Norsk Lovtidend"),
        Column("made_the_law", "boolean", nullable=False, description="whether the act is the law the section stands in, and not one that changed it"),
        Column("proposal", description="the proposition or proposal behind the act, as Lovdata's header writes it"),
        Column("recommendation", nullable=False, description="the recommendation, as Lovdata's header writes it"),
        Column("url", nullable=False, description="the recommendation's page at stortinget.no"),
        Column("place", "integer", nullable=False, description="the paragraph's place among those of the recommendation that name a section"),
        Column("heading", description="the headings the paragraph stands under"),
        Column("passage", nullable=False, description="the paragraph, word for word"),
        Column("link_class", nullable=False), Column("review_status", nullable=False),
    ))
SUGGESTED = {"link_class": "suggested", "review_status": "unreviewed"}


def read_lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]


# --- decisions --------------------------------------------------------------------------------------------------------


def _rulings(build: Build, linker: citedin.Linker) -> list[dict[str, Any]]:
    records = read_lines(build.input(RULINGS).path)
    linker.not_tied.clear()
    linker.refused.clear()
    rows, tied = [], set()
    for record in records:
        listed = [p for p in record["passages"] if p["heading"] == "area"]
        found: dict[str, dict[str, Any]] = {}
        for basis, passages in ((BASES[0], listed), (BASES[1], [p for p in record["passages"] if p["heading"] != "area"])):
            for tie in linker.tie(passages, record["published"]):
                found.setdefault(tie["section_id"], {**tie, "link_basis": basis})
        for section, tie in found.items():
            tied.add(record["id"])
            rows.append({
                "id": f"{record['number']}:{section}", "section_id": section, "document_id": tie["document_id"], "court": "Høyesterett", "number": record["number"],
                "kind": record["kind"], "decided": record["published"], "title": record["document_title"], "summary": "\n\n".join(record["summary"]) or None,
                "paragraphs_left_out": record["paragraphs_dropped"], "key_paragraphs": record["key_paragraphs"], "url": record["page_url"],
                "link_basis": tie["link_basis"], "cited_as": tie["cited_as"], "section_changed_since": tie["section_changed_since"], **SUGGESTED,
            })
    build.check("court decisions: the court's list was read", len(records) >= FEWEST[RULINGS], f"{len(records)} decisions; at least {FEWEST[RULINGS]}")
    build.check_none("court decisions: every decision is from the time when the court removes private names from all it publishes",
                     [r["id"] for r in records if r["published"] < FIRST_RULING])
    build.check_none("court decisions: every address is the court's own page", [r["id"] for r in rows if not r["url"].startswith(RULING_START)])
    build.check_none("court decisions: no line about parties, counsel or judges is in the text",
                     [r["id"] for r in rows if re.search(r"\(advokat|Dommere:|Dommarar:|statsadvokat [A-ZÆØÅ]", " ".join((r["title"], r["summary"] or "")))])
    build.notes["court_decisions"] = {
        "court": "Høyesterett", "from": FIRST_RULING, "decisions": len(records), "newest": max((r["published"] for r in records), default=None),
        "decisions_that_name_a_section": sum(bool(r["passages"]) for r in records), "decisions_tied": len(tied), "rows": len(rows), "sections": len({r["section_id"] for r in rows}),
        "by_basis": dict(sorted(Counter(r["link_basis"] for r in rows).items())), "places_not_tied": dict(sorted(linker.not_tied.items())),
        "what_is_not_here": "decisions before 1 November 2021; the courts of appeal, the district courts, Trygderetten and the boards; the decision's own text; parties, counsel and judges",
    }
    return rows


# --- recommendations --------------------------------------------------------------------------------------------------


def _after(note: str, act: str) -> str | None:
    """What a note says of the acts that came after this one; None when it does not name it."""
    _, year, month, day_number = re.split(r"[:-]", act, maxsplit=3)
    day, number = day_number.split("-")
    found = list(citedin._ACT.finditer(note))
    for n, m in enumerate(found):
        if (int(m[1]), citedin.MONTHS.get(m[2].lower()), m[3]) == (int(day), int(month), year) and re.search(rf"nr\.?\s*{int(number)}$", m[0]):
            return note[found[n + 1].start():] if n + 1 < len(found) else ""
    return None


class Acts:
    """Which sections each act made or changed, under the number they still have."""

    def __init__(self, build: Build):
        self.of: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # act -> document -> sections
        notes: dict[str, set[str]] = defaultdict(set)
        named: dict[str, set[str]] = defaultdict(set)
        for row in build.rows("section_change"):
            if row["section_id"]:
                notes[row["section_id"]].add(row["note"])
                if row["act_id"] and row["role"] != "commencement":
                    named[row["section_id"]].add(row["act_id"])
        for section in build.rows("section"):
            document, key = section["document_id"], section["id"]
            if not document.startswith("law:") or section.get("status") == "repealed":
                continue
            for act in named.get(key, ()):
                rest = [_after(note, act) for note in notes[key]]
                if not any(r is None or citedin.note_dates(r)[1] for r in rest):
                    self.of[act][document].add(key)
            if not any(citedin.note_dates(note)[1] for note in notes.get(key, ())):
                self.of[document][document].add(key)  # it has had its number since the law was made


def _ties(mentions: Iterable[Any], changed: Mapping[str, set[str]], numbers: Mapping[tuple[str, str], str]) -> set[str]:
    """The sections among those the act changed that one paragraph names."""
    out: set[str] = set()
    for mention in mentions:
        if not mention.numbers or not mention.readable:
            continue
        if mention.named:
            documents = [d for d in mention.documents if d in changed]
            if len(documents) != 1 or (len(mention.documents) > 1 and len(changed) > 1):
                continue
        else:
            documents = [d for d in changed if any((d, n) in numbers for n in mention.numbers)]
            if len(documents) != 1:
                continue
        out |= {numbers[documents[0], n] for n in mention.numbers if (documents[0], n) in numbers}
    return out


def held_back(passage: Mapping[str, Any], document: str = "") -> bool:
    """Whether a paragraph seems to name a private person, itself or in its heading. The connector says which name members of
    Stortinget only; a party in a case is held back whatever it says."""
    texts = (passage["text"], passage["heading"] or "")
    return any(map(people.parties, texts)) or (not passage.get("names_members_only") and any(people.names_a_person(t, document=document) for t in texts))


def _remarks(build: Build, linker: citedin.Linker) -> list[dict[str, Any]]:
    records = {(r["kind"], r["number"], r["session"]): r for r in read_lines(build.input(RECOMMENDATIONS).path)}
    acts, sources = Acts(build), linker.sources
    rows, used, wanted, held, without_a_tie = [], set(), set(), set(), 0
    for origin in build.rows("act_origin"):
        act = origin["act_id"]
        changed = acts.of.get(act)
        if not changed:
            continue
        numbers = {(d, re.sub(r"\s+", "", sources.sections[s]["number"]).lower()): s for d, found in changed.items() for s in found if sources.sections[s].get("number")}
        for named in origin["named"]:
            if named["part"] != "recommendation" or not (key := _key(named)):
                continue
            wanted.add(key)
            if (record := records.get(key)) is None:
                continue
            used.add(key)
            before = len(rows)
            for place, passage in enumerate(record["passages"], start=1):
                ties = _ties(sources.mentions(passage["text"]), changed, numbers)
                if ties and held_back(passage, people.document_of(record)):
                    held.add((record["publication_id"], place))
                    continue
                for section in sorted(ties):
                    document = sources.sections[section]["document_id"]
                    rows.append({
                        "id": f"{record['publication_id']}:{place}:{section}:{act}", "section_id": section, "document_id": document, "act_id": act, "act_date": act[4:14],
                        "act_title": origin["title"], "made_the_law": act == document, "proposal": origin["proposal"], "recommendation": named["text"], "url": record["page_url"],
                        "place": place, "heading": passage["heading"], "passage": passage["text"], **SUGGESTED,
                    })
            without_a_tie += len(rows) == before
    build.check("preparatory works: the recommendations were read", len(records) >= FEWEST[RECOMMENDATIONS], f"{len(records)} recommendations; at least {FEWEST[RECOMMENDATIONS]}")
    build.check_none("preparatory works: every address is the recommendation's page at Stortinget", [r["id"] for r in rows if not r["url"].startswith(RECOMMENDATION_START)])
    build.check_none("preparatory works: every paragraph names a section", [r["id"] for r in rows if "§" not in r["passage"]])
    sessions = sorted(r["session"] for r in records.values())
    build.notes["preparatory_works"] = {
        "recommendations_read": len(records), "sessions": [sessions[0], sessions[-1]] if sessions else None, "recommendations_behind_a_change_or_a_law": len(wanted),
        "of_them_read": len(used), "of_them_with_no_paragraph_tied": without_a_tie, "paragraphs_held_back_for_a_name": len(held), "rows": len(rows), "sections": len({r["section_id"] for r in rows}),
        "documents": len({r["document_id"] for r in rows}),
        "what_is_not_here": "the proposition's own remarks to each section, NOUs and consultations; laws from before 2001; regulations, whose changes are not read; paragraphs that name no section",
    }
    return rows


_RECOMMENDATION = re.compile(r"(\d+)")


def _key(named: Mapping[str, Any]) -> tuple[str, int, str] | None:
    number = _RECOMMENDATION.search(re.sub(r"\(.*$", "", named["text"]))
    return (named["kind"], int(number[1]), named["session"]) if number and named["session"] else None


def run(build: Build, options: Mapping[str, Any]) -> None:
    given = {i.name for i in build.inputs}
    linker = citedin.Linker(build.rows("document"), build.rows("section"), build.rows("section_change"))
    for name, table, read in ((RULINGS, COURT_DECISION_SECTION, _rulings), (RECOMMENDATIONS, PREPARATORY_REMARK, _remarks)):
        if name not in given:
            continue
        rows = read(build, linker)
        build.add(table, rows)
        build.check_none(f"{table.name}: no row is there twice", [k for k, n in Counter(r["id"] for r in rows).items() if n > 1])
        build.check_none(f"{table.name}: every tie says that a program made it and nobody has reviewed it",
                         [r["id"] for r in rows if (r["link_class"], r["review_status"]) != ("suggested", "unreviewed")])


__all__ = ["COURT_DECISION_SECTION", "INPUTS", "PREPARATORY_REMARK", "fetched_on", "records_sha256", "run"]
