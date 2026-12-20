"""EU acts that Norwegian laws and regulations name, read from the links in Lovdata's packs (issue #118).

Lovdata writes a link to an EU act as ``<a href="eu/32019r0621">``. The first part after ``eu/`` is the act's
number in EUR-Lex (CELEX) as Lovdata writes it. It is taken from the link and never from the words around it.

**What a mention is.** One ``<a>`` element whose ``href`` starts with ``eu/``, wherever it stands in the file:
header, section text, footnote, a note on changes, reproduced text of an act. The same act linked twice in a
section is two mentions. Nothing is merged: ``32019r0628*`` is not ``32019r0628``.

**"Carries out" and "names".** A mention says ``carries_out`` only in two places, and only for the act a
statement is about:

- the header's EEA reference: the field ``eeaReferences`` of a law, or the sentence of a regulation's header
  note that names "EØS-avtalen";
- an incorporation clause in the text: a paragraph that says the act "gjelder som forskrift" or "gjelder som
  lov", for links that stand before those words.

Inside such a statement an act listed after "endret ved" is an amending act, and an act that follows other
words than a plain list ("med utfyllende bestemmelser til …") is another act the statement mentions. Both are
``names``, as is every mention anywhere else. A mention is a mention: ``names`` does not say the document has
nothing to do with the act, and ``carries_out`` is the document's own statement, not a check against the EEA
Agreement.
"""

from __future__ import annotations

import re
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from bs4.element import Tag

from law_graph_agent.packs import pack_date
from law_graph_agent.parser import _article_section_id, _detect_document_kind, _detect_lov_id

from ..build import Build
from ..tables import Column, Table

INPUTS = ("laws_pack", "regulations_pack")
WELL_FORMED = re.compile(r"^[0-9ec]\d{4}[a-z]{1,2}\d{4}(?:r\(\d+\))?$", re.IGNORECASE)
INCORPORATES = re.compile(r"gjelder\s+som\s+(?:norsk\s+)?(?:forskrift|lov)\b", re.IGNORECASE)
AMENDED_BY = re.compile(r"\bendr[ae]t\s+(?:ved|av)\b", re.IGNORECASE)
# Where a new entry of the Agreement starts: "vedlegg XIII", or "nr. 24c" (not the "nr. 1331/2008" of an act).
ENTRY_START = re.compile(r"\bvedlegg\s+[IVXLC]+\b|\bnr\.\s*\d+[a-zæøå]*(?![\w/])", re.IGNORECASE)
ACT_WORDS = (r"(?:europaparlaments-\s*og\s*råds|kommisjons|kommisjonens|rådets|råds|delegert|gjennomførings|"
             r"(?:[RK]|EP)?(?:dir|fo|vedtak|besl)\.?(?=\s)|\d+\.(?=\s)|"
             r"forordning|forordningene|direktiv|direktivene|vedtak|beslutning|avgjørelse|rekommandasjon|rammebeslutning|"
             r"\((?:EU|EF|EØF|Euratom)(?:,\s*Euratom)?\)|nr\.|og|samt|,|\(|\)|\s)+")
STATEMENT_ENDED = re.compile(r"\.\s+(?:Endr[ae]t|Rettet|Opphevet|Tilføyd|Kunngjort|Jf)\b")
PLAIN_LIST = re.compile(rf"^{ACT_WORDS}$|^$", re.IGNORECASE)

MENTION = Table(
    name="eu_act_mention", sources=INPUTS,
    description="One link to an EU act in a law or regulation, as Lovdata's pack has it. One row per link element.",
    key=("id",), indexes=(("document_id", "id"), ("act", "id"), ("section_id",)),
    columns=(
        Column("id", nullable=False, description="{document id}#{place in the file, counted from 1}"),
        Column("document_id", nullable=False), Column("section_id", description="the section the link stands in, when it is a row of section"),
        Column("anchor", description="the id of the article the link stands in, as the pack writes it"),
        Column("ordinal", "integer", nullable=False),
        Column("href", nullable=False, description="the link as written"),
        Column("act", nullable=False, description="the part of the link that names the act, as written (CELEX)"),
        Column("act_well_formed", "boolean", nullable=False, description="false when the number is not shaped as a CELEX number; it is kept as written"),
        Column("starred", "boolean", nullable=False, description="the link ends in *; not merged with the same number without it"),
        Column("part", description="what follows the act in the link: an article, an annex"),
        Column("stands_in", nullable=False, description="header:{field}, or text:{kind of paragraph}"),
        Column("relation", nullable=False, description="carries_out or names"),
        Column("basis", nullable=False, description="why: header_eea_reference, incorporation_clause, amending_act, other_act_in_statement, "
                                                    "header_other, footnote, note_on_changes, text"),
    ))

PAIR = Table(
    name="eu_act_document", sources=INPUTS,
    description="One row per EU act and document that links it, with how many links and whether any says carries_out.",
    key=("act", "document_id"), indexes=(("document_id", "act"),),
    columns=(Column("act", nullable=False), Column("document_id", nullable=False), Column("mentions", "integer", nullable=False),
             Column("carries_out", "integer", nullable=False, description="mentions with relation carries_out"),
             Column("names", "integer", nullable=False)))

TABLES = (MENTION, PAIR)


def _members(pack: Path) -> Iterator[tuple[str, str]]:
    with tarfile.open(pack, "r:bz2") as archive:
        for member in archive:
            if member.isfile() and member.name.lower().endswith(".xml"):
                handle = archive.extractfile(member)
                if handle is not None:
                    yield member.name, handle.read().decode("utf-8", errors="replace")


def _is_eu_link(node: Any) -> bool:
    return isinstance(node, Tag) and node.name == "a" and str(node.get("href") or "").startswith("eu/")


def _text_before(container: Tag, link: Tag) -> tuple[str, str, bool]:
    """The container's text up to the link; the text between the EU link before this one and this one; whether this is the first."""
    before: list[str] = []
    gap: list[str] = []
    first = True
    for node in container.descendants:
        if node is link:
            break
        if _is_eu_link(node):
            first, gap = False, []
            continue
        if isinstance(node, Tag):
            continue
        before.append(str(node))
        if not any(_is_eu_link(parent) for parent in node.parents):  # the words of an earlier link are not part of the gap
            gap.append(str(node))
    return "".join(before), "".join(gap), first


def _in_statement(before: str, gap: str, first: bool) -> str:
    """For a link inside a statement that an act is carried out: is this the act, an amending act, or another act named."""
    starts = list(ENTRY_START.finditer(before))
    entry = before[starts[-1].end():] if starts else before
    if AMENDED_BY.search(entry):
        return "amending_act"
    if first or len(entry) < len(gap):  # the first link of the statement, or of a new entry of the Agreement
        return "the_act"
    return "the_act" if PLAIN_LIST.match(gap.strip()) else "other_act_in_statement"


def classify(link: Tag) -> tuple[str, str, str]:
    """(stands_in, relation, basis) for one link."""
    header = link.find_parent("header")
    if header is not None:
        field = link.find_parent("dd")
        name = " ".join(field.get("class") or []) if field is not None else "unknown"
        stands_in = f"header:{name}"
        if field is None:
            return stands_in, "names", "header_other"
        before, gap, first = _text_before(field, link)
        if name != "eeaReferences":
            # A regulation's header note is one run of sentences: the legal basis, then "EØS-henvisninger: EØS-avtalen
            # vedlegg … (…)", then the list of changes. The statement runs from the last "EØS-avtalen" to its closing
            # full stop; "kap. II" and "nr. 31o" inside it are not sentence ends.
            start = before.rfind("EØS-avtal")
            if start < 0 or STATEMENT_ENDED.search(before[start:]):
                return stands_in, "names", "header_other"
            before = before[start:]
        role = _in_statement(before, gap, first)
        return (stands_in, "carries_out", "header_eea_reference") if role == "the_act" else (stands_in, "names", role)
    container = link.find_parent(lambda tag: tag.name in ("article", "td", "li", "p", "div"))
    kind = " ".join(container.get("class") or []) if container is not None else ""
    stands_in = f"text:{kind or 'unmarked'}"
    if link.find_parent(class_="footnote") is not None:
        return stands_in, "names", "footnote"
    if link.find_parent(class_="changesToParent") is not None:
        return stands_in, "names", "note_on_changes"
    if container is None or "legalArticle" in (container.get("class") or []):
        return stands_in, "names", "text"
    text = container.get_text()
    clause = INCORPORATES.search(text)
    if not clause or "EØS-avtal" not in text:
        return stands_in, "names", "text"
    before, gap, first = _text_before(container, link)
    if len(before) > clause.start():
        return stands_in, "names", "text"  # the link stands after "gjelder som …"
    role = _in_statement(before, gap, first)
    return (stands_in, "carries_out", "incorporation_clause") if role == "the_act" else (stands_in, "names", role)


def mentions_in(name: str, html: str) -> list[dict[str, Any]]:
    if 'href="eu/' not in html:
        return []
    soup = BeautifulSoup(html, "lxml")
    lov_id = _detect_lov_id(soup, source_hint=name)
    kind = _detect_document_kind(soup, source_hint=name)
    document_id = f"forskrift:{lov_id}" if kind == "forskrift" else f"law:{lov_id}"
    rows = []
    for ordinal, link in enumerate((a for a in soup.find_all("a") if str(a.get("href") or "").startswith("eu/")), start=1):
        href = str(link["href"])
        act, _, part = href[3:].partition("/")
        article = link.find_parent("article", class_="legalArticle")
        stands_in, relation, basis = classify(link)
        rows.append({
            "id": f"{document_id}#{ordinal}", "document_id": document_id,
            "section_id": _article_section_id(article, lov_id) if article is not None and (article.get("id") or article.get("data-name")) else None,
            "anchor": article.get("id") if article is not None else None, "ordinal": ordinal, "href": href, "act": act,
            "act_well_formed": bool(WELL_FORMED.match(act.rstrip("*"))) , "starred": act.endswith("*"), "part": part or None,
            "stands_in": stands_in, "relation": relation, "basis": basis,
        })
    return rows


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows: list[dict[str, Any]] = []
    links_in_files = 0
    files_with_links: Counter[str] = Counter()
    for name in INPUTS:
        # When Lovdata last changed the pack is read from the pack: the time of its newest file.
        build.state(name, as_of=pack_date(Path(build.input(name).path)))
        for member, html in _members(Path(build.input(name).path)):
            found = mentions_in(member, html)
            links_in_files += len(re.findall(r'href="eu/', html))
            if found:
                files_with_links[name] += 1
            rows.extend(found)
    documents = {r["id"] for r in build.rows("document")}
    sections = {r["id"] for r in build.rows("section")}
    for row in rows:
        if row["section_id"] not in sections:
            row["section_id"] = None  # the article has no section row (it has no number); the anchor is kept
    pairs: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    for row in rows:
        pairs[(row["act"], row["document_id"])][row["relation"]] += 1
    build.add(MENTION, rows)
    build.add(PAIR, ({"act": act, "document_id": document, "mentions": sum(count.values()), "carries_out": count["carries_out"],
                      "names": count["names"]} for (act, document), count in pairs.items()))
    left_out = sorted({r["document_id"] for r in rows} - documents)
    build.check("euacts: every link to an EU act in the packs is a row", len(rows) == links_in_files, f"{len(rows)} rows, {links_in_files} links in the files")
    build.check_none("euacts: every mention stands in a document that is a row", left_out)
    build.check("euacts: acts per document and documents per act are the same pairs",
                sum(p["mentions"] for p in build.rows("eu_act_document")) == len(rows))
    build.notes["eu_acts"] = {
        "mentions": len(rows), "files_with_a_link": dict(files_with_links),
        "acts_as_written": len({r["act"] for r in rows}), "acts_not_well_formed": len({r["act"] for r in rows if not r["act_well_formed"]}),
        "by_relation": dict(Counter(r["relation"] for r in rows)), "by_basis": dict(Counter(r["basis"] for r in rows)),
        "in_a_header": sum(1 for r in rows if r["stands_in"].startswith("header:")),
        "how_a_link_is_counted": "one row per <a> element whose href starts with eu/, wherever it stands; repeats and footnotes count; "
                                 "a * at the end of a link is kept and the act is not merged with the same number without it",
    }
