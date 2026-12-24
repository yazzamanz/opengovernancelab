"""One EU act's page to its recitals, articles and the headings of its annexes. Pure functions, no network.

The Publications Office has the acts in three layouts. ``oj``: paragraphs with classes named ``oj-...`` and, as a rule, a box with
an id for each recital and article. ``old``: the same classes without the prefix, and no boxes. ``plain``: paragraphs with no class
at all, where only the words tell what a paragraph is. The first two are read by what the source has marked; the third by rules on
the words, which can be wrong, so a title or a heading there is this reader's finding and not the source's mark.

**What is kept.** Recitals, articles (number, title, the headings they stand under, text) and the headings of the annexes. Numbering
and line breaks are kept. **What is not.** The citations ("Having regard to"), footnotes and their marks, the page header, the text of
the annexes, and everything from "Done at" on, so no signatory is named. An image, most often a formula, becomes ``IMAGE``.

An article quoted inside another ("Article 5 is replaced by the following: ‘Article 5 ...’") stays in the text of the one that quotes it.
``parts_not_read`` counts the paragraphs of the main body that no rule placed. When neither an article nor a formula of adoption
("HAS ADOPTED THIS DIRECTIVE") is found, nothing is kept and ``text_read`` is false.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from html import unescape
from typing import Any, NamedTuple

from lxml import html

PARSER_VERSION = 1  # raise it when a page would be read differently; acts read by an older one are then read again
IMAGE = "[image not shown]"
MOST_MARKER = 14  # letters in the cell with a point's number; a longer first cell is a cell of a real table
MOST_TITLE = 200

SUPER = str.maketrans("0123456789+-–−", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁻")
SUB = str.maketrans("0123456789+-–−", "₀₁₂₃₄₅₆₇₈₉₊₋₋₋")
SMALL = re.compile(r"[0-9+\-–−]+")
CUT = "\x00"  # where a footnote mark stood

FORMULA = re.compile(r"^(?:THE [A-Z ,]+ )?(?:HA(?:S|VE)(?: UNANIMOUSLY)?|HEREBY|DO(?:ES)?)\b[A-Z ,]*\b(?:ADOPTS?|ADOPTED|DECIDE[SD]?|RECOMMENDS?|RECOMMENDED|AGREED|DIRECTS?|LAYS?)\b", re.I)
ENDS = re.compile(r"^\W*Done\s?,? (?:at|in)\b\s*(?:[A-Z]|the |[.,]|$)|^(?:For|By) the (?:Commission|Council|European Parliament|High Authority)\W*$|^The President\W*$", re.I)
SIGNED = re.compile(r"\s*\bDone\s?,? (?:at|in) [A-Z][\w ]+,? (?:on |this )?(?:the )?\d{1,2}\b.*$", re.S)  # in the middle of a paragraph; names come after it
QUOTES = "\"'‘“«„`´"
CLOSERS = "\"'’”»`"
CLOSED = re.compile(rf"[{CLOSERS}]\s*[.;,)]*(?:\s+(?:and|or))?\s*[.;,]?$")
ARTICLE = re.compile(rf"^(?P<quote>[{QUOTES}]+\s*)?(?:Article|ARTICLE|Aricle|Art\.)\s*(?P<number>\d+(?:\s?[a-z]{{1,3}}(?![\w]))?|[IVX]+(?![\w])|One\b|ONE\b|l(?=\s*$))\s*(?:[.:](?!\d))?\s*(?P<rest>.*)$", re.S)
SOLE = re.compile(rf"^(?:Sole|Single|Only)\s+Article\b\s*[.:]?\s*(?P<rest>.*)$", re.I | re.S)
LEVELS = {"part": 1, "title": 2, "chapter": 3, "section": 4, "subsection": 5, "sub-section": 5}
SECTION = re.compile(r"^(?P<word>PART|TITLE|CHAPTER|SECTION|SUBSECTION|SUB-SECTION)\s+(?:[IVXLC]+|\d+|[A-Z]|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN)\s?[a-zA-Z]?\b(?!\s*(?:of|shall|and|to|is)\b)", re.I)
ANNEX = re.compile(r"^(?:ANNEX(?:ES|E)?|Annex(?:es|e)?|APPENDIX|Appendix)\b(?:\s*(?:[IVXLC]+|\d+|[A-Z])(?:\s?[a-zA-Z])?\b)?")
NUMBERED = re.compile(r"^\((\d+[a-z]?)\)\s*(.*)$", re.S)
DOTTED = re.compile(r"^(\d+)\.\s+(.*)$", re.S)
MARKER = re.compile(r"^(?:\d+[.)]|\(|[-–—•]|[a-z]\))")
IN_LINE = re.compile(r"(?:(?<=[:;.,])|(?<=[:;.,] or)|(?<=[:;.,] and))\s{2,}(?=(?:\d+\.|\((?:[a-z]{1,4}|\d+)\)|[-–—])\s+\S)")
CONTENTS = re.compile(r"^(?:TABLE OF )?CONTENTS?$", re.I)
JOINED = (  # places in an old page where one paragraph holds two things
    re.compile(r"(?<=[;,.:])\s*(?=(?:Whereas|Having regard)\b)"),
    re.compile(r"(?<=[.;:])\s*(?=(?:Article|ARTICLE) \d+[a-z]?$)"),
    re.compile(r"(?:(?<=DIRECTIVE:)|(?<=REGULATION:)|(?<=DECISION:)|(?<=FOLLOWS:))\s*(?=(?:Article|ARTICLE|TITLE|CHAPTER|PART) )"),
)
NOTE = re.compile(r"^\(?(?:\d+|[;*])\)?\s*(?:OJ\b|O\.J\.|Official Journal\b|See\b.*\bOJ\b|Opinion (?:delivered|of)\b)|^(?:and )?OJ No [LC] \d+, \d+\. ?\d+\. ?\d{4}(?:, p\. \d+)?[.;]?(?: and)?$")
MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"


class Event(NamedTuple):
    """One thing on the page, in its order. ``kind``: title, text, article, article-title, section, section-title, box, recital, annex, end."""

    kind: str
    lines: list[str]
    boxed: bool = False  # it stands in a table, so an article heading in it is quoted


class LayoutUnknown(ValueError):
    """The page has none of the three layouts."""


def layout_of(markup: str) -> str:
    if re.search(r'class="oj-(?:normal|doc-ti|ti-art)', markup):
        return "oj"
    if re.search(r'class="(?:normal|doc-ti|ti-art)', markup):
        return "old"
    if re.search(r"<TXT_TE>|id=\"TexteOnly\"", markup, re.I):
        return "plain"
    raise LayoutUnknown("no layout this reader knows")


def _classes(node: Any) -> set[str]:
    return {c.removeprefix("oj-") for c in (node.get("class") or "").split()}


def _flat(node: Any) -> str:
    """The text of one paragraph. Footnote marks are cut, a raised or lowered number keeps its place."""
    out: list[str] = []

    def walk(n: Any) -> None:
        if not isinstance(n.tag, str):
            return
        if n.tag == "a" and (n.get("href") or "").startswith("#ntr"):
            out.append(CUT)
            return
        if n.tag == "img":
            out.append(IMAGE)
            return
        if n.tag == "br":
            out.append("\n")
            return
        classes = _classes(n)
        if n.tag in ("sup", "sub") or classes & {"super", "sub"}:
            text = "".join(n.itertext()).strip()
            if not n.xpath(".//a|.//img"):
                table = SUPER if n.tag == "sup" or "super" in classes else SUB
                out.append(text.translate(table) if SMALL.fullmatch(text) else text)
                return
        out.append(n.text or "")
        for child in n:
            walk(child)
            out.append(child.tail or "")

    walk(node)
    text = re.sub(rf"\s*\(\s*{CUT}\s*\)|\s*{CUT}", "", "".join(out))
    return "\n".join(line for part in text.split("\n") if (line := re.sub(r"\s+", " ", part.replace("\xad", "")).strip()))


def _paragraph(node: Any) -> str:
    # a line break in the source file is not one on the page; only <br> is, and _flat has made that a "\n" of its own
    for n in node.iter():
        if isinstance(n.tag, str):
            n.text = re.sub(r"\s+", " ", n.text) if n.text else n.text
        if n is not node and n.tail:
            n.tail = re.sub(r"\s+", " ", n.tail)
    return _flat(node)


def _rows(table: Any) -> Iterator[list[Any]]:
    for row in table.xpath("./tr|./tbody/tr|./thead/tr|./tfoot/tr"):
        yield row.xpath("./td|./th")


def _lines(node: Any) -> list[str]:
    """What stands in a box, as lines. A row whose first cells only hold a number becomes "(a) text"; other rows have " | " between the cells."""
    if not isinstance(node.tag, str) or node.tag in ("hr", "col", "colgroup", "style", "script"):
        return []
    classes = _classes(node)
    if classes & {"note", "signatory"} or any(c.startswith("hd-") for c in classes):
        return []
    if node.tag == "p":
        return [line for line in _paragraph(node).split("\n") if line]
    if node.tag == "table":
        out: list[str] = []
        for cells in _rows(node):
            held = [_lines(c) for c in cells]
            held = [h for h in held if h]
            if not held:
                continue
            *firsts, last = held
            if firsts and all(len(f) == 1 and len(f[0]) <= MOST_MARKER for f in firsts) and "table" not in classes and len(cells) <= 4:
                out.append(" ".join([*(f[0] for f in firsts), last[0]]))
                out += last[1:]
            elif not firsts:
                out += last
            else:
                out.append(" | ".join(" ".join(h) for h in held))
        return out
    out = [t] if (t := re.sub(r"\s+", " ", node.text or "").strip()) else []
    if node.tag == "img":
        return [IMAGE]
    if node.tag in ("span", "a", "i", "b", "em", "strong"):
        return [line for line in _paragraph(node).split("\n") if line]
    for child in node:
        out += _lines(child)
        if tail := re.sub(r"\s+", " ", child.tail or "").strip():
            out.append(tail)
    return out


def _one(node: Any) -> str:
    return " ".join(_lines(node))


def _marked_events(body: Any) -> Iterator[Event]:
    """The events of a page with classes, ``oj`` or ``old``."""
    after_the_act = False
    for node in _marked_nodes(body):
        if isinstance(node, str):
            yield Event("text", [node])
            continue
        classes, ident = _classes(node), node.get("id") or ""
        if node.tag == "hr":
            after_the_act = after_the_act or "doc-sep" in classes
        elif node.tag == "div" and re.match(r"anx_", ident):
            heads = [_one(p) for p in node.xpath("./p|./div/p") if _classes(p) & {"doc-ti", "ti-grseq-1", "ti-annotation"}][:2]
            first = [_one(p) for p in node.xpath("./p|./div/p") if "doc-ti" in _classes(p)]
            yield Event("annex", [" ".join(h for h in (first[:2] if len(first) > 1 else heads) if h)])
        elif node.tag == "div" and ident.startswith("rct_"):
            yield Event("recital", _lines(node))
        elif node.tag == "div" and ident.startswith("art_"):
            yield Event("box", [], False)
            yield from _article_box(node)
        elif node.tag == "table":
            if not node.xpath(".//p[contains(@class,'hd-')]") and (lines := _lines(node)):
                yield Event("text", lines, True)
        elif node.tag == "p":
            if classes & {"note", "signatory"} or any(c.startswith("hd-") for c in classes):
                continue
            lines = _lines(node)
            if not lines:
                continue
            if "doc-ti" in classes:
                yield Event("annex-part" if after_the_act else "title", lines)
            elif "ti-art" in classes:
                yield Event("article", lines)
            elif "sti-art" in classes:
                yield Event("article-title", lines)
            elif "ti-section-1" in classes:
                yield Event("section", lines)
            elif "ti-section-2" in classes:
                yield Event("section-title", lines)
            elif any(c.startswith("ti-grseq") for c in classes):
                yield Event("group", lines)
            else:
                yield Event("text", lines)


def _marked_nodes(node: Any) -> Iterator[Any]:
    if text := re.sub(r"\s+", " ", node.text or "").strip():
        yield text
    for child in node:
        if isinstance(child.tag, str):
            opens = child.tag in ("div", "body", "span", "section") and not re.match(r"(?:anx|rct|art)_", child.get("id") or "") and "signatory" not in _classes(child)
            if opens:
                yield from _marked_nodes(child)
            elif child.tag not in ("div", "span"):
                yield child
            elif re.match(r"(?:anx|rct|art)_", child.get("id") or ""):
                yield child
        if tail := re.sub(r"\s+", " ", child.tail or "").strip():
            yield tail


def _article_box(node: Any) -> Iterator[Event]:
    """A box the source has marked as one article: its first heading is its own, all others in it are quoted."""
    heading = title = None
    for p in node.iter("p"):
        classes = _classes(p)
        if "ti-art" in classes and heading is None:
            heading = p
        elif "sti-art" in classes and title is None and not any(a.tag == "table" for a in p.iterancestors()) and heading is not None:
            quoted = [q for q in node.iter("p") if "ti-art" in _classes(q)][1:2]
            order = list(node.iter("p"))
            if not quoted or order.index(p) < order.index(quoted[0]):
                title = p
    yield Event("article", [_one(heading)] if heading is not None else [""])
    if title is not None:
        yield Event("article-title", [_one(title)])
    for gone in (heading, title):
        if gone is not None:
            for n in list(gone):
                gone.remove(n)
            gone.text = None
    yield Event("text", _lines(node), True)


def _plain_events(body: Any) -> Iterator[Event]:
    """The events of a page where no paragraph has a class. Every paragraph is a text; the reading finds the headings by their words."""
    for p in body.iter("p"):
        if p.xpath(".//p"):
            continue
        raw = unescape("".join(p.itertext())).replace("\xa0", " ")  # some old pages have "&gt;=" as text, escaped twice
        for part in IN_LINE.split(raw):
            for line in _apart(re.sub(r"\s+", " ", part).strip()):
                if line and not NOTE.match(line):
                    yield Event("text", [line])


def _apart(line: str) -> list[str]:
    lines = [part for part in (line[:m.start()], line[m.start():]) if part.strip()] if (m := SIGNED.search(line)) else [line]
    for joined in JOINED[1:] if NUMBERED.match(line) else JOINED:
        lines = [part for held in lines for part in joined.split(held)]
    if (m := re.match(r"(.{5,200}?) ((?:Article|ARTICLE) 1 .*)$", lines[-1])) and SECTION.match(lines[-1]):  # "TITLE I General provisions Article 1 The object of ..."
        lines[-1:] = [m[1], m[2]]
    return lines


def _without_marks(text: str, highest: int | None) -> str:
    """Cuts "(1)" after a date or an act's number, and elsewhere when the page has footnotes up to that number and the words before cannot make
    it a paragraph of an article ("Article 7 (1)"). Only for ``plain``, where nothing marks a footnote's number as one."""
    if highest is None:
        return text

    def cut(m: re.Match[str]) -> str:
        before = text[:m.start()].rstrip()
        if re.search(rf"\b{MONTH} \d{{4}}$", before) or re.search(r"\d/\d+(?:/[A-Za-z]+)?$|\bNo \d+/\d+$", before):
            return ""
        if int(m["n"]) > highest:
            return m[0]
        if re.search(r"(?:\d[a-z]?|\)|\b(?:[Aa]rticles?|[Pp]aragraphs?|[Pp]oints?|[Aa]nnex|[Ii]tems?|and|or|to|in|of|the|by|than|under|with|for|[IVX]+))[,;:]?$", before) or not before:
            return m[0]
        return ""
    return re.sub(r"\s*\((?P<n>\d{1,2})\)(?=[\s,.;:)'\"’”]|$)", cut, text)


def _number(text: str) -> tuple[int, str]:
    """An article's number as (12, "a"); (0, "") when it is not a number this reader knows."""
    text = text.strip()
    if m := re.fullmatch(r"(\d+)\s?([a-z]*)", text):
        return int(m[1]), m[2]
    if text.lower() in ("one", "l"):  # "Article l", a slip in some old pages
        return 1, ""
    values = {"I": 1, "V": 5, "X": 10}
    total = 0
    for here, after in zip(text, text[1:] + " "):
        if here not in values:
            return 0, ""
        total += -values[here] if values.get(after, 0) > values[here] else values[here]
    return total, ""


def _heading(event: Event, marked: bool) -> tuple[bool, str, str] | None:
    """(quoted, number, what follows on the same line) when the event is an article's heading."""
    if event.boxed or (marked and event.kind != "article"):
        return None
    line = event.lines[0] if event.lines else ""
    if m := SOLE.match(line):
        return (False, "", m["rest"]) if marked or len(line) < 60 or re.match(r"[A-Z1]", m["rest"]) else None
    m = ARTICLE.match(line)
    if not m:
        return None
    rest = m["rest"].strip()
    if not marked and rest and not re.match(r"[A-Z]|1\. ", rest):
        return None
    number, letter = _number(m["number"])
    return (bool(m["quote"]), f"{number}{letter}" if number else m["number"], rest)


def _own(events: list[Event], marked: bool) -> dict[int, tuple[str, str]]:
    """Which headings are the act's own articles. They run 1, 2, 3; a heading out of the run is quoted when the run goes on after it."""
    found = []
    inside = False
    for i, event in enumerate(events):
        heading = _heading(event, marked)
        if heading and not marked and not heading[2] and i + 1 < len(events) and re.match(r"(?:of|to|and|or|shall|is|are|in)\b|\(\d+\) (?:of|and|or|to)\b", events[i + 1].lines[0]):
            heading = None  # "... in accordance with / Article 2 / of Regulation (EEC) No 3118/93": a line cut in two
        if heading:
            quoted, number, rest = heading
            inside = inside or quoted
            found.append((i, number, rest, inside, quoted))
        if inside and event.lines and CLOSED.search(event.lines[-1]) and not (heading and len(event.lines[-1]) < 30 and not CLOSED.search(event.lines[-1])):
            inside = False
    own: dict[int, tuple[str, str]] = {}
    last = 0
    for place, (i, number, rest, quoted, _) in enumerate(found):
        if number == "":
            if not own:
                own[i] = ("", rest)
            continue
        if quoted:
            continue
        value, letter = _number(number)
        later = {_number(n)[0] for _, n, _, q, _ in found[place + 1:] if not q and n}
        if value == last + 1 or (letter and value == last) or (value > last and last + 1 not in later):
            own[i] = (number, rest)
            last = value
    # A quotation the page never closes hides the articles after it: one that fills a hole in the run, and has no quotation mark itself, is the act's own.
    hidden = [f for f in found if f[3] and not f[4] and f[1]]
    for i, number, rest, _, _ in hidden:
        before = [_number(own[j][0])[0] for j in own if j < i]
        after = [_number(own[j][0])[0] for j in own if j > i]
        value = _number(number)[0]
        if before and after and before[-1] == value - 1 and after[0] > value:
            own[i] = (number, rest)
            own = dict(sorted(own.items()))
    return own


def _filled(events: list[Event]) -> list[Event]:
    """A page with no marks can have "Article 10" in the middle of a paragraph. Where the run lacks a number, and just one place between its
    neighbours reads as that article's heading, the paragraph is cut there."""
    tried: set[int] = set()
    for _ in range(40):
        own = _own(events, False)
        end_of_act = next((i for i, e in enumerate(events) if i > max(own, default=0) and ENDS.match(e.lines[0])), 0)
        run = [(0, 0), *((_number(number)[0], i) for i, (number, _) in own.items())]
        run += [(run[-1][0] + 2, end_of_act)] if end_of_act and own else []
        for (a, i), (b, j) in zip(run, run[1:]):
            if b <= a + 1 or a + 1 in tried:
                continue
            tried.add(a + 1)
            place = re.compile(rf"(?:^|(?<=[.;:'’a-z]))\s*\b(?=Article {a + 1}(?:$| (?:1\. |[A-Z])))")
            hits = [(k, m.start(), m.end()) for k in range(i, j) for line in events[k].lines[:1] for m in place.finditer(line) if m.start() > 9]  # nearer the start it is a quotation mark, or a heading already
            hits = [h for h in hits if not re.search(r"\b(?:in|of|to|by|under|and|or|with|from|see)$", events[h[0]].lines[0][:h[1]])]
            if len(hits) == 1:
                k, end, begin = hits[0]
                line = events[k].lines[0]
                events = events[:k] + [Event("text", [line[:end].strip()]), Event("text", [line[begin:].strip()])] + events[k + 1:]
                break
        else:
            return events
    return events


def _is_title(text: str) -> bool:
    return len(text) <= MOST_TITLE and not re.search(r"[.;:,]$", text) and bool(re.match(rf"[A-Z{QUOTES}]", text)) and not MARKER.match(text) and not re.search(r"\bshall\b", text)


class _Reading:
    def __init__(self) -> None:
        self.recitals: list[dict[str, Any]] = []
        self.articles: list[dict[str, Any]] = []
        self.annexes: list[str] = []
        self.not_read = 0
        self.over: list[tuple[int, str]] = []  # the headings the next article stands under

    def section(self, line: str) -> None:
        m = SECTION.match(line)
        level = LEVELS[m["word"].lower()] if m else (self.over[-1][0] if self.over and self.over[-1][0] == 9 else 9)
        self.over = [o for o in self.over if o[0] < level] + [(level, line)]

    def section_title(self, line: str) -> None:
        if self.over:
            self.over[-1] = (self.over[-1][0], f"{self.over[-1][1]} {line}")
        else:
            self.over = [(9, line)]

    def article(self, number: str | None, title: str | None) -> None:
        self.articles.append({"number": number, "heading": " > ".join(o[1] for o in self.over) or None, "title": title, "text": []})


def _preamble(reading: _Reading, events: list[Event]) -> None:
    whereas = False
    in_brackets = sum(bool(NUMBERED.match(line)) for event in events if event.kind == "text" for line in event.lines) > 2
    last = 0  # recitals written "(1)" run 1, 2, 3; a number out of the run is quoted, and "2. Assessment" among them is a heading
    for event in events:
        if event.kind in ("title", "annex", "end"):
            continue
        if event.kind == "recital":
            text = "\n".join(event.lines)
            m = NUMBERED.match(text) or DOTTED.match(text)
            reading.recitals.append({"number": m[1] if m else None, "text": m[2] if m else text})
            whereas = True
            continue
        for line in event.lines:
            if re.fullmatch(r"(?:AND )?WHEREAS\s*[:,]?", line, re.I):
                whereas = True
                continue
            m = NUMBERED.match(line)
            if not m and whereas and (dotted := DOTTED.match(line)):
                if in_brackets:  # "2. ASSESSMENT", a heading, or a quoted paragraph 2 when a quotation is open
                    if reading.recitals and re.search(r"(?m)^[‘']", reading.recitals[-1]["text"]) and not re.search(r"’\W*$", reading.recitals[-1]["text"]):
                        reading.recitals[-1]["text"] += "\n" + line
                    else:
                        reading.recitals.append({"number": None, "text": line})
                    continue
                m = dotted
            own_words = bool(re.match(r"(?:\(?\d+[.)]\s*)?(?:AND )?WHEREAS\b", line, re.I))
            if m and not own_words and reading.recitals and ((NUMBERED.match(line) and last and int(re.match(r"\d+", m[1])[0]) < last) or (not last and reading.recitals[-1]["number"] is None and re.match("WHEREAS", reading.recitals[-1]["text"], re.I))):
                reading.recitals[-1]["text"] += "\n" + line
                continue
            if m and NUMBERED.match(line):
                last = int(re.match(r"\d+", m[1])[0])
            if re.match(r"(?:AND )?WHEREAS\b", line, re.I) or (m and (whereas or re.match(r"WHEREAS\b", m[2], re.I))):
                m2 = m
                if not m2 and (after := re.match(r"WHEREAS\s*:?\s*(\(\d+\)\s.*|1\.\s.*)$", line, re.I | re.S)):
                    m2 = NUMBERED.match(after[1]) or DOTTED.match(after[1])
                reading.recitals.append({"number": m2[1] if m2 else None, "text": m2[2] if m2 else line})
                whereas = True
            elif whereas and reading.recitals:
                reading.recitals[-1]["text"] += "\n" + line
            elif whereas:
                reading.recitals.append({"number": None, "text": line})


def _heads_only(events: list[Event], i: int, own: dict[int, tuple[str, str]], marked: bool) -> bool:
    """Nothing but headings stands between this event and the next article of the act's own."""
    for j in range(i + 1, min(len(events), i + 9)):
        if j in own:
            return True
        if marked and events[j].kind not in ("section", "section-title", "group", "box") and j > i + 3:
            return False
        if not marked and (len(events[j].lines[0]) > 400 or re.search(r"[;:,]$", events[j].lines[0]) or (events[j].lines[0].endswith(".") and j + 1 not in own)):
            return False
    return False


def _titles_above(events: list[Event], own: dict[int, tuple[str, str]]) -> bool:
    """Some old acts have an article's title on the line over "Article 2", not under it."""
    over = [i for i in own if i and _is_title(events[i - 1].lines[0]) and i - 1 not in own and not SECTION.match(events[i - 1].lines[0]) and not events[i - 1].lines[0].isupper()]
    under = [i for i, (_, rest) in own.items() if not rest and i + 1 < len(events) and _is_title(events[i + 1].lines[0])]
    return len(over) > 2 * len(under) and (next(iter(own)) in over or len(over) >= 0.4 * len(own))


def _body(reading: _Reading, events: list[Event], marked: bool) -> None:
    own = _own(events, marked)
    if not own:
        lines = [line for event in events for line in event.lines if event.kind != "annex"]
        if lines:
            reading.article(None, None)
            reading.articles[-1]["text"] = lines
        return
    above = not marked and _titles_above(events, own)
    begun = next(iter(own))
    listed = any(e.boxed and e.kind == "text" and re.match(r"Article \d|TITLE |CHAPTER ", e.lines[0]) for e in events[:begun] if e.lines)
    contents = 0 if listed else next((i for i, e in enumerate(events[:begun]) if e.lines and CONTENTS.match(e.lines[0])), begun)
    waiting: str | None = None  # a title that stood over the article it belongs to
    fresh = False  # the line before was an article's heading, and its title may follow
    in_section = False
    for i, event in enumerate(events):
        if i in own:
            number, rest = own[i]
            title = rest if rest and _is_title(rest) else waiting
            waiting = None
            reading.article(number or None, title if number else (title or "Sole Article"))
            if rest and title != rest:
                reading.articles[-1]["text"].append(rest)
            fresh, in_section = not rest, False
            continue
        ahead = _heads_only(events, i, own, marked)
        if event.kind == "box" or contents <= i < begun and event.kind == "text":  # a table of contents repeats the headings
            continue
        if event.kind == "article-title" and fresh and reading.articles and not reading.articles[-1]["title"]:
            reading.articles[-1]["title"] = " ".join(event.lines)
            fresh = False
            continue
        line = event.lines[0] if event.lines else ""
        if marked:
            if event.kind in ("section", "group") and line[:1] not in QUOTES and (event.kind == "section" or ahead) and ahead:
                reading.section(" ".join(event.lines))
                in_section = True
                continue
            if event.kind == "section-title" and in_section:
                reading.section_title(" ".join(event.lines))
                continue
        elif above and i + 1 in own and _is_title(line) and not SECTION.match(line):
            waiting = line
            continue
        elif not event.boxed and ahead:
            if SECTION.match(line) and len(line) < 250 and not re.search(r"[.;:,]$", line):
                reading.section(line)
                in_section = True
                continue
            if in_section and len(line) <= 400 and not re.search(r"[;:,]$", line) and (not line.endswith(".") or i + 1 in own):
                reading.section_title(line)
                continue
            if line.isupper() and len(line) > 5 and len(line) <= MOST_TITLE and not re.search(r"[.;:,]$", line) and i + 1 in own:
                reading.section(line)
                in_section = True
                continue
        if in_section or not reading.articles:
            if event.lines:
                reading.not_read += len(event.lines)
            continue
        if not marked and fresh and _is_title(line) and i + 1 < len(events) and i + 1 not in own and not events[i + 1].lines[0][:1].islower():
            reading.articles[-1]["title"] = line
            fresh = False
            continue
        fresh = False
        reading.articles[-1]["text"] += event.lines


def _after(events: list[Event], marked: bool) -> list[str]:
    """The headings of the annexes. In ``plain`` a line that is only "ANNEX I", with the next line when that reads as a title."""
    out: list[str] = []
    for i, event in enumerate(events):
        line = " ".join(event.lines)
        if event.kind == "annex":
            out.append(line or "ANNEX")
        elif (event.kind == "annex-part" or (not marked and not event.boxed)) and (m := ANNEX.match(line)):
            line = re.sub(r"\s*\.{4,}\s*\d*$", "", line)  # a line of a table of contents: "Appendix 2 Arrangement of tyre markings .......... 18"
            rest = line[m.end():].strip(" -–—:.")
            if rest and (not _is_title(rest) or line[m.end():m.end() + 1] in "()"):
                continue
            following = " ".join(events[i + 1].lines) if i + 1 < len(events) else ""
            if not rest and events[i + 1:i + 2] and (events[i + 1].kind in ("annex-part", "group") or not marked) and _is_title(following) and not ANNEX.match(following):
                line = f"{line} {following}"
            out.append(line)
    return list(dict.fromkeys(out))


def read_act(markup: str) -> dict[str, Any]:
    """``layout``, ``text_read``, ``recitals``, ``articles``, ``annexes`` and ``parts_not_read`` of one page."""
    nothing = {"layout": None, "text_read": False, "recitals": [], "articles": [], "annexes": [], "parts_not_read": 0}
    try:
        layout = layout_of(markup)
    except LayoutUnknown:
        return nothing
    marked = layout != "plain"
    markup = re.sub(r"^\s*<\?xml[^>]*\?>", "", markup)
    tree = html.fromstring(markup)
    body = tree if tree.tag == "body" else tree.find("body")
    if body is None:
        return nothing
    events = list(_marked_events(body)) if marked else _filled(list(_plain_events(body)))
    begins = next((i for i, e in enumerate(events) if e.kind == "text" and e.lines and FORMULA.match(e.lines[-1])), None)
    first = next((i for i, e in enumerate(events) if (h := _heading(e, marked)) and h[1] in ("", "1")), None)
    if begins is None or (first is not None and first < begins):
        begins = first - 1 if first is not None else None
    if begins is None:
        return {**nothing, "layout": layout}
    ends = next((i for i, e in enumerate(events) if i > begins and e.kind == "text" and not e.boxed and any(ENDS.match(line) for line in e.lines)), len(events))
    ends = min(ends, next((i for i, e in enumerate(events) if i > begins and e.kind in ("annex", "annex-part")), len(events)))
    reading = _Reading()
    _preamble(reading, events[:begins + 1 if first is not None and begins == first - 1 and not FORMULA.match(" ".join(events[begins].lines)) else begins])
    _body(reading, events[begins + 1:ends], marked)
    if not reading.articles:
        return {**nothing, "layout": layout}
    marks = None if marked else max((int(m[1]) for e in _footnotes(body) if (m := re.match(r"\(?(\d{1,2})\)?\s", e))), default=0)
    for recital in reading.recitals:
        recital["text"] = _without_marks(recital["text"], marks)
    for article in reading.articles:
        article["text"] = "\n".join(_without_marks(line, marks) for line in article["text"])
    reading.articles[-1]["text"] = SIGNED.sub("", reading.articles[-1]["text"])
    return {"layout": layout, "text_read": True, "recitals": reading.recitals, "articles": reading.articles, "annexes": _after(events[ends:], marked),
            "parts_not_read": reading.not_read}


def _footnotes(body: Any) -> list[str]:
    return [line for p in body.iter("p") if not p.xpath(".//p") and NOTE.match(line := re.sub(r"\s+", " ", "".join(p.itertext())).strip())]
