"""Sections in current law that cite a provision that is gone: candidates nobody has reviewed (issue #554).

Lovdata links almost every citation in its packs to the law, regulation or section it names. This step follows each link
that stands in the text of a section, and gives one row for each section and each provision it cites that is not there.

**The kinds.**

- ``section_repealed``, ``chapter_repealed``: the cited section or chapter stands in the pack with "(Opphevet)" for its text;
- ``document_repealed``: the cited law or regulation is not in the packs, and an act in Norsk Lovtidend says that it repeals it;
- ``document_not_in_packs``: it is not in the packs, and no such sentence was found. It is **not** called repealed (AGENTS.md
  rule 5): it can be a local regulation, an amending act, or an act repealed before 2001, when Lovtidend's packs begin;
- ``section_not_found``: the cited law or regulation is in the packs and has no section with that number. Only read for laws
  that cite: in regulations most of these were group headings of the tax regulation and not faults (issue #554);
- ``ledd_not_found``: the cited section has fewer ledd than the number cited.

**A row is a candidate and not a fault.** Repeal clauses, transitional rules and expired temporary acts cite old law on
purpose, and the link can be wrong where the law is right. What the words themselves show is in ``set_aside``, so that such
a row is kept apart and not lost:

- ``old_law_on_purpose``: the words around the citation, or the heading of the section, are those of a transitional rule, a
  repeal or an amendment;
- ``name_only``: the law is cited by a name without number or date ("arkivlova"), which fits the act in force today as well;
- ``decision``: the document is a delegation, an instruction or a decision on commencement, and is read as it stood.

A row with no ``set_aside`` is still only a candidate. A first reading by one AI session on 23 December 2026 judged 92 of 177
such rows in laws, and 88 of 110 drawn at random in regulations, to be likely faults. No lawyer has read any.

**Evidence.** A row is called repealed only when it carries the words that say so: the note Lovdata writes under the section,
or its heading, or the sentence in Norsk Lovtidend. A hard check holds it.

**Anyone can check a row, with proof** (issue #559). A report from the portal is a claim. When its source has been opened and
says what the report says, a line is written by hand in ``core/publish/checks/outdated_references.jsonl`` (``--reference-checks``)
and the row shows the answer and the source. Two checks that disagree are both kept. A checked row is still ``unreviewed``:
who sent the report is not known, and no lawyer has read it.

**The random sample.** People report the rows that look wrong, so the reports cannot say how often the check is right. The
rows with ``in_sample`` can: they are the ``SAMPLE`` rows with the lowest id among those not set aside, and an id is a checksum of
what the row is about, so the draw has nothing to do with what the row says. A share is given only when all of them are read.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from lxml import html as lxml_html

from law_graph_agent.kept import Kept

from ..address import REPOSITORY
from ..build import Build
from ..tables import Column, Table
from .euacts import _members
from .origin import COVERS, _lines, records_sha256  # noqa: F401  (the checksum of a Lovtidend file: without the night it was fetched)

METHOD, METHOD_VERSION = "link_to_a_provision_that_is_gone", 1
INPUT = "repeals"
PACKS = ("laws_pack", "regulations_pack")
# The two packs of 23 December 2026 have 127,743 such links in the text in force, and Lovtidend 5,789 repeals of whole acts.
FEWEST_LINKS = 100_000
FEWEST_REPEALS = 5_000
CHECKS = "reference_checks"  # the input with the rows somebody has checked against a source
ANSWERS = ("outdated", "right", "unsure")
SAMPLE = 100

REPEALED = ("section_repealed", "chapter_repealed", "document_repealed")
KINDS = (*REPEALED, "document_not_in_packs", "section_not_found", "ledd_not_found")
SET_ASIDE = ("old_law_on_purpose", "name_only", "decision")

OUTDATED_REFERENCE = Table(
    name="outdated_reference", sources=(*PACKS, INPUT),
    description="A section that cites a provision that is gone from current law. A candidate made by a program, not reviewed by anyone: many cite old law on purpose.",
    key=("id",), indexes=(("section_id",), ("document_id", "id"), ("cited_document_id",)),
    columns=(
        Column("id", nullable=False), Column("document_id", nullable=False, description="the document that cites"),
        Column("section_id", nullable=False, description="the section that cites"),
        Column("kind", nullable=False, description=", ".join(KINDS)),
        Column("cited_document_id", nullable=False, description="law:… or forskrift:…; a document of this build only when it is in the packs"),
        Column("cited_section_id", description="the cited section when it is in the build, as a repealed one is"),
        Column("cited_paths", "json", nullable=False, description="the addresses in Lovdata's links, for example lov/2005-06-17-62/§15-12/ledd/2"),
        Column("citation", nullable=False, description="the words of the first link"),
        Column("words", nullable=False, description="the text the first link stands in, up to 250 characters on each side"),
        Column("links", "integer", nullable=False, description="how many links in the section go to it"),
        Column("evidence", "json", description="what says that it is repealed: {from: note_under_the_section, heading or lovtidend, words, act_id, act_title, date_in_force_raw, "
                                               "how}; the last four only from lovtidend. Null when nothing does, and the kind then does not say repealed"),
        Column("lovdata_footnotes", "json", nullable=False, description="footnotes in the same section where Lovdata's editors say that something is a slip (\"Inkurie\"), repealed or to be read as another provision; "
                                                                        "they can be about another citation in the section"),
        Column("set_aside", description="why the row is kept apart: " + ", ".join(SET_ASIDE) + "; null when nothing in the words says so, which does not make it a fault"),
        Column("mentions_kommune", "boolean", nullable=False, description="the section that cites, or the title of its document, has the word kommune or fylkeskommune in some form (kommunal, vertskommune); kommunikasjon and a ministry's name do not count"),
        Column("in_sample", "boolean", nullable=False, description=f"one of the {SAMPLE} rows drawn at random among those not set aside; only from these can a share be given, when all are read"),
        Column("method", nullable=False), Column("method_version", "integer", nullable=False),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))

OUTDATED_REFERENCE_CHECK = Table(
    name="outdated_reference_check", sources=(CHECKS,),
    description="What a check of one row of outdated_reference against a source came to. Two that disagree are both kept. It is not a lawyer's review.",
    key=("id",), indexes=(("reference_id",),),
    columns=(
        Column("id", nullable=False), Column("reference_id", nullable=False, description="the row of outdated_reference"),
        Column("answer", nullable=False, description="outdated: the reference should be changed; right: it is right as it stands; unsure: the source does not settle it"),
        Column("source", nullable=False, description="the address of the source that was opened"), Column("source_says", nullable=False, description="what the source says, and where in it"),
        Column("report", nullable=False, description="the issue with the report"), Column("checked_on", nullable=False, description="the day the source was opened and compared with the report"),
    ))

TABLES = (OUTDATED_REFERENCE, OUTDATED_REFERENCE_CHECK)
_REPORT = re.compile(re.escape(REPOSITORY) + r"/issues/\d+")
_CHECK_FIELDS = {"reference_id", "section_id", "cited_document_id", "answer", "source", "source_says", "report", "checked_on"}

# What stands in these is not the text in force: notes, footnotes, the text of an amendment, text for later, a consolidation's own words.
_NOT_THE_TEXT = {"changesToParent", "footnotes", "footnote", "document-change", "change", "futureLegalArticle", "consolidationElement"}
_BLOCKS = {"article", "li", "td", "p", "h2", "h3", "h4"}
_LINK = re.compile(r"^(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?:/(?P<rest>.*))?$")
_REPEALED_TEXT = re.compile(r"^\W*\(?\s*(?:opphevet|oppheva|opph\.)", re.IGNORECASE)
_REPEALED_HEADING = re.compile(r"\((?:opphevet|oppheva)\)\s*$", re.IGNORECASE)
_STEPS = re.compile(r"/(?:ledd|bokstav|nummer|punktum|setning|nr)\b")
_EDITORS_NOTE = re.compile(r"inkurie|pphev|\bn[oå]\s+(?:lov|§)", re.IGNORECASE)
_OLD_LAW = re.compile(
    r"pphev|pphør|\blød\b|lydde|lydd\b|\blyde\b|inntil|tidligere|tidlegare|gjaldt|overgang|før ikraft|trer i kraft|trår i kraft|tek til å gjelde|trådte i kraft|settes i kraft|"
    r"vert sett i kraft|ikrafttre|iverksett|i stedet for|erstatte|avløs|endring(?:er)? (?:i|av)|endret ved|fortsatt gjeld|gjelder fortsatt|gjelder fremdeles|som var gitt|"
    r"\b(?:dømt|dom|straffet) .{0,40}etter|eldre|gamle|før \d|før lov|vedtatt før|gitt før", re.IGNORECASE)
_OLD_LAW_HEADING = re.compile(r"ikraft|iverksett|overgang|opphev|endring i andre|endringer i|sluttføresegn|gjennomføring av lov|i kraft", re.IGNORECASE)
_DECISIONS_LIE_IN = ("del", "ins", "stv")  # the folders of the regulations pack for delegations, instructions and decisions of Stortinget
_DECISION = re.compile(r"^(?:delegering|ikraft|iverkset|endring|oppheving|fastsett|overføring)", re.IGNORECASE)
# A chapter is "kap." or "kapittel", also inside "delkapittel". "kap" inside "ekteskap" or "selskap", and "kapital", are other words (issue #988).
_NUMBER_NEAR = re.compile(r"§|\d{4}|\bkap(?!ital|asit)|kapit(?:tel|l)", re.IGNORECASE)


def _classes(element: Any) -> set[str]:
    return set((element.get("class") or "").split())


def _text(element: Any) -> str:
    return " ".join(element.text_content().split())


def _without_marks(element: Any) -> str:
    """The words without the numbers of footnotes: "§§ 13-2 og 13-7" with a mark for note 1 is not "13-71"."""
    return " ".join("".join(element.xpath(".//text()[not(ancestor::sup[contains(@class, 'footnotereference')])]")).split())


def _norm(part: str) -> str:
    return re.sub(r"[\s.]+", "", part).lower()


def _that_says_so(note: str) -> str:
    """The end of a note from the words on repeal, with a little before them; empty when it has none ("Endret ved lover …")."""
    at = note.lower().rfind("oppheve")
    return note[max(0, at - 60 if len(note) > 400 else 0):][:400] if at >= 0 else ""


def document_of(href: str) -> tuple[str, str] | None:
    """(document id, what stands after it) for a link to a law or a regulation."""
    found = _LINK.match(href)
    if not found:
        return None
    if found["kind"] == "lov":
        return f"law:{found['date']}-{int(found['number'] or 0)}", found["rest"] or ""
    return f"forskrift:{found['date']}" + (f"-{found['number']}" if found["number"] else ""), found["rest"] or ""


def read_file(item: tuple[str, str]) -> dict[str, Any] | None:
    """What one file holds: its sections and chapters by their place in the document, and the links in its text in force."""
    name, markup = item
    root = lxml_html.document_fromstring(markup.encode("utf-8"), parser=lxml_html.HTMLParser(encoding="utf-8"))
    main = root.find(".//main")
    field = {dd.get("class"): _text(dd) for dd in root.iter("dd") if dd.get("class") in ("refid", "title")}
    of = document_of(field.get("refid") or "")
    if main is None or of is None:
        return None
    document = of[0]
    units, links = [], []
    notes = {a.get("data-unique-footnote-counter"): _text(a) for a in main.iter("article") if "footnote" in _classes(a)}
    for element in main.iter("article", "section"):
        classes = _classes(element)
        if element.tag == "article" and not classes & {"legalArticle", "futureLegalArticle"}:
            continue
        heading = next((x for x in element if x.tag in ("h1", "h2", "h3", "h4", "h5", "h6", "div")), None)
        title = "".join(x.text_content() for x in heading if "legalArticleTitle" in _classes(x)).strip() if heading is not None else ""
        body = " ".join(_text(x) for x in element if x is not heading and not _classes(x) & _NOT_THE_TEXT) if element.tag == "article" else ""
        head = _text(heading) if heading is not None else ""
        repealed = bool(_REPEALED_TEXT.match(title) or (body and len(body) < 200 and _REPEALED_TEXT.match(body))) if element.tag == "article" else bool(_REPEALED_HEADING.search(head))
        path = (element.get("data-lovdata-url") or "").rpartition(field["refid"] + "/")[2]
        units.append({
            "path": _norm(path) if element.tag == "article" else _norm(element.get("data-name") or ""), "chapter": element.tag == "section", "anchor": element.get("id"),
            "repealed": repealed, "ledd": sum(bool(_classes(x) & {"legalP", "numberedLegalP"}) for x in element), "head": head[:200],
            "note": _that_says_so(" ".join(_text(x) for x in element if "changesToParent" in _classes(x))) if repealed else "", "said": f"{head} {body}".strip()[:200] if repealed else "",
            "footnotes": sorted({notes[k] for s in element.iter("sup") if (k := s.get("data-unique-footnote-counter")) in notes and _EDITORS_NOTE.search(notes[k])}) if element.tag == "article" else [],
        })
    for link in main.iter("a"):
        href = link.get("href") or ""
        if not _LINK.match(href):
            continue
        block = article = None
        for parent in link.iterancestors():
            if parent is main or _classes(parent) & _NOT_THE_TEXT:
                break
            if block is None and parent.tag in _BLOCKS:
                block = parent
            if article is None and "legalArticle" in _classes(parent):
                article = parent
        else:
            parent = None
        if parent is not main:
            continue
        around, cited = _without_marks(block if block is not None else link.getparent()), _without_marks(link)
        at = max(0, around.find(cited))
        links.append([href, article.get("id") if article is not None else None, cited, around[max(0, at - 250): at + 250], around[max(0, at - 70): at + len(cited) + 25]])
    return {"document": document, "file": name, "title": field.get("title") or "", "units": units, "links": links}


class Law:
    """Every document of the packs, by what a link can go to."""

    def __init__(self, files: Iterable[Mapping[str, Any]]) -> None:
        self.sections: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
        self.chapters: dict[str, dict[str, list[Mapping[str, Any]]]] = {}
        for file in files:
            sections, chapters = self.sections.setdefault(file["document"], {}), self.chapters.setdefault(file["document"], {})
            for unit in file["units"]:
                if unit["path"]:
                    (chapters if unit["chapter"] else sections).setdefault(unit["path"], []).append(unit)

    def follow(self, document: str, rest: str, from_law: bool) -> tuple[str, str, Mapping[str, Any] | None] | None:
        """(kind, what is cited, its unit) when the link goes to something that is gone; None when it is there, or is not read."""
        if document not in self.sections:
            return "document_not_in_packs", "", None
        part = _STEPS.split(rest)[0]
        if part.startswith("kap"):
            units = self.chapters[document].get(_norm(part))
            return ("chapter_repealed", part, units[0]) if units and all(u["repealed"] for u in units) else None
        if not part.startswith("§") or not self.sections[document]:
            return None
        units = self.sections[document].get(_norm(part))
        if not units:
            return ("section_not_found", part, None) if from_law else None
        if all(u["repealed"] for u in units):
            return "section_repealed", part, units[0]
        ledd = re.search(r"/ledd/(\d+)", rest)
        if ledd and all(0 < u["ledd"] < int(ledd[1]) for u in units):
            return "ledd_not_found", part, units[0]
        return None


def set_aside(kind: str, words: str, near: str, heading: str, title: str, file: str) -> str | None:
    if file.split("/")[0] in _DECISIONS_LIE_IN or _DECISION.match(title):
        return "decision"
    if _OLD_LAW.search(words) or _OLD_LAW_HEADING.search(heading):
        return "old_law_on_purpose"
    if kind.startswith("document") and not _NUMBER_NEAR.search(near):
        return "name_only"
    return None


def strength(repeal: Mapping[str, Any]) -> tuple[bool, bool, str]:
    """Which of several acts that repeal one document is told of: Lovdata's own marking before the words, a law before a regulation when it is a law that goes, and then the newest."""
    return repeal["how"] == "marking", repeal["act"].split(":")[0] == repeal["document"].split(":")[0], repeal["act"].split(":")[1]


def find(files: list[Mapping[str, Any]], repeals: Iterable[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], Counter[str]]:
    """The rows, and a count of the links read and of those left out."""
    law, said, count = Law(files), defaultdict(list), Counter()
    for repeal in repeals:
        said[repeal["document"]].append(repeal)
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}
    for file in files:
        units = {u["anchor"]: u for u in file["units"] if not u["chapter"] and u["anchor"]}
        for href, anchor, cited, words, near in file["links"]:
            count["links"] += 1
            document, rest = document_of(href)  # type: ignore[misc]  # read_file kept only links it can read
            gone = law.follow(document, rest, file["document"].startswith("law:"))
            if gone is None:
                continue
            here = units.get(anchor)
            if here is None or here["repealed"]:
                count["gone_but_cited_outside_a_section_in_force"] += 1
                continue
            kind, part, unit = gone
            lov_id = file["document"].split(":", 1)[1]
            key = (f"section:{lov_id}:{anchor}", document, _norm(part))
            if key in rows:
                row = rows[key]
                row["links"] += 1
                if href not in row["cited_paths"]:
                    row["cited_paths"].append(href)
                continue
            evidence = None
            if kind == "document_not_in_packs" and said.get(document):
                kind = "document_repealed"
                best = max(said[document], key=strength)
                evidence = {"from": "lovtidend", "words": best["words"], "act_id": best["act"], "act_title": best["act_title"], "date_in_force_raw": best["date_in_force_raw"], "how": best["how"]}
            elif kind in REPEALED and unit:
                evidence = {"from": "note_under_the_section", "words": unit["note"]} if unit["note"] else {"from": "heading", "words": unit["said"]}
            rows[key] = {
                "id": "outdated:" + hashlib.sha256("\n".join(key).encode()).hexdigest()[:20], "document_id": file["document"], "section_id": key[0], "kind": kind,
                "cited_document_id": document, "cited_section_id": f"section:{document.split(':', 1)[1]}:{unit['anchor']}" if unit and not unit["chapter"] else None,
                "cited_paths": [href], "citation": cited, "words": words, "links": 1, "evidence": evidence, "lovdata_footnotes": here["footnotes"],
                "set_aside": set_aside(kind, words, near, here["head"], file["title"], file["file"]),
                "method": METHOD, "method_version": METHOD_VERSION, "review_status": "unreviewed",
            }
    return list(rows.values()), count


# "Kommunal- og moderniseringsdepartementet" is a ministry and no kommune; "kommunikasjon" and "kommunisere" are other words.
_MINISTRY = re.compile(r"kommunal(?:- og [\w -]{0,40}?)?departement", re.I)
_KOMMUNE = re.compile(r"kommun(?!ika|is)", re.I)


def mentions_kommune(text: str) -> bool:
    return bool(_KOMMUNE.search(_MINISTRY.sub(" ", text)))


def _faults(check: Mapping[str, Any], row: Mapping[str, Any] | None) -> list[str]:
    """What is wrong with a line somebody wrote. A line about a row that is gone is right: the law may have been put in order."""
    if set(check) != _CHECK_FIELDS or not all(isinstance(v, str) and v.strip() for v in check.values()):
        return ["the fields are not " + ", ".join(sorted(_CHECK_FIELDS)) + ", each with text"]
    return [words for words, wrong in (
        ("answer is not one of " + ", ".join(ANSWERS), check["answer"] not in ANSWERS), ("source is not an https address", not re.match(r"https://[^\s/]+\.[^\s/]+/\S", check["source"])),
        ("report is not an issue of this repository", not _REPORT.fullmatch(check["report"])), ("checked_on is not a day", not re.fullmatch(r"\d{4}-\d{2}-\d{2}", check["checked_on"])),
        ("the row is about another reference", row is not None and (row["section_id"], row["cited_document_id"]) != (check["section_id"], check["cited_document_id"]))) if wrong]


def _add_checks(build: Build, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The table of checks, when the build is given any file of them, and what the build says of it."""
    if CHECKS not in {i.name for i in build.inputs}:
        return {"checked": 0}
    checks, by_id = _lines(Path(build.input(CHECKS).path)), {r["id"]: r for r in rows}
    build.check_none("outdated references: every check names its row, its answer, its source and its report",
                     [f"line {n}: {fault}" for n, check in enumerate(checks, 1) for fault in _faults(check, by_id.get(check.get("reference_id")))])
    kept = [c for c in checks if c.get("reference_id") in by_id]
    build.add(OUTDATED_REFERENCE_CHECK, [
        {"id": "check:" + hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:20], **{k: c.get(k) for k in ("reference_id", "answer", "source", "source_says", "report", "checked_on")}} for c in kept])
    return {"checked": len({c["reference_id"] for c in kept}), "checks_of_rows_that_are_gone": len(checks) - len(kept)}


def run(build: Build, options: Mapping[str, Any]) -> None:
    path = Path(build.input(INPUT).path)
    manifest_path = path.parent / "repeals.manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
    repeals = _lines(path)
    documents, sections = {r["id"]: r for r in build.rows("document")}, {r["id"]: r for r in build.rows("section")}
    files, unread = [], 0
    for name in PACKS:
        for found in Kept.from_environment(f"outdated-references-{name.replace('_', '-')}", [Path(__file__)]).each_on_all_cores(_members(Path(build.input(name).path)), read_file):
            if found is None:
                unread += 1
            # Two files can give one document (the Constitution in bokmål and nynorsk). The one the graph was made from is read.
            elif documents.get(found["document"], {}).get("source_path") in (None, found["file"]):
                files.append(found)
    rows, count = find(files, repeals)
    kept = [r for r in rows if r["section_id"] in sections]
    for row in kept:
        if row["cited_section_id"] not in sections:
            row["cited_section_id"] = None
        said = f"{documents[row['document_id']].get('title')} {sections[row['section_id']].get('title')} {sections[row['section_id']].get('text')} {row['words']}"
        row["mentions_kommune"] = mentions_kommune(said)
    drawn = {r["id"] for r in sorted((r for r in kept if not r["set_aside"]), key=lambda r: r["id"])[:SAMPLE]}
    for row in kept:
        row["in_sample"] = row["id"] in drawn
    build.add(OUTDATED_REFERENCE, kept)
    newest = max((r["act"].split(":")[1][:10] for r in repeals), default=None)
    if newest:
        build.state(INPUT, as_of=newest)

    build.check("outdated references: the connector's run passed its own checks", manifest.get("ok") is True, "ok is " + repr(manifest.get("ok")))
    build.check("outdated references: Lovtidend's packs were read whole", len(repeals) >= options.get("fewest_repeals", FEWEST_REPEALS), f"{len(repeals)} repeals; at least {options.get('fewest_repeals', FEWEST_REPEALS)}")
    build.check("outdated references: the links of both packs were read", count["links"] >= options.get("fewest_links", FEWEST_LINKS), f"{count['links']} links; at least {options.get('fewest_links', FEWEST_LINKS)}")
    build.check_none("outdated references: every row called repealed has the words that say so", [r["id"] for r in kept if r["kind"] in REPEALED and not says_repealed(r["evidence"])])
    build.check_none("outdated references: a row without such words is not called repealed", [r["id"] for r in kept if r["kind"] not in KINDS or (r["kind"] not in REPEALED and r["evidence"])])
    build.check_none("outdated references: no document called gone is in the build", [r["id"] for r in kept if r["kind"].startswith("document") and r["cited_document_id"] in documents])
    build.check_none("outdated references: every row is unreviewed", [r["id"] for r in kept if r["review_status"] != "unreviewed"])
    left = [r for r in kept if not r["set_aside"]]
    build.notes["outdated_references"] = {
        "is": "candidates found by a program; nobody has reviewed them, and how many are faults is not measured. The count of rows is never a count of faults",
        "links_read": count["links"], "rows": len(kept), "set_aside": dict(sorted(Counter(r["set_aside"] for r in kept if r["set_aside"]).items())),
        "not_set_aside": {kind: dict(sorted(Counter(r["kind"] for r in left if r["document_id"].startswith(prefix)).items())) for kind, prefix in (("laws", "law:"), ("regulations", "forskrift:"))},
        "links_to_something_gone_outside_a_section_in_force": count["gone_but_cited_outside_a_section_in_force"], "rows_whose_section_is_not_in_the_build": len(rows) - len(kept),
        "files_not_read": unread, "method": METHOD, "method_version": METHOD_VERSION, "reviewed": 0, "in_sample": len(drawn), **_add_checks(build, kept),
    }


def says_repealed(evidence: Mapping[str, Any] | None) -> bool:
    return bool(evidence and evidence["words"] and re.search(r"opph", evidence["words"], re.IGNORECASE))
