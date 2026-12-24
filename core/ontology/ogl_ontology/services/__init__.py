"""Proposed service types: what a kommune or fylkeskommune gives people, each tied to its sections of law (issue #94).

Language models wrote the list, from the queue the two readers in ``ogl_ontology.duties`` give. Each entry has a name, who
receives the service, the sections it rests on and what each section does, and KOSTRA function codes. It
says which model wrote it and on which day (``generated_by``, ``written_on``). The entries are lines of kind ``service_type``
in a file of model drafts (issue #495). No file is read by default: ``read_drafts`` reads the one it is given, and both the
command here and the build are given it with ``--model-drafts``.

**Why each service rests on its sections** (issue #455) is a text of its own in the same file: a line of kind ``reasoning`` with the id
``reasoning-x`` for ``service_type:x``, made of short claims that each cite the sections they rest on. What is open is a claim put as a
question. Why several rules stand as one service is said of the project and not of the law, so it stands in ``grouping`` on the entry, with
a model and a day of its own. The build lets such a text in only through the citation gate (``ogl_publish.modeltext``); here it goes on the review sheet.

**Every entry is a proposal.** The owner said: the builder drafts and proposes with a rationale. The owner
also said that the field is not theirs to judge and that the release will have a screen for the review. So an
entry is ``unreviewed`` until a person who knows the field, named by the owner, has decided on it and the
decision stands in ``data/service_type_reviews.json`` with who decided. A role is enough there; the file is
public, and a reviewer's name is written only when that person has agreed. No AI session adds a decision. Nothing here is a link a source states, and no entry may be shown as a fact before it is accepted.

What this module adds to the drafts is a check against the law graph, worked out and never typed:
does each section exist and is it in force, and does the duty reader or the rights reader mark it. A basis is a section
of a law (``LOV-…``) or, where the kommune's task stands there, of a central regulation (``FOR-…``).

**What the project makes of each service a kommune has registered in Felles datakatalog** (issue #191) is a line of kind
``service_type_catalogue_service``: the service types it belongs to, or the reason it has none. **What each service type is** (issue
#450) is a line of kind ``service_type_description``: which sentences of the law, of a central regulation or, where the law no more than
names the service, of a public body's page (issue #454) say it, or the id of a text a model wrote. The sentences are the source's own; a
model picked them. Both are choices a model made, so they come the same way as the entries (issue #527). The texts a model wrote stand in
``data/service_type_model_drafts.jsonl``, which nothing here reads. The build looks every quote up in its own law text
(``ogl_publish.steps.services``); here only the rules of the lines are held.

Which service types the rules in a chapter, or in a whole regulation, are about is a model's draft and is not read here: it comes
to the build with ``--model-drafts`` (``core/publish/drafts/section_service_ties.jsonl``, read by ``ogl_publish.steps.services``).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from importlib import resources
from pathlib import Path
from typing import Any

from ..duties.regulations import regulation_texts
from ..duties import candidate
from ..duties.rights import rights
from ..groups import load_service_areas
from ..ids.legal import law_graph_id

RECORD_TYPE = "service_type"   # also the kind of a line in the file of drafts
LINE_ID = "service-type-"
REASONING_ID = "reasoning-"
DESCRIPTION_KIND, QUOTES_ID = "service_type_description", "quotes-"
LINK_KIND = "service_type_catalogue_service"
LEVELS = ("kommune", "fylkeskommune", "kommune og fylkeskommune")
# What a cited section does for the service.
ROLES = ("right", "duty", "responsibility", "procedure", "may", "purpose")
DECISIONS = ("accepted", "rejected")
# As Lovdata writes it: a law without a number is LOV-1967-02-10. The node id is made by ``law_graph_id``, never here.
_REF_RE = re.compile(r"^(LOV|FOR)-(\d{4}-\d{2}-\d{2}(?:-\d+)?) § (.+)$")
_KIND = {"LOV": "lov", "FOR": "forskrift"}
LEFT_OUT_REASONS = ("internal", "technical", "no_section_found")
_ID_RE = re.compile(r"^service_type:[a-z0-9]+(?:-[a-z0-9]+)*$")
_FUNCTION_RE = re.compile(r"^\d{3}$")


def _data(name: str) -> Any:
    with resources.files(__package__).joinpath("data", name).open(encoding="utf-8") as handle:
        return json.load(handle)


def read_drafts(path: str | Path) -> dict[str, Any]:
    """The service types among the drafts in ``path``, a file of texts models wrote, one JSON object per line, with what stands beside them. Other kinds are left alone."""
    lines = [json.loads(line) for line in Path(path).read_text("utf-8").splitlines() if line.strip()]
    lines = [line for line in lines if isinstance(line, dict)]
    return {"service_types": [entry_of(line) for line in lines if line.get("kind") == RECORD_TYPE],
            "reasoning": {"service_type:" + line["id"].removeprefix(REASONING_ID): line for line in lines
                          if line.get("kind") == "reasoning" and str(line.get("id")).startswith(REASONING_ID)},
            "descriptions": _once_and_marked(described(line) for line in lines if line.get("kind") == DESCRIPTION_KIND),
            "services": _once_and_marked(linked(line) for line in lines if line.get("kind") == LINK_KIND)}


def described(line: Mapping[str, Any]) -> tuple[str, dict[str, Any], Mapping[str, Any]]:
    """The service type a line describes, the description, and the line with its marks."""
    return "service_type:" + str(line.get("id")).removeprefix(QUOTES_ID), line.get("description") or {}, line


def linked(line: Mapping[str, Any]) -> tuple[str, dict[str, Any], Mapping[str, Any]]:
    """The registered service a line is about, what it is read as, and the line with its marks."""
    return str(line.get("catalogue_service")), {k: line[k] for k in ("title_as_read", "service_types", "left_out") if k in line}, line


def _once_and_marked(rows: Iterable[tuple[str, dict[str, Any], Mapping[str, Any]]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for name, entry, line in rows:
        _check_marks(name, line)
        if name in out:
            raise ValueError(f"{name}: there twice among the drafts")
        out[name] = entry
    return out


def entry_of(line: Mapping[str, Any]) -> dict[str, Any]:
    """A line of the drafts as an entry of the list: the line ``service-type-x`` is about the service type ``service_type:x``."""
    return {**line, "id": "service_type:" + str(line.get("id")).removeprefix(LINE_ID)}


def load_reviews() -> dict[str, Any]:
    return _data("service_type_reviews.json")


def check_catalogue_links(draft: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` unless every service is tied to known service types, once each, or left out for a known reason, never both."""
    known = {entry["id"] for entry in draft["service_types"]}
    for name, entry in draft["services"].items():
        types, reason = entry.get("service_types"), entry.get("left_out")
        if (types is None) == (reason is None):
            raise ValueError(f"{name}: a service has either service types or a reason it is left out")
        if types is not None and (not types or len(set(types)) != len(types) or not set(types) <= known):
            raise ValueError(f"{name}: {types} are not known service types, each once")
        if reason is not None and reason not in LEFT_OUT_REASONS:
            raise ValueError(f"{name}: unknown reason {reason}")


def check_descriptions(draft: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` unless every service type has one description with its source: sections quoted, or the draft a model wrote."""
    entries, known = draft["descriptions"], {entry["id"] for entry in draft["service_types"]}
    if set(entries) != known:
        raise ValueError(f"service types and descriptions differ: {sorted(set(entries) ^ known)}")
    for name, entry in entries.items():
        _check_description(name, entry)


def _check_description(name: str, entry: Mapping[str, Any]) -> None:
    source = entry.get("source_type")
    if source == "law":
        if set(entry) != {"source_type", "passages"} or not entry["passages"]:
            raise ValueError(f"{name}: a description from the law is passages and nothing else")
        for passage in entry["passages"]:
            if not _REF_RE.match(passage.get("ref") or "") or not passage.get("quotes") or not all(q.strip() for q in passage["quotes"]):
                raise ValueError(f"{name}: a passage names its section and quotes it")
    elif source == "public_body":
        _check_public_body(name, entry)
    elif source == "model":
        if entry != {"source_type": "model", "draft": "description-" + name.removeprefix("service_type:")}:
            raise ValueError(f"{name}: a text a model wrote is named here and stands in service_type_model_drafts.jsonl, which only --model-drafts reads")
    else:
        raise ValueError(f"{name}: unknown source_type {source}")


def _check_public_body(name: str, entry: Mapping[str, Any]) -> None:
    """Pages with their quotes, what is shown when they cannot be, and whether the model's text stands under them as well (issue #454)."""
    below = entry.get("below", False)
    if set(entry) - {"below"} != {"source_type", "passages", "otherwise"} or not entry["passages"] or below not in (True, False):
        raise ValueError(f"{name}: a description from a public body is passages, what is shown otherwise, and nothing else")
    for passage in entry["passages"]:
        if set(passage) != {"page", "quotes"} or not str(passage["page"]).startswith("https://") or not passage["quotes"] or not all(q.strip() for q in passage["quotes"]):
            raise ValueError(f"{name}: a passage from a public body names its page and quotes it")
    if entry["otherwise"].get("source_type") not in (("model",) if below else ("model", "law")):
        raise ValueError(f"{name}: what is shown otherwise is from the law or a model, and what stands below is a model's")
    _check_description(name, entry["otherwise"])


def basis_document(ref: str) -> tuple[str, str]:
    """The node id of the document a basis names, and the section's number as written."""
    kind, number, section = _REF_RE.match(ref).groups()
    return law_graph_id(number, _KIND[kind]), section


def _check_marks(name: str, text: Mapping[str, Any]) -> None:
    """What a model wrote says which model, which version and which day, and that nobody has reviewed it."""
    made = text.get("generated_by")
    if not isinstance(made, Mapping) or not str(made.get("model") or "").strip() or not str(made.get("version") or "").strip() or text.get("review_status") != "unreviewed":
        raise ValueError(f"{name}: what a model wrote says which model and version, and is unreviewed")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(text.get("written_on"))):
        raise ValueError(f"{name}: the day it was written is YYYY-MM-DD")


def check_draft(draft: Mapping[str, Any], reviews: Mapping[str, Any], areas: Iterable[str] | None = None) -> None:
    """Raise ``ValueError`` when the drafts or the decisions break a rule. Nothing about the law is checked here."""
    known_areas = set(areas) if areas is not None else {area["id"] for area in load_service_areas()}
    seen: set[str] = set()
    for entry in draft["service_types"]:
        name = entry.get("id", "?")
        if not _ID_RE.match(name) or name in seen:
            raise ValueError(f"{name}: an id is 'service_type:' plus lower-case words joined by hyphens, and is used once")
        seen.add(name)
        if entry["level"] not in LEVELS:
            raise ValueError(f"{name}: unknown level {entry['level']}")
        if not entry["label_nb"].strip() or not entry["recipients_nb"].strip():
            raise ValueError(f"{name}: a name and who receives it are both needed")
        if not entry["legal_basis"]:
            raise ValueError(f"{name}: no section of law is given")
        for basis in entry["legal_basis"]:
            if not _REF_RE.match(basis["ref"]) or basis["role"] not in ROLES:
                raise ValueError(f"{name}: {basis} is not 'LOV-… § …' or 'FOR-… § …' with a known role")
        if any(not _FUNCTION_RE.match(code) for code in entry["kostra_functions"]) or len(set(entry["kostra_functions"])) != len(entry["kostra_functions"]):
            raise ValueError(f"{name}: KOSTRA functions are three digits each, once")
        if entry["service_area"] is not None and entry["service_area"] not in known_areas:
            raise ValueError(f"{name}: unknown service area {entry['service_area']}")
        _check_marks(name, entry)
        if entry.get("grouping") is not None:
            if set(entry["grouping"]) != {"text_nb", "generated_by", "written_on", "review_status"} or not str(entry["grouping"]["text_nb"]).strip():
                raise ValueError(f"{name}: why rules are grouped is a text with its own model, day and review status")
            _check_marks(name, entry["grouping"])
    for name, decision in reviews["decisions"].items():
        if (name not in seen or decision.get("decision") not in DECISIONS or not str(decision.get("by") or "").strip()
                or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(decision.get("date")))):
            raise ValueError(f"{name}: a decision is for a known entry, is 'accepted' or 'rejected', says who made it, and has a date")


def check_area_sections(draft: Mapping[str, Any], areas: Iterable[Mapping[str, str]] | None = None) -> None:
    """Raise ``ValueError`` when a service area's section in ``service_areas.csv`` and its service types disagree (issue #225).

    The section a service area is linked from must be one that a service type in the area is read from, or the row must
    say in ``outside_service_types`` why it is not. A reason on a section that is among them is stale and is refused too.
    An area with no service type in the draft is not held to this: there is nothing to hold it against.
    """
    refs: dict[str, set[str]] = {}
    for entry in draft["service_types"]:
        if entry.get("service_area"):
            refs.setdefault(entry["service_area"], set()).update(b["ref"] for b in entry["legal_basis"])
    for area in areas if areas is not None else load_service_areas():
        if area["id"] not in refs:
            continue
        among, reason = area["legal_basis"] in refs[area["id"]], (area.get("outside_service_types") or "").strip()
        if not among and not reason:
            raise ValueError(f"{area['id']}: {area['legal_basis']} is not a section its service types are read from, and no reason is given")
        if among and reason:
            raise ValueError(f"{area['id']}: {area['legal_basis']} is a section its service types are read from, so it needs no reason")


def _marked_by(section: str, found: Mapping[str, Any], by_section: Mapping[str, Mapping[str, Any]]) -> list[str]:
    marks = []
    if section in found["duty_sections"]:
        marks.append("duty_reader")
    record = by_section.get(section)
    if record and record["candidate"]:
        marks.append("rights_reader")
    elif record:
        marks.append("rights_reader_words_only")
    return marks


def service_types(nodes: Iterable[Mapping[str, Any]], draft: Mapping[str, Any],
                  reviews: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """One record per proposed service type, each section checked against the law graph, and a report."""
    reviews = reviews if reviews is not None else load_reviews()
    check_draft(draft, reviews)
    check_area_sections(draft)
    nodes = list(nodes)
    found = rights(nodes)
    by_section = {record["section"]: record for record in found["records"]}
    titles = {law_id: law.get("short_title") or law.get("title") for law_id, law in found["texts"]["laws"].items()}
    in_force: dict[tuple[str, str], list[str]] = {}
    for section_id, entry in found["texts"]["sections"].items():
        in_force.setdefault((entry["law"]["id"], str(entry["section"].get("number")).lower()), []).append(section_id)
    # The two readers above read laws only. Of the regulations, those the draft names are read here, by the duty reader's own rule.
    named = {document for entry in draft["service_types"] for basis in entry["legal_basis"]
             if (document := basis_document(basis["ref"])[0]).startswith("forskrift:")}
    if named:
        own = {n["id"] for n in nodes if n["type"] == "section" and n.get("law_id") in named}
        regulations = regulation_texts(n for n in nodes if n["id"] in named or n["id"] in own or n.get("section_id") in own)
        titles |= {id_: r.get("short_title") or r.get("title") for id_, r in regulations["regulations"].items()}
        for section_id, entry in regulations["sections"].items():
            in_force.setdefault((entry["law"]["id"], str(entry["section"].get("number")).replace(" ", "").lower()), []).append(section_id)
            if candidate(section_id, entry):
                found["duty_sections"].add(section_id)
    records = []
    for entry in draft["service_types"]:
        basis_out = []
        for basis in entry["legal_basis"]:
            document, number = basis_document(basis["ref"])
            looked_up = number.replace(" ", "").lower()
            sections = in_force.get((document, looked_up), [])
            section = sections[0] if len(sections) == 1 else None
            basis_out.append({
                "ref": basis["ref"], "role": basis["role"], "law": document, "law_title": titles.get(document),
                "section_number": number, "section": section,
                "status": "in_force" if section else ("more_than_one_section_with_this_number" if sections else "not_found_in_force_in_the_law_graph"),
                "marked_by": _marked_by(section, found, by_section) if section else [],
            })
        decision = reviews["decisions"].get(entry["id"])
        records.append({
            "id": entry["id"], "type": RECORD_TYPE, "label_nb": entry["label_nb"], "level": entry["level"],
            "recipients_nb": entry["recipients_nb"], "legal_basis": basis_out,
            "kostra_functions": entry["kostra_functions"], "service_area": entry["service_area"],
            "grouping": entry.get("grouping"),
            "link_class": "curated", "method": "editor_reading_of_the_law", "confidence": None,
            "proposed_by": "builder session (AI)", "generated_by": dict(entry["generated_by"]), "drafted": entry["written_on"],
            "review_status": decision["decision"] if decision else "unreviewed",
            "reviewed_by": decision["by"] if decision else None,
            "review_date": decision["date"] if decision else None, "review_note": (decision or {}).get("note"),
            "every_section_found": all(b["section"] for b in basis_out),
            "found_by_a_reader": any(b["marked_by"] and b["marked_by"] != ["rights_reader_words_only"] for b in basis_out),
        })
    cited = {(b["ref"]): b for r in records for b in r["legal_basis"]}
    marks = Counter("+".join(b["marked_by"]) or "neither_reader" for b in cited.values() if b["section"])
    report = {
        "type": "service_types_report", "service_types": len(records),
        "written_by": dict(Counter(written_by(r) for r in records)),
        "by_level": dict(Counter(r["level"] for r in records)),
        "by_review_status": dict(Counter(r["review_status"] for r in records)),
        "sections_cited": len(cited), "sections_found_in_force": sum(bool(b["section"]) for b in cited.values()),
        "sections_not_found": sorted(ref for ref, b in cited.items() if not b["section"]),
        "cited_sections_by_which_reader_marks_them": dict(marks),
        "service_types_no_reader_would_have_found": sorted(r["id"] for r in records if not r["found_by_a_reader"]),
        "with_kostra_functions": sum(bool(r["kostra_functions"]) for r in records),
        "matching_a_hand_written_service_area": sum(bool(r["service_area"]) for r in records),
        "what_the_list_covers": "Not everything: core/ontology/README.md says which laws were gone through and what was left out.",
        "what_an_entry_is": "A proposal a language model wrote. Not reviewed unless review_status says so, and then by the person named in reviewed_by. No lawyer has read it.",
    }
    return {"records": records, "report": report}


def is_question(claim: Mapping[str, Any]) -> bool:
    """What is open is put as a question, and is never read as a finding."""
    return claim["text"].rstrip().endswith("?")


def written_by(record: Mapping[str, Any]) -> str:
    """The model that wrote an entry, and the day."""
    return f"{record['generated_by']['model']} {record['generated_by']['version']}, {record['drafted']}"


def review_sheet(records: Iterable[Mapping[str, Any]], report: Mapping[str, Any], reasoning: Mapping[str, Mapping[str, Any]] | None = None) -> str:
    """The proposals as a page for a reviewer to read, one entry per service."""
    marks = {"duty_reader": "duty reader", "rights_reader": "rights reader", "rights_reader_words_only": "rights reader (words only, not a candidate)"}
    lines = ["# Proposed service types, for a reviewer who knows the field to accept or reject", "",
             f"{report['service_types']} proposals, written by AI: " + "; ".join(f"{n} by {who}" for who, n in report["written_by"].items()) + ". No lawyer has read them.", "",
             "For each: the name, who gets it, the sections it rests on, the KOSTRA functions, and why. "
             "\"Found by\" says which of the two readers of the law marks the section; it is worked out by code.", ""]
    for number, record in enumerate(records, 1):
        lines += [f"## {number}. {record['label_nb']}", "",
                  f"- **Id:** `{record['id']}`", f"- **Written by:** {written_by(record)} (AI)", f"- **Status:** {record['review_status']}", f"- **Level:** {record['level']}",
                  f"- **Who gets it:** {record['recipients_nb']}", "- **Sections:**"]
        for basis in record["legal_basis"]:
            where = ", ".join(marks[m] for m in basis["marked_by"]) or "neither reader"
            state = "" if basis["section"] else " — NOT FOUND IN FORCE IN THE LAW GRAPH"
            lines.append(f"  - {basis['law_title'] or basis['law']} § {basis['section_number']} ({basis['role']}; found by: {where}){state}")
        lines += [f"- **KOSTRA functions:** {', '.join(record['kostra_functions']) or 'not worked out'}",
                  f"- **Matches hand-written service area:** {record['service_area'] or 'none'}"]
        for claim in ((reasoning or {}).get(record["id"]) or {}).get("claims", ()):
            cited = "; ".join(c.get("citation") or c["section_id"] for c in claim["citations"])
            lines.append(f"- **{'Open' if is_question(claim) else 'Why'}:** {claim['text']} ({cited})")
        lines.append("")
    lines += ["## What the draft covers", "", report["what_the_list_covers"], ""]
    return "\n".join(lines)
