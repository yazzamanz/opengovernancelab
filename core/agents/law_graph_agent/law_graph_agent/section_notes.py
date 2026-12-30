"""The notes Lovdata writes under a part of a law about what has changed it.

In the current-laws pack a section that has been changed ends with a note:

    Endra ved lover 9 juni 2006 nr. 17, 29 juni 2007 nr. 92 (ikr. 1 juli 2007 iflg. res. 29 juni 2007 nr. 757).

Each act is a link (``lov/2006-06-09-17``), and so is each commencement order (``forskrift/2007-06-29-757``).
This module reads every such note into a record, and writes one link from the part of the law to each act
the note names. The link is Lovdata's statement that the note under this part names this act. A note says
"endret", "tilføyd", "opphevet" or something else; the words are kept as written and not classified.

A change of the law's **title** has its note elsewhere: in the header, in the field for other information
(``miscInformation``), as a sentence among references to other laws (issue #1108). Each such sentence is a note of
the kind ``title``. The rest of the field is not read.

    python -m law_graph_agent.section_notes --laws gjeldende-lover.tar.bz2 --out DIR

Writes ``section_notes.jsonl``, ``section_amendment_links.jsonl`` and ``section_notes.manifest.json``.
Exit codes: 0 all hard checks pass; 1 a hard check failed; 2 the pack could not be read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tarfile
from collections import Counter
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from .errors import InputError
from .kept import Kept
from .packs import pack_date
from .parser import parse_law_html

LINK_TYPE = "HAR_ENDRINGSLOV"  # the part of the law has this amending act, by the note Lovdata writes under it
KEPT_LANGUAGE = "nb"
_DOCUMENT_RE = re.compile(r"^(?P<kind>lov|forskrift)/(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<number>\d+))?(?P<rest>/.*)?$")
# Links that are not to a current law or regulation, by how the address starts.
_OTHER_KINDS = (("HIST/", "historic"), ("traktat/", "treaty"), ("eu/", "eu"), ("forarbeid/", "preparatory_work"))
_LANG_RE = re.compile(r"<html[^>]*\blang=[\"']([a-zA-Z-]+)[\"']")
# The class of the element a note stands in, and what that element is.
PARENT_KINDS = {"legalArticle": "section", "section": "chapter", "futureLegalArticle": "future_section",
                "document-change": "document_change", "documentBody": "document"}
LICENCE = {"claimed": "NLOD 2.0", "evidence": "The contract records NLOD 2.0 for Lovdata's open packs.",
           "attribution": "Kilde: Lovdata", "verified": False}


def link_id(source: str, act: str) -> str:
    digest = hashlib.sha256(f"{LINK_TYPE}\n{source}\n{act}".encode()).hexdigest()
    return f"link:{digest[:20]}"


def read_link(href: str | None) -> dict[str, Any]:
    """What a link in a note points to. Only ``lov/…`` and ``forskrift/…`` are current documents.

    ``HIST/…`` is an earlier version of a document and gets no target; neither does a treaty, an EU act or a
    preparatory work. An address of another shape is kept as ``other``.
    """
    href = href or ""
    found = _DOCUMENT_RE.match(href)
    if not found:
        kind = next((name for start, name in _OTHER_KINDS if href.startswith(start)), "other")
        return {"href": href, "kind": kind, "target": None, "part": None}
    number = int(found["number"]) if found["number"] else 0
    if found["kind"] == "lov":
        target = f"law:{found['date']}-{number}"
    else:
        target = f"forskrift:{found['date']}-{found['number']}" if found["number"] else f"forskrift:{found['date']}"
    kind = {"lov": "law", "forskrift": "regulation"}[found["kind"]]
    return {"href": href, "kind": kind, "target": target, "part": found["rest"]}


# What an act named in a note is there for, read from the words in front of it. Only the first gives a link.
ROLES = ("amending_act", "changed_the_amending_act", "commencement", "reference", "corresponds_to", "not_read")
_SEPARATOR_RE = re.compile(r"^[\s,;]*(?:og|and)?[\s,;]*$")
_BY_RE = re.compile(r"\b(?:ved|med|by)\s+(?:lov|lover|lovene|act|acts)?\s*$")
_COMMENCEMENT_RE = re.compile(r"\b(?:iflg|ifølge)\.?\s*(?:lov|lover)?\s*$")
_REFERENCE_RE = re.compile(r"\b(?:se|sjå|jf|jfr|cf)\.?\s*(?:også\s+|òg\s+)?(?:lov|lover)?\s*$")
_CHANGED_AGAIN_RE = re.compile(r"\b(?:som\s+)?(?:endret|endra|endres|amended)\s+(?:igjen\s+)?(?:ved|med|by)\s+(?:lov|lover)?\s*$")
_AS_CHANGED_RE = re.compile(r"\bsom\s+(?:endret|endra)\s+(?:ved|med)\s+(?:lov|lover)?\s*$")
_CORRESPONDS_RE = re.compile(r"\bsvarer\s+til\b[^.;]*$")


_MONTH = r"(?:jan|feb|mar|apr|mai|jun|jul|aug|sep|okt|nov|des)[a-zæøå]*\.?"
# An act written without a link, as in "8 juni 1979 nr. 43" or "14 aug 1918 nr. 4 § 84".
_UNLINKED_ACT = rf"(?:\d{{1,2}}\.?\s+{_MONTH}\s+\d{{4}}(?:\s+nr\.?\s*\d+)?(?:\s+§+\s*[\w-]+)?)"
# "og 50" is a second act of the same day written by its number alone, as in "9 juni 1978 nr. 49 og 50" (issue #1440).
_SAME_DAY_ACT = r"(?:og|and)\s+(?:nr\.?\s*)?\d{1,4}\b"
_GAP = rf"(?:[\s,;]|{_SAME_DAY_ACT}|og\b|and\b|lov(?:er|ene)?\b|{_UNLINKED_ACT})*"  # "lov" too: a list can say it before each act
_LIST_GAP_RE = re.compile(rf"^{_GAP}$", re.IGNORECASE)
_BY_LIST_RE = re.compile(rf"\b(?:ved|med|by)\s+(?:lov|lover|lovene|act|acts)?\s*{_GAP}$", re.IGNORECASE)
# "som endret ved lov(er)", and inside a parenthesis "endret ved lov(er)", with any acts written without a link after it.
_AS_CHANGED_GAP_RE = re.compile(rf"\bsom\s+(?:endret|endra)\s+(?:ved|med)\s+(?P<noun>lover|lov)?\s*(?P<gap>{_GAP})$", re.IGNORECASE)
_CHANGED_AGAIN_GAP_RE = re.compile(
    rf"\b(?:som\s+)?(?:endret|endra|endres|amended)\s+(?:igjen\s+)?(?:ved|med|by)\s+(?P<noun>lover|lov)?\s*(?P<gap>{_GAP})$", re.IGNORECASE)
_NOUN_RE = re.compile(r"\s*(?:lover|lovene|lov)\b", re.IGNORECASE)
_OG_RE = re.compile(r"\b(?:og|and)\b(?!\s+(?:nr\.?\s*)?\d)", re.IGNORECASE)  # not "og 50": that is an act, not the end of a list
# A full stop where the list has a comma: "… nr. 647). <a>21 juni 2013 nr. 82</a> (ikr. …)" (issue #1440). Lovdata's notes have it
# only in front of a link whose words are an act's day, so the stop goes on with the list only there.
_STOP_RE = re.compile(r"^\s*\.\s*$")
_STARTS_WITH_A_DAY_RE = re.compile(rf"\s*{_UNLINKED_ACT}", re.IGNORECASE)


def starts_with_a_day(words: str) -> bool:
    """Whether the words of a link begin with an act's day, as in "21 juni 2013 nr. 82"."""
    return bool(_STARTS_WITH_A_DAY_RE.match(words))


def roles(parts: list[tuple[str, bool]]) -> list[str]:
    """The role of each link in a note, from the text in front of it.

    ``parts`` is the note in order: (text before the link, whether the link's own words begin with an act's day). The words that decide are the ones Lovdata
    writes: "… ved lov X" names the act that made the change; in a parenthesis "iflg. lov X" is how it came into
    force and "endret ved lov X" is an act that changed the amending act; "som endret ved lov X" is the same
    outside one; "se", "sjå" and "jf." are references; "Svarer til lov X" says the provision corresponds to one
    in another law. In a list, a link after a comma, "og", a closed parenthesis or acts written without a link
    has the role of the link before it at the same depth; so has a link that is an act's day after a lone full stop. "Som endret ved lov X" in the singular binds X only,
    and the act after it takes up the role the list had. "Som endret ved lover X, Y og Z" in the plural binds
    the acts up to and with the one after "og", and then the list's role comes back. Anything else is ``not_read``.
    """
    out: list[str] = []
    depth = 0
    last: dict[bool, str | None] = {False: None, True: None}  # the last role outside and inside a parenthesis
    bound: dict[bool, bool] = {False: False, True: False}  # inside the list of a plural "som endret ved lover"
    resume: dict[bool, str | None] = {False: None, True: None}  # the role the list had before that cue
    for before, is_a_day in parts:
        words = before.lower()
        cut = 0
        for position, character in enumerate(words):
            if character == "(":
                depth += 1
                last[True], bound[True] = None, False  # a new parenthesis starts with no role
                cut = position + 1
            elif character == ")":
                depth = max(0, depth - 1)
                cut = position + 1
        inside = depth > 0
        words = words[cut:]  # what stands after the last parenthesis mark: the words at this depth
        changed = _AS_CHANGED_GAP_RE.search(words) or (_CHANGED_AGAIN_GAP_RE.search(words) if inside else None)
        if not inside and is_a_day and _STOP_RE.match(words) and last[inside]:
            role = last[inside]
        elif _LIST_GAP_RE.match(words) and last[inside]:
            role = last[inside]
            if bound[inside] and _OG_RE.search(words):
                # "X, Y og Z" after the plural cue: the act after "og" is the last one it covers.
                last[inside], bound[inside] = resume[inside], False
                out.append(role)
                continue
        elif _COMMENCEMENT_RE.search(words):
            role = "commencement"
        elif _REFERENCE_RE.search(words):
            role = "reference"
        elif changed:
            gap = changed.group("gap")
            unlinked, joined = bool(re.search(_UNLINKED_ACT, gap, re.IGNORECASE)), bool(_OG_RE.search(gap))
            if changed.group("noun") != "lover":
                # The singular is about one act. When that act is written without a link, this link is the next in
                # the list and has the role the list had; otherwise this link is that act, and the list goes on.
                out.append((last[inside] or "not_read") if unlinked else "changed_the_amending_act")
                continue
            role = "changed_the_amending_act"
            if joined:  # "… lover X og Y" with X written without a link: Y is the last one the cue covers
                out.append(role)
                continue
            bound[inside], resume[inside] = True, last[inside]
        elif _CORRESPONDS_RE.search(words):
            role = "corresponds_to"
        elif not inside and _BY_LIST_RE.search(words):
            role = "amending_act"
            bound[inside] = False
        else:
            role = "not_read"
            bound[inside] = False
        last[inside] = role
        out.append(role)
    return out


def _parts(block: Any) -> list[tuple[str, Any]]:
    """The links of a note in order, each with the text that stands between it and the link before."""
    found, text = [], []
    for node in block.descendants:
        if getattr(node, "name", None) == "a":
            found.append(("".join(text), node))
            text = []
        elif isinstance(node, str) and not any(getattr(parent, "name", None) == "a" for parent in node.parents if parent is not block):
            text.append(str(node))
    return found


def _links_with_roles(block: Any) -> list[dict[str, Any]]:
    return _roles_of(_parts(block))


def _roles_of(parts: list[tuple[str, Any]]) -> list[dict[str, Any]]:
    read = [read_link(link.get("href")) for _, link in parts]
    # Lovdata often puts the noun inside the link ("ved <a>lover 26 jan 2007 nr. 3</a>"), and singular or plural
    # decides how far "som endret ved" reaches. The noun is therefore read together with the words before.
    # In a few notes on the title the whole sentence stands inside the link ("<a>Lovens tittel endret ved lov 17 juni 2016 nr. 33</a>").
    found = roles([(before + " " + (_NOUN_RE.match(link.get_text()) or _TITLE_NOTE_IN_LINK_RE.match(link.get_text()) or [""])[0],
                    starts_with_a_day(link.get_text())) for before, link in parts])
    return [{**link, "role": role, "words_before": re.sub(r"\s+", " ", before).strip()[-60:]}
            for link, role, (before, _) in zip(read, found, parts)]


# Where one sentence of the header's field ends and the next begins. "res." and "nr." are followed by a small letter or a number.
_SENTENCE_RE = re.compile(r"(?<=[.)])\s*(?:[–-]\s*)?(?=[A-ZÆØÅ])")
# "Lovens tittel endret ved", "Tittelen til lova endra med", "Korttittel tilføyd ved", "Overskriften endra med". Lovdata also writes "kortittel" and "kortittelen".
_TITLE_NOTE_RE = re.compile(
    r"(?:(?:lov|grunnlov)(?:en|a)s\s+)?(?:(?:kor)?t?tittel\w*|overskriften)(?:\s+til\s+lova)?\s+(?:(?:ble|blei|vart)\s+)?"
    r"(?:endr|tilføy|føyd\s+til)[^.(]*?\s(?:ved|med)\s", re.IGNORECASE)
# The same sentence inside the link, up to the act's day. Only a sentence on the title: the words of a link can also say what an act did to another
# law ("endringene i <a>straffeprosessloven ved lov 11 juni 1993 nr. 80</a>").
_TITLE_NOTE_IN_LINK_RE = re.compile(r"\s*" + _TITLE_NOTE_RE.pattern + r"\s*(?:lover|lov)\s+(?=\d)", re.IGNORECASE)


def title_notes(soup: Any) -> list[tuple[str, list[tuple[str, Any]]]]:
    """The sentences in the header that say what has changed the law's title: the words, and the links as ``_parts`` gives them."""
    found = []
    for field in soup.select("header dd.miscInformation"):
        text, links = "", []  # the field's words, and where in them each link begins and ends
        for before, link in _parts(field):
            start = len(text) + len(before)
            text += before + link.get_text()
            links.append((start, len(text), link))
        text += field.get_text()[len(text):]
        begins = [0, *(m.end() for m in _SENTENCE_RE.finditer(text))]
        for begin, end in zip(begins, [*begins[1:], len(text)]):
            if not _TITLE_NOTE_RE.match(text[begin:end].lstrip()):
                continue
            parts, at = [], begin
            for start, stop, link in links:
                if begin <= start and stop <= end:
                    parts.append((text[at:start], link))
                    at = stop
            found.append((re.sub(r"[\s–-]+$", "", re.sub(r"\s+", " ", text[begin:end]).strip()), parts))
    return found


def notes_in(markup: str, source: str) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    """(law id, language, notes) for one file. The parent of a note is looked up in the graph of the same file."""
    try:
        graph = parse_law_html(markup, source=source, validate=False)
    except InputError:
        graph = None
    document = next((n for n in graph["nodes"] if n["type"] == "law"), None) if graph else None
    nodes = {n["id"] for n in graph["nodes"]} if graph else set()
    language = _LANG_RE.search(markup[:2000])
    soup = BeautifulSoup(markup, "html.parser")
    notes = []
    for position, block in enumerate(soup.select(".changesToParent"), start=1):
        parent = block.parent
        classes = parent.get("class") or []
        kind = next((PARENT_KINDS[c] for c in classes if c in PARENT_KINDS), None)
        anchor = parent.get("id")
        node = None
        if document and kind == "section" and f"section:{document['lov_id']}:{anchor}" in nodes:
            node = f"section:{document['lov_id']}:{anchor}"
        elif document and kind == "document":
            node = document["id"]
        text = re.sub(r"\s+", " ", block.get_text()).strip()
        notes.append({
            "position": position, "parent_kind": kind, "parent_classes": classes, "parent_anchor": anchor,
            "parent_node": node, "text": text, "starts": " ".join(text.split()[:2]),
            "links": _links_with_roles(block),
        })
    header = soup.select_one("header dd.miscInformation")
    # After the others, so that the number of a note under a part of the law is the same with and without them.
    for position, (text, parts) in enumerate(title_notes(soup), start=len(notes) + 1):
        notes.append({
            "position": position, "parent_kind": "title", "parent_classes": header.get("class") or [], "parent_anchor": None,
            "parent_node": document["id"] if document else None, "text": text, "starts": " ".join(text.split()[:2]),
            "links": _roles_of(parts),
        })
    return (document["id"] if document else None), (language.group(1).lower() if language else None), notes


def _members(pack: Path) -> Iterator[tuple[str, str]]:
    with tarfile.open(pack) as archive:
        for member in archive:
            if member.isfile() and member.name.endswith(".xml"):
                yield member.name, archive.extractfile(member).read().decode("utf-8", "replace")


_MAY_HAVE_TITLE_NOTE_RE = re.compile(r'class="miscInformation".*?(?:tittel|overskriften)\w*', re.IGNORECASE | re.DOTALL)


def _notes_of_file(item: tuple[str, str]) -> tuple[str, tuple[str | None, str | None, list[dict[str, Any]]] | None]:
    """The file's name with what ``notes_in`` finds, or with None when it has no note."""
    name, markup = item
    return name, notes_in(markup, name) if "changesToParent" in markup or _MAY_HAVE_TITLE_NOTE_RE.search(markup[:20000]) else None


def build(pack: Path, retrieved_at: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    checksum = hashlib.sha256(pack.read_bytes()).hexdigest()
    per_file = []
    files = with_notes = 0
    not_read = []
    for name, found in Kept.from_environment("section-notes").each_on_all_cores(_members(pack), _notes_of_file):
        files += 1
        if found is None:
            continue
        law, language, notes = found
        if law is None:
            not_read.append({"file": name, "notes": len(notes), "reason": "the parser builds no law from this file"})
            continue
        with_notes += 1
        per_file.append((name, law, language, notes))
    # Two files can give one law (the Constitution in bokmål and nynorsk): one is kept, as in the combined graph.
    by_law: dict[str, list[tuple[str, str, str | None, list[dict[str, Any]]]]] = {}
    for item in per_file:
        by_law.setdefault(item[1], []).append(item)
    same_law = []
    records, links = [], []
    by_link: dict[str, dict[str, Any]] = {}
    for law, group in sorted(by_law.items()):
        group.sort(key=lambda item: (item[2] != KEPT_LANGUAGE, item[0]))
        if len(group) > 1:
            same_law.append({"law": law, "kept": group[0][0], "left_out": [name for name, *_ in group[1:]]})
        name, _, _, notes = group[0]
        provenance = {"source": "lovdata", "pack": pack.name, "pack_sha256": checksum, "file": name,
                      "licence": LICENCE["claimed"], "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
        for note in notes:
            record = {"type": "section_note", "id": f"section_note:{law.split(':', 1)[1]}:{note['position']}", "law": law,
                      **{k: v for k, v in note.items() if k != "position"}, "position": note["position"],
                      "provenance": provenance}
            records.append(record)
            if note["parent_node"] is None:
                continue
            for act in sorted({l["target"] for l in note["links"]
                               if l["kind"] == "law" and l["part"] is None and l["role"] == "amending_act"}):
                identity = link_id(note["parent_node"], act)
                if identity in by_link:  # a part with two notes that name the same act: one link, both notes
                    by_link[identity]["notes"].append(record["id"])
                    continue
                by_link[identity] = {
                    "type": LINK_TYPE, "id": identity, "link_class": "asserted",
                    "method": "source_asserted", "asserted_by": "lovdata", "from": note["parent_node"], "to": act,
                    "law": law, "notes": [record["id"]], "note_starts": note["starts"], "evidence": note["text"],
                    "confidence": None, "review_status": None, "provenance": provenance,
                }
                links.append(by_link[identity])
    facts = {"file": pack.name, "sha256": checksum, "bytes": pack.stat().st_size, "pack_date": pack_date(pack),
             "files": files, "files_with_notes": with_notes + len(not_read), "files_not_read": not_read,
             "same_law_in_two_files": same_law}
    return records, links, facts


def run(out: Path, pack: Path, retrieved_at: str | None = None) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    records, links, facts = build(pack, retrieved_at)
    all_links = [l for r in records for l in r["links"]]
    unknown_parents = [r["id"] for r in records if r["parent_kind"] is None]
    failures = []
    if not records:
        failures.append("no_notes")
    if len({r["id"] for r in records}) != len(records) or len({l["id"] for l in links}) != len(links):
        failures.append("duplicate_ids")
    if unknown_parents:
        failures.append("note_under_an_unknown_kind_of_element")
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("section_notes.jsonl", records), ("section_amendment_links.jsonl", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "reader": "law_graph_agent.section_notes", "retrieved_at": retrieved_at, "pack": facts,
        "notes": len(records), "laws_with_notes": len({r["law"] for r in records}),
        "notes_by_parent_kind": dict(sorted(Counter(str(r["parent_kind"]) for r in records).items())),
        "notes_whose_parent_is_in_the_graph": sum(r["parent_node"] is not None for r in records),
        "notes_whose_parent_is_not_in_the_graph_by_kind": dict(sorted(Counter(
            str(r["parent_kind"]) for r in records if r["parent_node"] is None).items())),
        "notes_under_an_unknown_kind_of_element": unknown_parents,
        "links_in_notes": len(all_links),
        "links_in_notes_by_kind": dict(sorted(Counter(l["kind"] for l in all_links).items())),
        "law_links_that_name_a_part_of_the_act": sum(l["kind"] == "law" and l["part"] is not None for l in all_links),
        "law_links_by_role": dict(sorted(Counter(l["role"] for l in all_links if l["kind"] == "law" and l["part"] is None).items())),
        "law_links_whose_role_was_not_read": [
            {"note": r["id"], "words_before": l["words_before"], "act": l["target"]}
            for r in records for l in r["links"] if l["kind"] == "law" and l["part"] is None and l["role"] == "not_read"][:200],
        "roles": "amending_act: the note says the part was changed, added or repealed by this act. "
                 "changed_the_amending_act: this act changed the amending act named before it. commencement: how a change "
                 "came into force. reference: after se, sjå or jf. corresponds_to: after Svarer til. Only amending_act gives a link.",
        "amendment_links": len(links), "amending_acts": len({l["to"] for l in links}),
        "parts_with_an_amendment_link": len({l["from"] for l in links}),
        "amendment_links_by_how_the_note_starts": dict(Counter(l["note_starts"] for l in links).most_common(40)),
        "the_link_is": "Lovdata's note under this part of the law says the part was changed, added or repealed by this act. "
                       "Which of the three is in the note's own words (note_starts, evidence), not in a field.",
        "title_notes": "A note of the kind title is a sentence in the law's header that says what changed the title. Its link is from the law.",
        "not_claimed": "that the list of acts under a part is complete back in time, or who wrote a change. A link to a "
                       "regulation in a note is a commencement order and gives no amendment link; HIST/ links are not "
                       "current documents; a note under a chapter gives no link because chapters are not matched to graph nodes.",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / "section_notes.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="law_graph_agent.section_notes", description=__doc__.split("\n\n")[0])
    parser.add_argument("--laws", type=Path, required=True, help="the current-laws pack, gjeldende-lover.tar.bz2")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, args.laws, args.retrieved_at)
    except (tarfile.TarError, EOFError, OSError) as error:
        print(f"error: {args.laws} could not be read: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
