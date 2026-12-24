"""One decision of the EEA Joint Committee to the EU acts it takes into the EEA Agreement. Pure functions first, the run last.

The decisions write an act they take in with a code of their own, in the text that is put into the Agreement: "32016 R 0679: Regulation
(EU) 2016/679 ...", or in the 1990s "394 L 0056: ..." (31994L0056). Only such a code counts, and only after "HAS DECIDED" or "HAS ADOPTED".
An act that the decision names in its recitals, in brackets ("point 5e (Directive 95/46/EC)", "the indent (32009 R 0123)") or in what it
deletes or replaces is not one it takes in.

**What a record says.** That the decision has this act in the text it puts into the Agreement: as an entry of its own (``act``), or under
the entry of another act that it changes (``amendment``). When neither can be told, ``unclear``. ``point`` is the entry's number, for an
amendment the number of the entry it stands under. **What it does not say.** That the act is part of the Agreement today (a later decision
can have taken it out), with which adaptations, or that the decision has entered into force.

**The date of entry into force.** Most decisions enter into force on a day "provided that all the notifications under Article 103(1) have been
made", and a footnote says whether a state has given notice that its parliament must consent first ("Constitutional requirements indicated").
The Publications Office gives the day written in the decision for these too, though they enter into force later, often by years.
``in_force_from`` is therefore null when the footnote says so and the Office has no later day than the decision's own; ``in_force_planned`` has that day.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from lxml import html

from . import __version__
from .sparql import is_celex

READER_VERSION = 1  # raise it when a page would be read differently; decisions read by an older one are then read again
AGENT = "http://publications.europa.eu/resource/authority/corporate-body/CMT_MIX_EEAREA"
RECORDS_FILE = "eea_decisions.jsonl"
MANIFEST_FILE = "eea_decisions.manifest.json"
STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
ORIGINAL = tuple(f"21994A0103({n})" for n in range(51, 73))  # Annexes I to XXII of the Agreement as signed on 2 May 1992
ROWS = 5000  # rows in one answer from the source
MOST_PAGES = 8000
FEWEST_LISTED = 6500  # 6,860 were listed on 24 Dec 2026
MOST_WITHOUT_FORMULA = 0.02
MOST_WITHOUT_ACT = 0.15

_BLOCKS = {"p", "div", "td", "th", "tr", "table", "li", "br", "h1", "h2", "h3", "h4", "h5", "dt", "dd", "hr"}
_MONTHS = {m: n for n, m in enumerate("january february march april may june july august september october november december".split(), start=1)}
_DAY = rf"(\d{{1,2}})\s+({'|'.join(_MONTHS)})\s+(\d{{4}})"
_OPERATIVE = re.compile(r"\bHA(?:S|VE)\s+(?:DECIDED|ADOPTED)\b|\b(?i:has\s+(?:decided\s+as\s+follows|adopted\s+this\s+decision))")
_CODE = re.compile(r"(?<![\w/.])([2-5]\d{4}|[34]\d\d|32\d\d) ?([A-Z]{1,2}) ?(\d\d \d\d|\d{1,4})(?!\d)(?: ?\((\d\d?)\))?")
_NAMED = re.compile(r"\W*(?:[A-Za-z]+\W+){0,14}?(?P<kind>Directive|Regulation|Decision|Recommendation)\s+(?:\((?:EU|EC|EEC|Euratom|ECSC)[^)]*\)\s*)?(?P<no>No\.?\s*)?(?P<first>\d+)/(?P<second>\d+)(?![\w.])", re.IGNORECASE)
_TITLE_START = re.compile(r"\W*(?:(?:Council|Commission|Joint|First|Second|Third|\w+th|Implementing|Delegated|Framework|European|Parliament|of|and|the)\W+)*(?:Directive|Regulation|Decision|Recommendation)\b", re.IGNORECASE)
_MARK = r"\d+ ?[a-zA-Z]{0,9}|\d+\. ?[a-zA-Z]{1,9}|\d+\.\d+[a-z]{0,3}|\d+[a-z]?\n?\([a-z]{1,4}\)|\(?[a-z]{1,4}\)"
_POINT_BEFORE = re.compile(rf"(?:^|[\n‘’“”\"'`]|: ?)\s*(?P<point>{_MARK})\.?\s*[‘“\"'`]?\s*$")
_DASH_BEFORE = re.compile(r"[—–‒-]\s*[‘“\"'`]?\s*$")
_POINT_IN = re.compile(r"\bpoints? (\d+(?:\.\d+)?(?:\. ?[A-Z]{1,2}\b| ?\([a-z]{1,4}\)(?! ?\()| ?[a-zA-Z]{1,9}\b(?<! of)(?<! in)(?<! to)(?<! and)(?<! shall)(?<! is))?)", re.IGNORECASE)
_OPENS = re.compile(r"^(?:[\W\d]|\([a-z]\)|[A-Z]\.)*(?:In |Under )?(?:the text of )?point \S+ ?\(", re.IGNORECASE)
_NEW_POINT = re.compile(r"\b(?:following|new) (?:new )?points?\b", re.IGNORECASE)
_BESIDE = re.compile(r"\b(?:after|before|between|following|preceding)\s+(?:the\s+)?(?:new\s+)?$", re.IGNORECASE)
_DOES = re.compile(r"\b(?:add(?:ed|ing)?|insert(?:ed|ing)?|includ(?:ed|ing)|incorporated|supplemented|replac(?:ed?|ing)|introduced|(?:to|shall|is|are) read|reads|amended as|amended (?:in|by) the following)\b", re.IGNORECASE)
_DELETES = re.compile(r"\b(?:delet(?:ed|ing)|repealed|removed)\b", re.IGNORECASE)
_ABOUT = re.compile(r"\b(?:points?|indents?|Annex|Protocol|Appendix|Chapter|Part|Agreement|paragraph|heading|section|text|following)\b", re.IGNORECASE)
_AMENDED_BY = re.compile(r"\b(?:amended|supplemented|modified|corrected|adapted) by\s*:?\s*[‘“\"'`]?\s*$", re.IGNORECASE)
_TAKEN_AWAY = re.compile(r"^[^‘’“”\"]{0,900}[’”\"]\s*(?:,|\)|(?:in|of) [^\n:.]{0,160})?\s*(?:shall be|is|are) (?:replaced|deleted)\b")
_CONDITIONAL = re.compile(r"(?:provided|on condition|subject to|after|following|once)\b[^.;]{0,140}\bnotifications?\b[^.;]{0,80}\bArticle\s+103", re.IGNORECASE)
_REQUIREMENTS = re.compile(r"\b(no\s+)?constitutional requirements? (?:were |was |have been )?indicated", re.IGNORECASE)
_ENTERS = re.compile(rf"\bent(?:er|ers|ry)(?: in)?(?:to)? force\b[^.;]{{0,40}}?\bon(?: the)? {_DAY}", re.IGNORECASE)
_LATER = re.compile(rf"date of entry into force\s*:?\s*{_DAY}", re.IGNORECASE)
_NUMBER = re.compile(r"\bN[or]\.?\s*(\d+/\d{2,4})(?!\d)")
_IS_DECISION = re.compile(r"\bl?Decision of the EEA jo\w+ commit\w*\b", re.IGNORECASE)  # the titles have a few slips: "joJint Committee"
_IS_NOTICE = re.compile(r"^Decisions of the EEA Joint Committee for which the constitutional requirements\b", re.IGNORECASE)
_CORRIGENDUM = re.compile(r"R\(\d+\)$")
_ANNEX = re.compile(r"\bAnnex(?:es)?\s+((?:[IVX]+\b(?:\s*(?:,|and|to)\s*(?:Annex(?:es)?\s+)?)*)+)")
_PROTOCOL = re.compile(r"\bProtocols?\s+((?:\d+\b(?:\s*(?:,|and)\s*(?:Protocols?\s+)?)*)+)")


def text_of(page: bytes) -> str:
    """The words of a page, a new line for each paragraph and cell. The files are in UTF-8, whatever their head says."""
    body = html.document_fromstring(page.decode("utf-8", "replace").encode("utf-8"), parser=html.HTMLParser(encoding="utf-8", huge_tree=True)).find("body")
    out: list[str] = []

    def walk(node: Any) -> None:
        if not isinstance(node.tag, str) or node.tag in ("script", "style"):
            return
        block = node.tag in _BLOCKS
        out.append("\n" if block else "")
        out.append(re.sub(r"\s+", " ", node.text or ""))
        for child in node:
            walk(child)
            out.append(re.sub(r"\s+", " ", child.tail or ""))
        out.append("\n" if block else "")

    if body is not None:
        walk(body)
    return re.sub(r" ?\n\s*", "\n", re.sub(r"  +", " ", "".join(out))).strip()


def _day(match: re.Match[str]) -> str:
    return f"{match[3]}-{_MONTHS[match[2].lower()]:02d}-{int(match[1]):02d}"


def number_in_title(title: str) -> tuple[str, str, int] | None:
    """What an act's own title says it is called: "Directive 2001/38/EC of ..." is ("L", "2001", 38). None when the words do not say."""
    found = _NAMED.match(title)
    if not found:
        return None
    kind, no, first, second = found["kind"].capitalize(), bool(found["no"]), found["first"], found["second"]
    year_first = kind == "Directive" or (len(first) == 4 and not no if kind == "Regulation" else not no)
    year, number = (first, second) if year_first else (second, first)
    if len(year) not in (2, 4) or len(year) == 4 and not 1950 <= int(year) <= 2100:
        return None
    return {"Directive": "L", "Regulation": "R", "Decision": "D", "Recommendation": "H"}[kind], year if len(year) == 4 else "19" + year, int(number)


def celex_of_code(code: re.Match[str], after: str = "") -> str:
    """The CELEX number of a code as the Agreement writes it: "394 L 0056" is 31994L0056, "32016 R 0679" is 32016R0679.

    The Agreement writes X for a recommendation, which has H in its CELEX number; ``after`` is the text that follows and tells.
    """
    year, kind, number, part = code[1], code[2], code[3].replace(" ", ""), code[4]
    if kind == "X" and re.match(r"\W*(?:\w+\W+){0,3}recommendation", after, re.IGNORECASE):
        kind = "H"
    if len(year) == 4:  # "3200 L 0038": a digit is missing; the title that follows has the year
        named = number_in_title(after)
        year = "3" + named[1] if named and named[0] == kind and named[2] == int(number) else year
    return f"{year[0] + '19' + year[1:] if len(year) == 3 else year}{kind}{int(number):04d}{f'({int(part):02d})' if part else ''}"


def operative_part(text: str) -> str:
    """What stands after "HAS DECIDED AS FOLLOWS", with the decision's own annexes. Empty when the formula is not there."""
    found = _OPERATIVE.search(text)
    return text[found.end():] if found else ""


def _own_point(line: str) -> str | None:
    """The entry an instruction is about: "in point 21 (...)", not "after point 21"."""
    outside = re.sub(r"\([^()]{3,}(?:\([^()]*\)[^()]*)*\)", "", line)
    for found in _POINT_IN.finditer(outside):
        if not _BESIDE.search(outside[:found.start()]):
            return re.sub(r"\s", "", found[1]).rstrip(".")
    return None


def _title_disagrees(celex: str, after: str) -> str | None:
    """The number in the act's title when it is not the code's: one of the two is a slip in the decision, and the page does not say which."""
    parts, title = re.fullmatch(r"3(\d{4})([RLDH])(\d{4})", celex), after.split("\n")[0]
    if not parts or not _TITLE_START.match(title) or not (named := number_in_title(title)):
        return None
    return None if named == (parts[2], parts[1], int(parts[3])) else f"3{named[1]}{named[0]}{named[2]:04d}"


def acts_taken_in(operative: str) -> list[dict[str, Any]]:
    """The acts in the text that a decision puts into the Agreement, in its order, each once for each entry."""
    out: list[dict[str, Any]] = []
    point: str | None = None  # the entry we stand in
    instruction, deleting, amending, last_kind, end = "", False, False, "unclear", 0
    article = False  # we stand in a protocol's own list of acts ("Article 5(8) of Protocol 31"), where an act is an indent and not a point
    for code in _CODE.finditer(operative):
        between, end_before, end = operative[end:code.start()], end, code.end()
        after = operative[code.end():code.end() + 1200]
        for line in between.split("\n"):
            if re.search(r"\bArticle \d[^\n]{0,40}(?:\bof|\bto) Protocol|\bProtocol \d+ to the (?:EEA )?Agreement", line) and not _own_point(line):
                point, article = None, True
            elif _own_point(line) and _ABOUT.search(line):
                article = False
            if _ABOUT.search(line) and (_DOES.search(line) or _DELETES.search(line)):
                instruction, amending = line, False
                deleting = bool(_DELETES.search(line)) and not _DOES.search(line)
                if own := _own_point(line):
                    point = own
                elif re.search(r"\b(?:after|before) (?:the )?(?:new )?points?\b|\bArticle \d|following (?:new )?points?\b", line, re.IGNORECASE):
                    point = None
            elif _OPENS.match(line) and (own := _own_point(line)):
                point, amending = own, False
        if between.rstrip().endswith("(") or not re.match(r"\s?:|\s?(?:Council|Commission|Directive|Regulation|Decision|European|Joint)\b", after):
            continue  # named in brackets or in a sentence
        before = operative[max(0, end_before, code.start() - 80):code.start()]
        introduced = re.search(r"\bfollowing (?:\w+ ){0,2}(?:acts?|facts?|programmes?|actions?)\b[^\n]{0,300}:\s*[—–‒-]?\s*$", between, re.IGNORECASE)
        marked, dashed = _POINT_BEFORE.search(before), _DASH_BEFORE.search(before)
        if deleting or _TAKEN_AWAY.match(after):
            continue
        if article and not point and dashed and re.search(r"\)\.\s*[—–‒-]\s*$", before):
            amending = False  # the list of changes to the act before it ended with a full stop
        if _AMENDED_BY.search(_DASH_BEFORE.sub("", before)):
            amending = True
        if dashed:
            in_a_list = not point and not amending and (article or _NEW_POINT.search(instruction) or re.search(r"\bArticle\b|\bparagraph\b|\bProtocol\b|\bAppendix\b", instruction, re.IGNORECASE)
                                                        or introduced)
            kind = "act" if in_a_list else "amendment" if point or amending or "indent" in instruction else "unclear"
        elif marked:
            kind, point, amending = "act", re.sub(r"\s", "", marked["point"]).rstrip("."), False
        elif amending or re.search(r"\bindents?\b", instruction, re.IGNORECASE) and before.strip(" \n‘“\"'`:") == "":
            kind = "amendment"
        elif introduced or re.search(r"[:.]\s*[‘“\"'`]*\s*$|^\s*[‘“\"'`]*\s*$", before) and instruction and (point or "point" in instruction):
            kind = "act"
        else:
            kind = last_kind if out and re.search(r"\)[,;]?\s*$", before) else "unclear"
        last_kind = kind
        row = {"celex": celex_of_code(code, after), "as": kind, "point": point}
        if other := _title_disagrees(row["celex"], after):
            row["title_says"] = other
        if row not in out:
            out.append(row)
    return out


def corrections(text: str) -> list[tuple[str, str]]:
    """The acts a corrigendum gives another number: (the wrong CELEX, the right one)."""
    out = []
    for wrong, right in re.findall(r"\bfor:?(.{0,400}?)\bread:?(.{0,400}?)(?=\bfor:|$|\n(?:On|In|at|Page) )", text, re.DOTALL | re.IGNORECASE):
        a, b = ([celex_of_code(c, side[c.end():]) for c in _CODE.finditer(side)] for side in (wrong, right))
        out += [(x, y) for x, y in zip(a, b) if x != y] if len(a) == len(b) else []
    return out


def notified_dates(text: str) -> dict[str, str]:
    """From a notice of the decisions whose requirements have been met: the decision's number and the day it entered into force."""
    out = {}
    rows = re.split(r"\n(?=\d+/\d{4}(?:\s|$|\())", text)
    for row in rows[1:]:
        days = re.findall(r"(?<![\d.])(\d{1,2})\. ?(\d{1,2})\. ?(\d{4})(?![\d.])", re.sub(r"\([^()]*\)|OJ [^\n]*", " ", row))
        if len(days) >= 2:
            day, month, year = days[-1]
            out[row.split("\n")[0].split()[0].split("(")[0]] = f"{year}-{int(month):02d}-{int(day):02d}"
    return out


def parts_amended(title: str) -> list[str]:
    """The annexes and protocols a title names: "Annex XI (...) and Protocol 37 (...)" is ["XI", "Protocol 37"]."""
    plain = re.sub(r"\([^()]*(?:\([^()]*\)[^()]*)*\)", " ", title)
    annexes = [a for found in _ANNEX.finditer(plain) for a in re.findall(r"\b[IVX]+\b", found[1])]
    protocols = [f"Protocol {p}" for found in _PROTOCOL.finditer(plain) for p in re.findall(r"\d+", found[1])]
    return list(dict.fromkeys(annexes + protocols))


def _title_on_page(text: str) -> str | None:
    found = re.search(r"DECISION OF THE EEA JOINT COMMITTEE\s*(.{10,900}?)\s*THE EEA JOINT COMMITTEE\s*,", text, re.DOTALL | re.IGNORECASE)
    return "Decision of the EEA Joint Committee " + " ".join(found[1].split()) if found else None


def clean_title(title: str | None) -> str | None:
    return re.sub(r"^(?:\d{4}/\d+/[A-Z]*:\s+|The\s+|l)(?=Decision)", "", re.split(r"\s+Official Journal [A-Z]+ \d+\s*,", " ".join(title.split()))[0]) or None if title else None


def read_decision(celex: str, page: bytes, title: str | None = None, corrected: Iterable[tuple[str, str]] = ()) -> dict[str, Any]:
    """What one decision's page says. Dates of the source's data are added by ``with_dates``."""
    text = text_of(page)
    operative = operative_part(text)
    title = clean_title(title) if title and _NUMBER.search(title) and re.search(r"Annex|Protocol|amending|extending", title) else _title_on_page(text) or clean_title(title)
    number, changes = _NUMBER.search(title or "") or _NUMBER.search(text), dict(corrected)
    takes_in = [{**row, "celex": changes.get(row["celex"], row["celex"])} for row in acts_taken_in(operative)]
    flat = " ".join(text.split())
    requirements = [not found[1] for found in _REQUIREMENTS.finditer(flat)]
    enters, later = _ENTERS.search(" ".join(operative.split())), _LATER.search(flat)
    decided = re.search(rf"\bof\s+{_DAY}", title or "", re.IGNORECASE)
    return {
        "number": number[1] if number else None, "document_title": title, "decided_on_page": _day(decided) if decided else None,
        "conditional": bool(_CONDITIONAL.search(" ".join(operative.split()))), "constitutional_requirements": requirements[-1] if requirements else None,
        "in_force_planned": _day(enters) if enters else None, "in_force_on_page": _day(later) if later else None,
        "annexes": parts_amended(title or "") or parts_amended(" ".join(operative.split())[:400]), "takes_in": takes_in, "text_read": bool(operative),
    }


def with_dates(record: Mapping[str, Any], office: Mapping[str, Any], notified: str | None, first: bool = False) -> dict[str, Any]:
    """The day of entry into force, and where it comes from: a notice in the Official Journal, a note on the page, or the Office's data.

    Of two days in the data the later is the entry into force and the earlier a day it applies from; for the Agreement itself (``first``) the later is Liechtenstein's."""
    planned, days = record["in_force_planned"], sorted(office.get("in_force", ()))
    day, basis = (days[0] if first else days[-1]) if days else None, "office" if days else None
    if notified or record["in_force_on_page"]:
        day, basis = notified or record["in_force_on_page"], "notice" if notified else "page"
    elif record["constitutional_requirements"] and (planned is None or day is None or day <= planned):
        day, basis = None, None  # the day the decision hoped for; it entered into force later, or has not yet
    return {**record, "decided": office.get("decided") or record["decided_on_page"], "in_force_from": day, "in_force_basis": basis}


def list_query(offset: int, size: int) -> str:
    return f"""PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT ?celex ?title ?decided ?in_force WHERE {{ ?w cdm:work_created_by_agent <{AGENT}> ; cdm:resource_legal_id_celex ?celex . FILTER(strstarts(str(?celex), "2"))
OPTIONAL {{ ?w cdm:work_date_document ?decided }} OPTIONAL {{ ?w cdm:resource_legal_date_entry-into-force ?in_force }}
OPTIONAL {{ ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?title }} }}
ORDER BY ?celex ?in_force ?title LIMIT {size} OFFSET {offset}"""


def original_query() -> str:
    numbers = " ".join(f'"{c}"^^xsd:string' for c in ORIGINAL)
    return f"""PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?celex ?title ?decided ?in_force WHERE {{ VALUES ?celex {{ {numbers} }} ?w cdm:resource_legal_id_celex ?celex .
OPTIONAL {{ ?w cdm:resource_legal_date_signature ?decided }} OPTIONAL {{ ?w cdm:resource_legal_date_entry-into-force ?in_force }}
OPTIONAL {{ ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?title }} }}"""


def listed(rows: Iterable[Mapping[str, str]]) -> dict[str, dict[str, Any]]:
    """From the rows of the two queries: for each number its title, its day, and the days of entry into force the data have."""
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        one = out.setdefault(row["celex"], {"title": None, "decided": None, "in_force": []})
        one["title"], one["decided"] = one["title"] or clean_title(row.get("title")), one["decided"] or row.get("decided")
        if row.get("in_force") and row["in_force"] not in one["in_force"]:
            one["in_force"].append(row["in_force"])
    return out


def read_original(celex: str, page: bytes, title: str | None) -> dict[str, Any]:
    """One annex of the Agreement as signed in 1992. The whole page is the text of the Agreement, so there is no operative part to look for."""
    return {"number": None, "document_title": f"{title} (as signed)" if title else None, "decided_on_page": None, "conditional": False, "constitutional_requirements": None,
            "in_force_planned": None, "in_force_on_page": None, "annexes": parts_amended((title or "").replace("Annex - ", "Annex ")), "takes_in": acts_taken_in(text_of(page)), "text_read": True}


NOTHING_READ: dict[str, Any] = {"decided_on_page": None, "conditional": None, "constitutional_requirements": None, "in_force_planned": None, "in_force_on_page": None, "takes_in": [], "text_read": False}
PAGE_FIELDS = ("number", "document_title", "annexes", *NOTHING_READ)


def run_decisions(out: Path, cache: Path, fetcher: Any = None, retrieved_at: str | None = None, before: Iterable[Mapping[str, Any]] = (), most: int = MOST_PAGES) -> dict[str, Any]:
    """Reads what the source lists, the newest first, and writes ``eea_decisions.jsonl`` with its manifest.

    ``fetcher`` has ``ask(query)``, ``page(celex)`` with ``status``, ``body`` and ``fetched_at``, ``stored(celex)``, ``requested`` and ``from_cache``.
    A decision whose record is in ``before`` is not asked for again unless ``READER_VERSION`` or its corrigenda have changed; its dates are set anew.
    """
    from .__main__ import ATTRIBUTION, LICENCE, PAGE_URL, RESOURCE, Fetcher  # noqa: PLC0415  that file imports this one

    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    fetcher = fetcher or Fetcher(cache)
    rows: list[Mapping[str, str]] = []
    while len(rows) % ROWS == 0 and (more := fetcher.ask(list_query(len(rows), ROWS))):
        rows += more
    about, original = listed(rows), listed(fetcher.ask(original_query()))
    asked, no_page, left = 0, [], []

    def fetch(celex: str) -> Any:
        """The page, or None when the source has none in English or this run may ask for no more."""
        nonlocal asked
        if not is_celex(celex):
            no_page.append({"celex": celex, "reason": "not a number the connector may ask for"})
            return None
        if not fetcher.stored(celex).exists():
            if asked >= most:
                left.append(celex)
                return None
            asked += 1
        page = fetcher.page(celex)
        if page.status != 200:
            no_page.append({"celex": celex, "reason": f"answered {page.status}"})
            return None
        return page

    corrigenda: dict[str, list[str]] = defaultdict(list)
    for celex in about:
        if _CORRIGENDUM.search(celex):
            corrigenda[_CORRIGENDUM.sub("", celex)].append(celex)
    others = sorted(c for c, a in about.items() if not _CORRIGENDUM.search(c) and a["title"] and not _IS_DECISION.search(a["title"]))
    notices, empty_notices = [c for c in others if _IS_NOTICE.search(about[c]["title"])], []
    notified: dict[str, str] = {}
    for celex in sorted(notices, key=lambda c: about[c]["decided"] or ""):
        if page := fetch(celex):
            days = notified_dates(text_of(page.body))
            notified.update(days)
            empty_notices += [] if days else [celex]
    had = {r["celex"]: r for r in before if r.get("text_read") and r.get("reader_version") == READER_VERSION}
    records, kept = [], 0
    wanted = sorted((c for c in about if not _CORRIGENDUM.search(c) and c not in others), key=lambda c: (about[c]["decided"] or "", c), reverse=True)
    for celex in [*wanted, *(c for c in ORIGINAL if c in original)]:
        first, office = celex in original, original.get(celex) or about[celex]
        old, corrected_by = had.get(celex), sorted(corrigenda.get(celex, ()))
        provenance = {"page_url": RESOURCE + quote(celex), "retrieved_at": retrieved_at, "page_sha256": None, "text_retrieved_at": None}
        if old and old["corrected_by"] == corrected_by:
            read = {key: old[key] for key in PAGE_FIELDS}
            provenance |= {key: old["provenance"][key] for key in ("page_sha256", "text_retrieved_at")}
            kept += 1
        elif page := fetch(celex):
            if first:
                read = read_original(celex, page.body, office["title"])
            else:
                changes = [pair for c in corrected_by if (other := fetch(c)) for pair in corrections(text_of(other.body))]
                read = read_decision(celex, page.body, office["title"], changes)
            provenance |= {"page_sha256": hashlib.sha256(page.body).hexdigest(), "text_retrieved_at": page.fetched_at}
        else:
            title = office["title"]
            number = _NUMBER.search(title or "")
            read = {**NOTHING_READ, "number": number[1] if number and not first else None, "document_title": title, "annexes": parts_amended(title or "")}
        dated = with_dates(read, office, notified.get(read["number"] or ""), first)
        records.append({"id": f"celex:{celex}", "celex": celex, "document_url": PAGE_URL + quote(celex, safe="()"), **dated, "original_agreement": first,
                        "corrected_by": corrected_by, "reader_version": READER_VERSION, "passages": [], "provenance": provenance})
    read_now = [r for r in records if r["text_read"]]
    without = [r["celex"] for r in read_now if not r["takes_in"]]
    no_formula = [r["celex"] for r in records if not r["text_read"] and r["provenance"]["page_sha256"]]
    by_number = Counter(r["number"] for r in records if r["number"])
    failures = []
    if len(wanted) < FEWEST_LISTED:
        failures.append(f"too_few_decisions_listed: {len(wanted)}")
    if len(no_formula) > max(5, MOST_WITHOUT_FORMULA * len(records)):
        failures.append(f"too_many_pages_without_an_operative_part: {len(no_formula)}")
    if len(without) > max(20, MOST_WITHOUT_ACT * len(read_now)):
        failures.append(f"too_many_decisions_without_an_act: {len(without)}")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    manifest = {
        "connector": "eurlex", "connector_version": __version__, "reader_version": READER_VERSION, "retrieved_at": retrieved_at, "attribution": ATTRIBUTION,
        "licence": LICENCE, "licence_verified": True, "requests": len(fetcher.requested), "from_cache": fetcher.from_cache,
        "listed": len(wanted), "records": len(records), "texts_read": len(read_now), "texts_kept_from_before": kept, "left_for_the_next_run": len(left),
        "original_annexes_read": sum(r["original_agreement"] for r in read_now), "no_english_page": no_page, "without_an_operative_part": no_formula,
        "decisions_with_an_act": len(read_now) - len(without), "decisions_without_an_act": len(without), "acts": len({t["celex"] for r in records for t in r["takes_in"]}),
        "pairs": sum(len(r["takes_in"]) for r in records), "taken_in_as": dict(sorted(Counter(t["as"] for r in records for t in r["takes_in"]).items())),
        "conditional": sum(bool(r["conditional"]) for r in records), "constitutional_requirements": sum(bool(r["constitutional_requirements"]) for r in records),
        "date_of_force_from": dict(sorted(Counter(str(r["in_force_basis"]) for r in records).items())), "notices_read": len(notices), "notices_without_rows": empty_notices,
        "corrigenda": sum(map(len, corrigenda.values())), "same_number_twice": sorted(n for n, times in by_number.items() if times > 1), "not_decisions": others,
        "not_stored": "the recitals, the adaptations and the names of those who signed",
        "outputs": {RECORDS_FILE: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / RECORDS_FILE).write_bytes(body)
    (out / MANIFEST_FILE).write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest
