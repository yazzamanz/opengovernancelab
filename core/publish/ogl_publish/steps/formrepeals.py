"""Which act says it repeals a legal basis that a form states and that is not in current law (issue #1014).

A form's owner is told that a basis is not in the data, and that this does not mean it is repealed. For many of them an act says
in its own words that it repeals the basis. This step sets those words beside the basis. It rests on two readings by the same
reader, ``lovtidend.repeals``:

- the act in Norsk Lovtidend that says it repeals the document whole (``--repeals``), as for ``outdated_reference``;
- the section of that act where the sentence stands today, when the act is in this build. Those words are then the ones shown,
  since a reader can open the section. Lovdata's current text and the announcement can be worded differently.

**A document without a row is not called repealed**, and nothing is guessed for it (AGENTS.md rule 5). Neither is one whose link has
a date and no number, since several acts can have that date. An act that is itself not in force gives no row.

**What a row does not say.** Which day the repeal took effect. ``act_in_force_on`` is the act's own day and stands only when its
header names one day and nothing else; an act that begins in parts, or when the King decides, has none.

**The spaces before a full stop** (issue #1513). The law graph put a space between the pieces of a section's text until issue #1530, so an act's
``<a>lov …</a>.`` became "lov … ." there. A quote from a section is therefore held against the act's own file in the pack of
current law, and a space before ``.``, ``,``, ``;`` or ``:`` is taken away where the file has none. Where the file has one, or
the place is not found in it, the space stays.

A program found the sentence and no person has checked it: ``review_status`` is ``unreviewed`` on every row, held by a hard check.
"""

from __future__ import annotations

import re
import tarfile
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from lovtidend.repeals import blocks, said_in

from ..build import Build
from ..tables import Column, Table
from .origin import _lines
from .outdatedreferences import INPUT, says_repealed, strength

FORM_BASIS_REPEAL = Table(
    name="form_basis_repeal", sources=("form_links", INPUT, "law_graph", "laws_pack", "regulations_pack"),
    description="The act that says in its own words that it repeals a law or regulation a form states as legal basis and that is not in the packs. Found by a program, not reviewed by anyone.",
    key=("document_id",),
    columns=(
        Column("document_id", nullable=False, description="the document the form states, as form_link.to_document_id; never a document of this build"),
        Column("act_id", nullable=False, description="the act that says it repeals it; a document of this build only when act_in_build is true"),
        Column("act_title", nullable=False), Column("act_in_build", "boolean", nullable=False),
        Column("section_id", description="the section of the act where the words stand today; null when they are read from Norsk Lovtidend"),
        Column("words", nullable=False, description="the act's own words: from the section when section_id is set, and else from Norsk Lovtidend"),
        Column("act_in_force_on", description="the day the act took effect, when its header names one day and nothing else; it is not said to be the day of the repeal"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"),
    ))
TABLES = (FORM_BASIS_REPEAL,)

_NUMBERED = re.compile(r"^(?:law|forskrift):\d{4}-\d{2}-\d{2}-[1-9]\d*$")
_ONE_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_PACK_FILE = re.compile(r"-(\d{4})(\d{2})(\d{2})-(\d+)\.xml$")
_FOOTNOTE_NUMBER = re.compile(r'<sup\b[^>]*\bclass="[^"]*footnotereference[^>]*>.*?</sup>', re.DOTALL)
_SPACE_BEFORE_MARK = re.compile(r"\s+(?=[.,;:])")


def whole_words(text: str, words: str) -> str:
    """The words with no half word at a cut, and a mark where something is cut away."""
    at = text.find(words)
    if at < 0:
        return words  # an item of a list with the list's heading before it: put together, and not cut
    end = at + len(words)
    if at and text[at - 1].isalnum() and words[0].isalnum():
        words = "… " + words.partition(" ")[2]
    if end < len(text) and text[end].isalnum() and words[-1].isalnum():
        words = words.rpartition(" ")[0] + " …"
    return words


def as_the_act_has_it(words: str, act: str) -> str:
    """The words without a space before ``. , ; :`` that the act's own text does not have. Nothing else is changed."""
    letters, spaced = [], []
    for found in re.finditer(r"(\s*)(\S)", act):
        spaced.append(bool(found[1]))
        letters.append(found[2])
    letters = "".join(letters)
    for mark in reversed(list(_SPACE_BEFORE_MARK.finditer(words))):
        # The last words before the mark, never across a cut: enough to find the same place in the act.
        key = "".join(words[: mark.start()].split("…")[-1].split())[-20:] + words[mark.end()]
        places = [at.start() for at in re.finditer(f"(?={re.escape(key)})", letters)]
        if places and not any(spaced[at + len(key) - 1] for at in places):
            words = words[: mark.start()] + words[mark.end():]
    return words


def acts_in_pack(pack: Path, wanted: set[str]) -> dict[str, str]:
    """The text of each wanted act as its file in a pack of current law has it, without the numbers of footnotes."""
    texts: dict[str, str] = {}
    if not wanted:
        return texts
    with tarfile.open(pack) as archive:
        for member in archive:
            found = _PACK_FILE.search(member.name)
            if not (found and member.isfile()):
                continue
            year, month, day, number = found.groups()
            for kind in ("law", "forskrift"):
                act = f"{kind}:{year}-{month}-{day}-{int(number)}"
                if act in wanted:
                    markup = archive.extractfile(member).read().decode("utf-8", "replace")
                    texts[act] = " ".join(blocks(_FOOTNOTE_NUMBER.sub("", markup)))
    return texts


def place_of(document: str, sections: list[Mapping[str, Any]]) -> tuple[str, str] | None:
    """(section id, words) for the first section that says it repeals the document whole."""
    for section in sections:
        blocks = [line.strip() for line in (section["text"] or "").split("\n") if line.strip()]
        for found, words in said_in(blocks):
            if found == document:
                return section["id"], whole_words("\n".join(blocks), words)
    return None


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"]: r for r in build.rows("document")}
    stated = sorted({r["to_document_id"] for r in build.rows("form_link") if r["to_document_id"] and not r["in_build"]})
    said: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for repeal in _lines(Path(build.input(INPUT).path)):
        said[repeal["document"]].append(repeal)
    acts = {r["act"] for document in stated for r in said.get(document, [])}
    sections: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for section in build.rows("section"):
        if section["document_id"] in acts and section["text"] and "pphev" in section["text"]:
            sections[section["document_id"]].append(section)

    rows = []
    for document in stated:
        if not _NUMBERED.match(document):
            continue
        found = []
        for repeal in said.get(document, []):
            act = documents.get(repeal["act"])
            if act and act["in_force_state"] == "not_in_force":
                continue
            found.append((repeal, act, place_of(document, sections[repeal["act"]])))
        if not found:
            continue
        # Words a reader can open in current law before those that stand only in Norsk Lovtidend, and then as for outdated_reference.
        repeal, act, place = max(found, key=lambda f: (f[2] is not None, strength(f[0])))
        begins = ((act or {}).get("date_in_force_raw") or repeal["date_in_force_raw"] or "").strip()
        rows.append({"document_id": document, "act_id": repeal["act"], "act_title": (act or {}).get("title") or repeal["act_title"], "act_in_build": act is not None,
                     "section_id": place[0] if place else None, "words": place[1] if place else repeal["words"],
                     "act_in_force_on": begins if _ONE_DAY.fullmatch(begins) else None, "review_status": "unreviewed"})
    quoting = [r for r in rows if r["section_id"]]
    for name, kind in (("laws_pack", "law:"), ("regulations_pack", "forskrift:")):
        texts = acts_in_pack(Path(build.input(name).path), {r["act_id"] for r in quoting if r["act_id"].startswith(kind)})
        for row in quoting:
            if row["act_id"] in texts:
                row["words"] = as_the_act_has_it(row["words"], texts[row["act_id"]])
    build.add(FORM_BASIS_REPEAL, rows)

    build.check_none("form basis repeals: every row has the words that say it is repealed", [r["document_id"] for r in rows if not says_repealed(r)])
    build.check_none("form basis repeals: no document said to be repealed is in the build", [r["document_id"] for r in rows if r["document_id"] in documents])
    build.check_none("form basis repeals: every row is unreviewed", [r["document_id"] for r in rows if r["review_status"] != "unreviewed"])
    told = {r["document_id"] for r in rows}
    build.notes["form_basis_repeals"] = {
        "is": "found by a program; no person has reviewed them. A document without a row is not said to be repealed, and not said to be in force",
        "documents_outside_the_packs": len(stated), "with_an_act_that_repeals_them": len(rows), "with_the_words_in_current_law": sum(1 for r in rows if r["section_id"]),
        "forms": len({r["form_id"] for r in build.rows("form_link") if r["to_document_id"] in told}),
    }
