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
- an incorporation clause in the text: a paragraph of a section that says the act "gjelder som forskrift" or
  "gjelder som lov", for links that stand before those words. The paragraph is read whole, also when the acts
  stand in a list inside it.

Inside such a statement an act listed after "endret ved" is an amending act. An act is the act of its entry only
when nothing but act words ("forordning", "(EU)", "nr.", "og") and the entry's place in the Agreement stands between
the start of the entry and the link, the words of earlier links left out. Anything else in between is a title or a
description ("om utfyllende regler til direktiv …", "fastsatt i artikkel 2 i delegert forordning …"), and the act
is one the statement mentions. Both are ``names``, as is every mention anywhere
else. An EEA reference a law writes in a footnote instead of the header is ``names`` too: a footnote is not
read as a statement. A mention is a mention: ``names`` does not say the document has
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

from law_graph_agent.kept import Kept
from law_graph_agent.packs import pack_date
from law_graph_agent.parser import _article_section_id, _detect_document_kind, _detect_lov_id

from ..build import Build
from ..tables import Column, Table

# The rule that says carries_out or names (``classify``). A change to what it says is a new version (issue #289,
# core/ontology/lab/reader_rules.py), and api.EU_MEASURED says which version was measured. Version 1 is commit b9df1a6.
METHOD = "eu_act_by_place_of_link"
METHOD_VERSION = 2

INPUTS = ("laws_pack", "regulations_pack")
WELL_FORMED = re.compile(r"^[0-9ec]\d{4}[a-z]{1,2}\d{4}(?:r\(\d+\))?$", re.IGNORECASE)
INCORPORATES = re.compile(r"gjelder\s+som\s+(?:norsk\s+)?(?:forskrift|lov)\b", re.IGNORECASE)
AMENDED_BY = re.compile(r"\bendr[ae]t\s+(?:ved|av)\b|\bmed\s+endring(?:er|ar)?\b", re.IGNORECASE)
# Where a new entry of the Agreement starts: "vedlegg XIII", or "nr. 24c" (not the "nr. 1331/2008" of an act).
ENTRY_START = re.compile(r"\b(?i:vedlegg)\s+[IVXLC]+\b|(?:\b|(?<=[IVXLC]))(?i:nr)\.\s*\d+(?:\.\d+)*[a-zæøå]*(?![\w/])(?:\s[a-zæøå]{1,2}(?=\s*\())?")
# The words an act is written with, and the words that say where in the Agreement an entry stands. An act is the act
# of its entry only when nothing else stands between the start of the entry and the link (the words of earlier links
# left out). Anything else in between is a title or a description, and the act is one the statement names.
ACT_WORDS = (r"(?:europaparlamentets?-?\s*og\s*råds|europaparlaments-?|kommisjons|kommisjonens|rådets|råds|delegerte?|gjennomførings|"
             r"(?:[RK]|EP)?(?:dir|fo|vedtak|besl)\.?(?=\s|$)|"
             r"forordning(?:a|en|ene|er)?|direktiv(?:et|ene|er)?|vedtak(?:et|ene)?|beslutning(?:en|ene|er)?|avgjørelse(?:n|ne|r)?|avgjerd(?:a|er)?|"
             r"rekommandasjon(?:en|ene|er)?|tilråding(?:a|ar)?|rammebeslutning|tilhørende|"
             r"\(?(?:EU|EF|EØF|Euratom)(?:[,/]\s*Euratom)?\)?|nr\.|og|samt|,|;|:|–|-|\(|\)|\s)")
PLACE_WORDS = r"(?:kap(?:ittel)?\.?|del|punkt|pkt\.?|avsnitt|protokoll|(?-i:[IVXLC]+)\b|\d+(?:\.\d+)*[a-zæøå]{0,6}\b\.?)"
ONLY_ACT_WORDS = re.compile(rf"^(?:{ACT_WORDS}|{PLACE_WORDS})*$", re.IGNORECASE)
STATEMENT_ENDED = re.compile(r"\.\s+(?:Endr[ae]t|Rettet|Rettelser|Opphevet|Tilføyd|Kunngjort|Fremmet|Se|Jf)\b")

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


class _Layout:
    """The text of one container and where each EU link stands in it. Made once per container, in one pass."""

    def __init__(self, container: Tag) -> None:
        parts: list[str] = []
        length = 0
        self.start: dict[int, int] = {}       # link -> where its words begin in the text
        self.end: dict[int, int] = {}         # link -> where its words end
        self.item_start: dict[int, int] = {}  # link -> where the list element it stands in begins, 0 when in none
        self.list_start: dict[int, int] = {}  # link -> where the list that element belongs to begins
        self.order: list[int] = []
        open_links: list[tuple[Tag, int]] = []
        item_starts: dict[int, int] = {}
        for node in container.descendants:
            if isinstance(node, Tag):
                if node.name in ("li", "ul", "ol"):
                    item_starts[id(node)] = length
                if _is_eu_link(node):
                    self.start[id(node)] = length
                    self.end[id(node)] = length + len(node.get_text())
                    item = node.find_parent("li")
                    self.item_start[id(node)] = item_starts.get(id(item), 0) if item is not None else 0
                    holder = item.find_parent(("ul", "ol")) if item is not None else None
                    self.list_start[id(node)] = item_starts.get(id(holder), 0) if holder is not None else 0
                    self.order.append(id(node))
                continue
            text = str(node)
            parts.append(text)
            length += len(text)
        del open_links
        self.text = "".join(parts)


def _in_statement(layout: _Layout, link: Tag, begin: int = 0) -> str:
    """For a link inside a statement that an act is carried out: is this the act, an amending act, or another act named.

    ``begin`` is where the statement starts in the container's text. An entry of the statement starts at the
    last "vedlegg XIII" or "nr. 24c" before the link, or at the list element the link stands in, whichever is
    later: "endret ved" in one entry or list element says nothing about the next.
    """
    start = layout.start[id(link)]
    marks = [m.end() for m in ENTRY_START.finditer(layout.text, begin, start)]
    entry_start = max(begin, marks[-1] if marks else begin)
    item = layout.item_start[id(link)]
    if item > entry_start:
        # The link stands in a list element. What the words before the list say holds for every element:
        # "forordning A, som endret ved" followed by a list makes each listed act an amending act.
        before_list = [m for m in marks if m <= layout.list_start[id(link)]]
        intro = layout.text[max(begin, before_list[-1] if before_list else begin):layout.list_start[id(link)]]
        if AMENDED_BY.search(intro):
            return "amending_act"
        entry_start = item
    entry = layout.text[entry_start:start]
    if AMENDED_BY.search(entry):
        return "amending_act"
    # The entry without the words of the links before this one: "forordning A og forordning B" leaves "forordning og
    # forordning", which is only act words, so B is an act of the entry like A. "forordning A om utfyllende regler til
    # direktiv B og forordning C" leaves a title, so B and C are acts the statement names.
    pieces: list[str] = []
    at = entry_start
    for other in layout.order:
        if layout.end[other] <= entry_start or layout.start[other] >= start:
            continue
        pieces.append(layout.text[at:max(at, layout.start[other])])
        at = max(at, layout.end[other])
    pieces.append(layout.text[at:start])
    between = " ".join(pieces).strip()
    # "(forordning A om …, samt tilhørende forordning B og forordning C)": what follows "samt tilhørende" is listed
    # beside A, whatever A's title said before it.
    beside = re.split(r"\bsamt\s+tilhørende\b", between, flags=re.IGNORECASE)
    if ONLY_ACT_WORDS.match(between) or (len(beside) > 1 and ONLY_ACT_WORDS.match(beside[-1].strip())):
        return "the_act"
    # "Direktivene i vedlegg XX om utslipp av farlige stoffer til vann (direktiv A, direktiv B, …": the entry says what
    # its acts are about and then lists them in brackets. That holds only when no act stands before the bracket; with one
    # before it, the bracket is that act's title ("forordning A (om … og om endring av direktiv B)").
    plain = EU_BRACKET.sub(" ", entry)
    opened = plain.rfind("(")
    if opened >= 0 and ")" not in plain[opened:]:
        before_bracket = _position_of_bracket(entry, opened)
        if not any(entry_start <= layout.start[other] < entry_start + before_bracket for other in layout.order):
            inside = _without_links(layout, entry_start + before_bracket, start)
            if ONLY_ACT_WORDS.match(inside.strip()):
                return "the_act"
    return "other_act_in_statement"


EU_BRACKET = re.compile(r"\((?:EU|EF|EØF|Euratom)(?:[,/]\s*Euratom)?\)", re.IGNORECASE)


def _position_of_bracket(entry: str, opened_in_plain: int) -> int:
    """Where in ``entry`` the bracket stands that is at ``opened_in_plain`` once "(EU)", "(EF)" are taken out."""
    plain_at = 0
    at = 0
    for match in EU_BRACKET.finditer(entry):
        gap = match.start() - at
        if plain_at + gap > opened_in_plain:
            break
        plain_at += gap + 1  # the bracket became one space
        at = match.end()
    return at + (opened_in_plain - plain_at)


def _without_links(layout: _Layout, begin: int, end: int) -> str:
    pieces: list[str] = []
    at = begin
    for other in layout.order:
        if layout.end[other] <= begin or layout.start[other] >= end:
            continue
        pieces.append(layout.text[at:max(at, layout.start[other])])
        at = max(at, layout.end[other])
    pieces.append(layout.text[at:end])
    return " ".join(pieces)


def _top_paragraph(link: Tag) -> Tag | None:
    """The paragraph of the section the link stands in: the child of the legal article that holds it.

    An incorporation clause may be written as a list, with each act in its own list element and "gjelder som
    forskrift" after the list. The clause is the whole paragraph, so that is what is read, not the list element.
    """
    article = link.find_parent("article", class_="legalArticle")
    if article is None:
        return link.find_parent(lambda tag: tag.name in ("article", "td", "li", "p", "div"))
    node: Tag = link
    while node.parent is not None and node.parent is not article:
        node = node.parent
    return node if node is not link else article


def classify(link: Tag, layouts: dict[int, _Layout] | None = None) -> tuple[str, str, str]:
    """(stands_in, relation, basis) for one link."""
    layouts = layouts if layouts is not None else {}

    def layout_of(container: Tag) -> _Layout:
        if id(container) not in layouts:
            layouts[id(container)] = _Layout(container)
        return layouts[id(container)]

    header = link.find_parent("header")
    if header is not None:
        field = link.find_parent("dd")
        name = " ".join(field.get("class") or []) if field is not None else "unknown"
        stands_in = f"header:{name}"
        if field is None:
            return stands_in, "names", "header_other"
        layout = layout_of(field)
        begin = 0
        if name != "eeaReferences":
            # A regulation's header note is one run of sentences: the legal basis, then "EØS-henvisninger: EØS-avtalen
            # vedlegg … (…)", then the list of changes. The statement runs from the last "EØS-avtalen" to its closing
            # full stop; "kap. II" and "nr. 31o" inside it are not sentence ends.
            begin = layout.text.rfind("EØS-avtal", 0, layout.start[id(link)])
            if begin < 0 or STATEMENT_ENDED.search(layout.text, begin, layout.start[id(link)]):
                return stands_in, "names", "header_other"
        role = _in_statement(layout, link, begin)
        return (stands_in, "carries_out", "header_eea_reference") if role == "the_act" else (stands_in, "names", role)
    nearest = link.find_parent(lambda tag: tag.name in ("article", "td", "li", "p", "div"))
    kind = " ".join(nearest.get("class") or []) if nearest is not None else ""
    stands_in = f"text:{kind or 'unmarked'}"
    if link.find_parent(class_="footnote") is not None:
        return stands_in, "names", "footnote"
    if link.find_parent(class_="changesToParent") is not None:
        return stands_in, "names", "note_on_changes"
    container = _top_paragraph(link)
    if container is None or "legalArticle" in (container.get("class") or []) or "legalArticleHeader" in (container.get("class") or []):
        return stands_in, "names", "text"
    layout = layout_of(container)
    clause = INCORPORATES.search(layout.text)
    if not clause or "EØS-avtal" not in layout.text:
        return stands_in, "names", "text"
    if layout.start[id(link)] > clause.start():
        return stands_in, "names", "text"  # the link stands after "gjelder som …"
    role = _in_statement(layout, link)
    return (stands_in, "carries_out", "incorporation_clause") if role == "the_act" else (stands_in, "names", role)


def mentions_in(name: str, html: str) -> list[dict[str, Any]]:
    if 'href="eu/' not in html:
        return []
    soup = BeautifulSoup(html, "lxml")
    lov_id = _detect_lov_id(soup, source_hint=name)
    kind = _detect_document_kind(soup, source_hint=name)
    document_id = f"forskrift:{lov_id}" if kind == "forskrift" else f"law:{lov_id}"
    rows = []
    layouts: dict[int, _Layout] = {}
    for ordinal, link in enumerate((a for a in soup.find_all("a") if str(a.get("href") or "").startswith("eu/")), start=1):
        href = str(link["href"])
        act, _, part = href[3:].partition("/")
        article = link.find_parent("article", class_="legalArticle")
        stands_in, relation, basis = classify(link, layouts)
        rows.append({
            "id": f"{document_id}#{ordinal}", "document_id": document_id,
            "section_id": _article_section_id(article, lov_id) if article is not None and (article.get("id") or article.get("data-name")) else None,
            "anchor": article.get("id") if article is not None else None, "ordinal": ordinal, "href": href, "act": act,
            "act_well_formed": bool(WELL_FORMED.match(act.rstrip("*"))) , "starred": act.endswith("*"), "part": part or None,
            "stands_in": stands_in, "relation": relation, "basis": basis,
        })
    return rows


def _in_file(item: tuple[str, str]) -> tuple[int, list[dict[str, Any]]]:
    """How many links to an EU act the file has, and the mentions read from it."""
    name, html = item
    return len(re.findall(r'href="eu/', html)), mentions_in(name, html)


def run(build: Build, options: Mapping[str, Any]) -> None:
    rows: list[dict[str, Any]] = []
    links_in_files = 0
    files_with_links: Counter[str] = Counter()
    for name in INPUTS:
        # When Lovdata last changed the pack is read from the pack: the time of its newest file.
        build.state(name, as_of=pack_date(Path(build.input(name).path)))
        # What was found in a file is kept for the next build where OGL_KEPT_DIR says so (law_graph_agent.kept).
        for links, found in Kept.from_environment(f"eu-acts-{name.replace('_', '-')}", [Path(__file__)]).each(_members(Path(build.input(name).path)), _in_file):
            links_in_files += links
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
