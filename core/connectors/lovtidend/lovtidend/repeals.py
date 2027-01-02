"""Which laws and regulations an act in Norsk Lovtidend says it repeals whole (issue #554).

A law that is not in Lovdata's pack of current law has not thereby been repealed. The act that repeals it says so, and
that sentence is the evidence. It is read in two ways:

- ``marking``: Lovdata marks the change in the act itself, ``data-repeal-part="lov/1988-05-13-26"``, with no section
  after the number. From 2022 on, and for most acts from 2024 on (``lovtidend.changes``);
- ``sentence``: the words. "Fra samme tid oppheves lov 13. mai 1988 nr. 26 om inkassovirksomhet …", "Forskrift 5. juli
  2012 nr. 817 om godkjenning av bil … oppheves", or an item in a list under "Følgende lover oppheves:".

**Only what is repealed whole.** "§ 3 i lov X oppheves", "lov X § 3 oppheves" and "lov X oppheves, med unntak av § 3" give
nothing, and neither does a law the sentence only names on the way ("forskrift Y med hjemmel i lov X oppheves"). Where the
reader is in doubt it gives nothing: a missing record says only that no such sentence was read.

**What a record does not say.** Whether and when the repeal took effect. ``date_in_force_raw`` is Lovdata's own field for
the act that repeals, and may say "Kongen bestemmer".
"""

from __future__ import annotations

import hashlib
import html
import re
import tarfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import records
from .changes import document_id
from .inforce import MONTHS

LONGEST = 400  # characters kept of the words around the citation

_BLOCK = re.compile(r"</?(?:p|article|li|ul|ol|h[1-6]|section|td|th|tr|table|div|dd|dt|main)\b[^>]*>", re.IGNORECASE)
_MARKED = re.compile(r'<[a-z]+[^>]*\bdata-repeal-part="([^"]*)"[^>]*>', re.IGNORECASE)
_WHOLE = re.compile(r"^(lov|forskrift)/(\d{4}-\d{2}-\d{2})(?:-(\d+))?$")
_DAY = rf"(?P<day>\d{{1,2}})\.?\s*(?P<month>{'|'.join(MONTHS)})\s+(?P<year>\d{{4}})"
# "Sjømannslov 30. mai 1975 nr. 18", "Almindelig borgerlig Straffelov (Straffeloven) 22. mai 1902 nr. 10": the noun can be the law's own name.
_CITED = re.compile(rf"(?<!\w)(?P<noun>(?:plan-?\s+og\s+)?[\wæøå-]*lov(?:en|a)?|forskrift|føresegn|føresegner|forskrifter)(?:\s*\([^()]*\))?\s+(?:av\s+)?(?:nr\.?\s*(?P<first>\d+)\s+av\s+)?{_DAY}(?:\s*,?\s*nr\.?\s*(?P<number>\d+))?", re.IGNORECASE)
_VERB = r"(?:oppheves|opphevast|opphevest|opphevet|oppheva|opphevd)"
_REPEALED = re.compile(rf"\b{_VERB}\b", re.IGNORECASE)
# The verb as it stands before what it repeals. "Hjemlet i opphevet lov X" describes X and repeals nothing.
_FINITE = re.compile(r"\b(?:oppheves|opphevast|opphevest|(?:er|ble|blir|vart|vert|blei)\s+(?:opphevet|oppheva|opphevd))\b", re.IGNORECASE)
_BEGINS = re.compile(r"^(?:\(?(?:\d{1,3}|[a-zæøå])[.)]*\s*)?(?:generell\s+|midlertidig\s+|mellombels\s+)?$|\b(?:vert|blir|ble|vart|blei|er)\s+$", re.IGNORECASE)
_LIST_HEAD = re.compile(rf"\b{_VERB}\b(?:[^:]{{0,60}}:)?$", re.IGNORECASE)  # ends with a colon or with the verb itself, never with a full stop
_ITEM = re.compile(r"^(?:[-–•]\s*|\d{1,3}[.)]?\s+|[a-zæøå][.)]\s*)?(?:(?:den|almindelig\s+borgerlig)\s+)?(?=[\wæøå-]*lov\b|lova\b|loven\b|forskrift\b|føresegn\b)", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.;])\s+(?=[A-ZÆØÅ§])")
_EXCEPT = re.compile(rf"\bmed\s+(?:unntak|unnatak)\b|\b(?:unntatt|unnateke|bortsett\s+fr[aå]|(?:for\s+)?så\s+vidt|h?va\s+gjelder|når\s+det\s+gjelder|det\s+som\s+gjelder)\b|\bikk(?:e|je)\s+(?:bli\s+)?{_VERB}\b|\b{_VERB}\s+ikk(?:e|je)\b", re.IGNORECASE)
# A law named on the way to something else: "med hjemmel i lov X", "endring av lov X", "jf. lov X".
_ON_THE_WAY = re.compile(r"(?:\b(?:i|etter|jf|jfr|ved|medhold\s+av|til|for|før|under|frå|fra|(?:endring(?:er|ar)?|ikraft\w*|ikrafttre\w*)\s+av|som)\b\.?\s*(?:(?:den|norske|tidligere|tidlegare|midlertidig|mellombels)\s+)*|[«(]\s*)$", re.IGNORECASE)
_LISTED = re.compile(r"(?:,|\b(?:og|samt))\s*$", re.IGNORECASE)  # "lov X, lov Y og lov Z oppheves"
_PART_NEXT = re.compile(r"^\s*(?:\([^)]*\))?\s*,?\s*(?:§|kap\b|kapittel\b|paragraf\b|artikkel\b|art\.|del\s+[IVX\d])", re.IGNORECASE)
# A section, chapter or point named further on is a part of the act ("… (IK-vassdrag) § 12"), unless it is one the title
# of a regulation points to ("i viltlovens § 37", "med hjemmel i lov X § 5").
_PART = re.compile(r"§|\b(?:kapittel|kap\.|kapitlene|punkt|pkt\.|artikkel)\s*(?=[\dIVXLC])")
_POINTED_TO = re.compile(r"(?:\b(?:i|etter|jf|jfr|til)\b\.?|\w*lov(?:en|a|ens|as)?|\bnr\.?\s*\d+)\s*$", re.IGNORECASE)
_OTHER_VERB = re.compile(r"\b(?:skal|trer|trår|endres|endrast|gjelder|gjeld|får|vert\s+endra)\b|\bblir\b(?!\s*$)", re.IGNORECASE)


def blocks(markup: str) -> list[str]:
    """The text of an act below its header, one block at a time."""
    body = markup[markup.find("<main"):] if "<main" in markup else ""
    text = html.unescape(re.sub(r"<[^>]+>", "", _BLOCK.sub("\n", body.replace("\n", " "))))
    return [t for t in (re.sub(r"\s+", " ", line).strip() for line in text.split("\n")) if t]


def _is_law(found: re.Match[str]) -> bool:
    return not found["noun"].lower().startswith(("forskrift", "føresegn"))


def _document(found: re.Match[str]) -> str:
    date = f"{found['year']}-{MONTHS.index(found['month'].lower()) + 1:02d}-{int(found['day']):02d}"
    return document_id("lov" if _is_law(found) else "forskrift", date, found["number"] or found["first"])


def _names_a_part(after: str, law: bool) -> bool:
    """Whether the words after a citation, up to the next one, name a part of the act cited."""
    following = _CITED.search(after)
    words = after[: following.start()] if following else after
    return any(law or not _POINTED_TO.search(words[: part.start()]) for part in _PART.finditer(words))


def _whole(sentence: str, found: re.Match[str], in_list: bool) -> bool:
    before, after = sentence[: found.start()], sentence[found.end():]
    if _PART_NEXT.match(after) or _ON_THE_WAY.search(before):
        return False
    law = _is_law(found)
    if in_list:
        return not _CITED.search(before) and not _names_a_part(after, law)
    earlier = list(_CITED.finditer(sentence, 0, found.start()))
    # In a list the one before must itself be repealed: "overgangsregler til lov X og lov Y oppheves" repeals neither.
    after_another = bool(earlier and _LISTED.search(before)) and _whole(sentence, earlier[-1], in_list=False)
    verbs = list(_FINITE.finditer(before))
    if verbs:  # "Fra samme tid oppheves lov X", "… oppheves lov X, lov Y og lov Z"
        lead, gap = before[: verbs[-1].start()], before[verbs[-1].end():]
        first = _CITED.split(gap, maxsplit=1)[0]  # what stands between the verb and the first act it repeals
        if _CITED.search(lead) or "§" in lead or re.search(r"[§«]|bestemmelse|\b(?:når|som|dersom)\b", first) or _names_a_part(after, law):
            return False
        return after_another if _CITED.search(gap) else len(gap) <= 60
    # "Lov X om … oppheves": the law begins the sentence, or stands after the verb's helper, or after others in a list.
    if not (_BEGINS.search(before) or (after_another and "§" not in before)):
        return False
    verb = _REPEALED.search(after)
    return bool(verb) and "§" not in after[: verb.start()] and not _names_a_part(after[: verb.start()], law) and not _OTHER_VERB.search(after[: verb.start()])


def _words(sentence: str, found: re.Match[str]) -> str:
    """The words around a citation, always with the verb: in a long list the verb can stand far from the item."""
    start = max(0, found.start() - 150)
    words = sentence[start: start + LONGEST]
    if _REPEALED.search(words):
        return words
    before = list(_REPEALED.finditer(sentence, 0, found.start()))
    verb = before[-1] if before else _REPEALED.search(sentence, found.end())
    near = sentence[max(0, verb.start() - 80): verb.end()]
    item = sentence[found.start(): found.start() + LONGEST - 110]
    return f"{near} … {item}" if before else f"{item} … {near}"


def said_in(texts: list[str]) -> Iterator[tuple[str, str]]:
    """(document, words) for every law and regulation the blocks say are repealed whole."""
    head = None
    for text in texts:
        if _LIST_HEAD.search(text) and "§" not in text and "bestemmelse" not in text.lower() and "føresegner" not in text.lower() and not _CITED.search(text) and not _EXCEPT.search(text):
            head = text
            continue
        item = _ITEM.match(text) if head else None
        if item:
            found = _CITED.match(text, item.end())
            if found and not _EXCEPT.search(text) and _whole(text, found, in_list=True):
                yield _document(found), f"{head[-150:]} {text}"[:LONGEST]
            continue
        head = None if not re.fullmatch(r"(?:\d{1,3}|[a-zæøå])[.)]?", text) else head  # an item's own number can be a block
        for sentence in _SENTENCE.split(text) if _REPEALED.search(text) else ():
            if not _REPEALED.search(sentence) or _EXCEPT.search(sentence):
                continue
            for found in _CITED.finditer(sentence):
                if _whole(sentence, found, in_list=False):
                    yield _document(found), _words(sentence, found)


def marked_in(markup: str) -> Iterator[tuple[str, str]]:
    """(document, words) for every whole document Lovdata's marking says the act repeals.

    The verb can stand before what is marked, and the acts in a list inside it ("Fra samme tidspunkt oppheves" and then a. lov X, b. lov Y).
    Then the words are that line and the item that names the document."""
    body = max(markup.find("<main"), 0)
    for mark in _MARKED.finditer(markup):
        for path in mark.group(1).split():
            whole = _WHOLE.match(path)
            if whole:
                document = document_id(*whole.groups())
                words = blocks("<main>" + markup[mark.end(): mark.end() + 1500].rsplit("<", 1)[0])
                said = next((w for w in words if _REPEALED.search(w)), None)
                if said is None:
                    said = next((w for w in words if any(_document(c) == document for c in _CITED.finditer(w))), " ".join(words[:1]))
                    lead = blocks("<main>" + markup[max(body, mark.start() - 1500): mark.start()])[-1:]
                    if lead and _REPEALED.search(lead[0]):
                        said = f"{lead[0][-150:]} {said}"
                yield document, said[:LONGEST]


def read_act(act: str, markup: str) -> list[dict[str, str]]:
    """What one act says it repeals whole: one row per document, Lovdata's marking before the reader's own."""
    out: dict[str, dict[str, str]] = {}
    for how, found in (("marking", marked_in(markup)), ("sentence", said_in(blocks(markup)))):
        for document, words in found:
            # No act repeals a later one, or itself: such a hit is a date read wrong.
            if document.split(":")[1][:10] <= act.split(":")[1][:10] and document != act:
                out.setdefault(document, {"document": document, "how": how, "words": words})
    return list(out.values())


def build(pack: Path, retrieved_at: str, announced: list[dict[str, Any]] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The repeals in one pack, and facts about it. ``announced`` is given one record for each act, read in the same pass (``atonce``)."""
    from .atonce import read_act as read_announcement  # it uses ``blocks`` from this module

    checksum = records.sha256_of(pack)
    rows, files, unread = [], 0, []
    with tarfile.open(pack) as archive:
        for member in archive:
            if not (member.isfile() and member.name.endswith(".xml")):
                continue
            files += 1
            markup = archive.extractfile(member).read().decode("utf-8", "replace")
            repeals = "pphev" in markup or "data-repeal-part" in markup
            top = markup[: records.HEADER_BYTES]
            field = {name: records._text(m.group(1)) if (m := records._FIELDS[name].search(top)) else None for name in ("legacyID", "title", "dateInForce", "dateOfPublication")}
            legacy = records._LEGACY_RE.match(field["legacyID"] or "")
            if legacy is None:
                if repeals:
                    unread.append(member.name)
                continue
            act = document_id("lov" if legacy.group(1) == "LOV" else "forskrift", legacy.group(2), legacy.group(3))
            if announced is not None:
                announced.append(read_announcement(act, field["dateOfPublication"], markup))
            if not repeals:
                continue
            for said in read_act(act, markup):
                rows.append({
                    "type": "repeal", "id": "repeal:" + hashlib.sha256(f"{act}\n{said['document']}".encode()).hexdigest()[:20], "act": act, "act_title": field["title"], **said,
                    "date_in_force_raw": field["dateInForce"],
                    "provenance": {"source": "lovdata", "source_url": records.SOURCE_URL.format(name=pack.name), "pack": pack.name, "pack_sha256": checksum,
                                   "file": member.name, "licence": "NLOD 2.0", "attribution": "Kilde: Lovdata, Norsk Lovtidend", "retrieved_at": retrieved_at},
                })
    return rows, {"file": pack.name, "source_url": records.SOURCE_URL.format(name=pack.name), "sha256": checksum, "bytes": pack.stat().st_size,
                  "files": files, "files_without_a_readable_id": unread}
