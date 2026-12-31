"""Parse Lovdata NLOD XML/HTML into a structural law graph."""

from __future__ import annotations

import hashlib
import re
import tarfile
from collections import Counter
from html import unescape
from pathlib import Path
from typing import Any, Iterable, NamedTuple

from bs4 import BeautifulSoup, NavigableString, Tag

from .errors import InputError
from .eu_markers import without_markers
from .own_numbers import names_no_other_document
from .private_persons import PRIVATE_PERSONS, is_about_private_persons, without_held_names
from .validate import assert_valid, load_schema

AGENT_NAME = "law_graph_agent"
SCHEMA_VERSION = "1.3.0"
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
ELI_HOST = "https://lovdata.no"

LETTER = r"A-Za-zÆØÅæøå"
# Letter suffix must not continue into a longer word (prevents § 5-6lov → 5-6l).
LETTER_BOUND = rf"(?![A-Za-zÆØÅæøå])"
# Spaced bokstav must not start a hyphenated word ("e-pengeforetak") or letter range ("a-c").
SPACED_LETTER_BOUND = rf"(?![A-Za-zÆØÅæøå\-])"
# En/em dash used as range separators in Lovdata prose.
DASH_RANGE = r"[–—−]"

CHAPTER_RE = re.compile(
    rf"^\s*Kapittel\s+(\d+[{LETTER}]?)\.\s*(.+?)\s*$",
    re.UNICODE,
)

MONTH_NAME_RE = (
    r"(?:januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember)"
)

# Supports 2A-1 / 4A-2, 3-2a, 3a, and spaced display forms "§ 2 A-1" / "§ 3-2 a" / "§ 55 f".
# Trailing letter requires a non-letter boundary (blocks § 5-6lov → 5-6l).
# Spaced single letter kept unless it begins an ordinal/word ("§ 31 annet") or a hyphenate.
SECTION_CORE = (
    rf"(?:"
    # 2 A-1 / 2A-1 / 4A-2 (letter in chapter position)
    rf"\d+\s*[{LETTER}]-\d+(?:[{LETTER}]{{1,2}}{LETTER_BOUND})?"
    # 3-2a / 5-6 / 17aa (optional 1–2 bound letters after section number), and the three-part
    # numbers some regulations use: 7-5-10 (issue #100). Each further part is a hyphen and digits.
    rf"|\d+(?:[{LETTER}]{{1,2}}{LETTER_BOUND})?-\d+(?:[{LETTER}]{{1,2}}{LETTER_BOUND})?(?:-\d+(?:[{LETTER}]{{1,2}}{LETTER_BOUND})?){{0,2}}"
    # 19 / 3a / 17aa
    rf"|\d+(?:[{LETTER}]{{1,2}}{LETTER_BOUND})?"
    rf")"
)
# Spaced bokstav: allow a–h/j–z ("§ 55 f") but NOT spaced "i" (preposition "i loven").
# Real §Ni (e.g. 216i) is accepted only via href or an existing section id.
SECTION_BODY = (
    rf"{SECTION_CORE}"
    rf"(?:\s+(?!i\b)[{LETTER}]{SPACED_LETTER_BOUND})?"
)

SECTION_NUM_RE = re.compile(rf"§\s*(?P<body>{SECTION_BODY})", re.UNICODE)
SECTION_HEADER_RE = re.compile(
    rf"^\s*§\s*(?P<body>{SECTION_BODY})\s*\.?\s*(?P<title>.*)$",
    re.UNICODE,
)

LOV_ID_RE = re.compile(
    r"(?:/eli/lov/|lov/)(\d{4})/(\d{1,2})/(\d{1,2})(?:/(\d+))?",
    re.IGNORECASE,
)
LOV_ID_META_RE = re.compile(
    r"LOV-(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?",
    re.IGNORECASE,
)
FOR_ID_META_RE = re.compile(
    r"FOR-(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?",
    re.IGNORECASE,
)
# Spaced letter range: "§ 12 a-c" / "§ 12 a–c" (inclusive Latin letters).
LETTER_RANGE_RE = re.compile(
    rf"§\s*(?P<num>\d+(?:-\d+)?)\s+(?P<a>[A-Za-z])\s*[-–—−]\s*(?P<b>[A-Za-z])\b",
    re.UNICODE,
)
LETTER_RANGE_TAIL_RE = re.compile(
    rf"^\s+(?P<a>[A-Za-z])\s*[-–—−]\s*(?P<b>[A-Za-z])\b",
    re.UNICODE,
)
# After oppheves: optional "eller endres" / "følgende …" / colon, then dated acts.
OPPHEVES_INTRO_RE = re.compile(
    r"^(?:eller\s+endres)?\s*(?:følgende[^:.:]{0,40})?:?\s*",
    re.IGNORECASE | re.UNICODE,
)
REPEAL_ACT_HEAD_RE = re.compile(
    r"(?:midlertidig\s+)?(?:lov|forskrift)\s+(?:av\s+)?\d{1,2}\.?\s+\w+\s+\d{4}",
    re.IGNORECASE | re.UNICODE,
)
_TRAILING_ABBR_PERIOD_RE = re.compile(
    r"(?:m\.v|m\.m|mv|mm)$",
    re.IGNORECASE,
)
LOV_HREF_RE = re.compile(
    r"(?:lov|forskrift)/(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?",
    re.IGNORECASE,
)
ART_NUM_RE = re.compile(
    rf"(?:"
    rf"Art\.?\s*(?P<roman>[IVXLCDM]+)\b"
    rf"|Art\.?\s*(?P<num>\d+[{LETTER}]?)"
    rf"|(?P<num2>\d+[{LETTER}]?)\s*Art\.?\b"
    rf"|Artikkel\s*(?P<num3>\d+[{LETTER}]?)"
    rf")",
    re.IGNORECASE | re.UNICODE,
)

NAMED_LAW_RE = re.compile(
    rf"(?P<label>"
    rf"lov\s+om\s+[^,.;(]+?|"
    rf"forskrift\s+om\s+[^,.;(]+?|"
    rf"[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå\-]*(?:loven|lova|forskriften|forskrifta)"
    rf")"
    rf"(?:\s*§+\s*(?P<section>{SECTION_BODY}))?",
    re.IGNORECASE | re.UNICODE,
)
BARE_SECTION_RE = re.compile(
    # Allow spaced double paragraph sign: "§ § 22" / "§§ 22"
    rf"(?<![A-Za-zÆØÅæøå/])§(?:\s*§)?\s*(?P<body>{SECTION_BODY})",
    re.UNICODE,
)
KAPITTEL_REF_RE = re.compile(
    rf"\bkapittel\s+(?P<num>\d+[{LETTER}]?)\b",
    re.IGNORECASE | re.UNICODE,
)
# Trailing list after a linked §: ", 6", "og 4", "eller 20", "til 7".
SECTION_LIST_CONTINUE_RE = re.compile(
    rf"(?:\s*,\s*|\s+og\s+|\s+eller\s+|\s+til\s+)(?:§§?\s*)?(?P<body>{SECTION_CORE})",
    re.IGNORECASE | re.UNICODE,
)
# §§ 6-8 after a named-law link (range form with double paragraph mark).
SECTION_RANGE_AFTER_RE = re.compile(
    rf"^\s*§§\s*(?P<a>\d+)\s*-\s*(?P<b>\d+)\b",
    re.UNICODE,
)
# Single-letter / function-word tails that are not real "lov/forskrift om …" titles.
_JUNK_OM_TAILS = frozenset(
    {
        "a",
        "k",
        "at",
        "en",
        "et",
        "den",
        "det",
        "de",
        "og",
        "i",
        "til",
        "med",
        "som",
        "etter",
        "at",
        "å",
    }
)
# The reader of "hjemmel i" in running text: the patterns below and the last part of _extract_structure_refs. A change to what
# it reads is a new version (core/ontology/lab/reader_rules.py, issue #289). It has no labelled count yet.
HJEMMEL_METHOD = "hjemmel_i_in_text"
HJEMMEL_METHOD_VERSION = 3  # 3: the words of every block of a section are read, not only ledd and lists (#494). 2: a link goes to the law its own address names, also when the same words went to another law before it (#345)
# Start of an authorization phrase; body runs to the clause end (see _hjemmel_clause_body).
# Exclude "uten hjemmel" and compound "registerhjemmel".
HJEMMEL_START_RE = re.compile(
    r"(?<!uten )(?<!register)\bhjemmel(?:en)?\s+i\b\s*",
    re.IGNORECASE | re.UNICODE,
)
# Non-authorization senses that still match "hjemmel i …".
_NON_AUTH_HJEMMEL_PREFIX_RE = re.compile(
    r"(?:"
    r"skaffe\s+(?:seg\s+)?"  # property title
    r"|uten\s+at\s+dette\s+har\s+"  # "uten at dette har hjemmel i"
    r"|overføring\s+av\s+"  # "overføring av hjemmel"
    r")$",
    re.IGNORECASE | re.UNICODE,
)
# Soft stop words that end a hjemmel object (clause overrun guard).
_HJEMMEL_STOP_WORD_RE = re.compile(
    r"\b(?:"
    r"etter|jf\.?|jfr\.?|som\s+oppheves|blir\s+opphevet|kan\s+p[åa]klages|"
    r"dersom|med\s+mindre|artikkel"
    r")\b",
    re.IGNORECASE | re.UNICODE,
)
_GENERIC_HJEMMEL_OBJECT_RE = re.compile(
    r"^(?:"
    r"denne\s+lov(?:en)?|"
    r"loven|"
    r"en\s+bevilgning|"
    r"dette\s+kapitt(?:el|elet|let)|"
    r"lov\s+eller\s+forskrift"
    r")\b",
    re.IGNORECASE | re.UNICODE,
)
# Ordinal ledd / punktum / bokstav qualifiers that interrupt § lists.
_LEDD_QUAL_RE = re.compile(
    r"\s+(?:første|annet|andre|tredje|fjerde|femte|sjette|syvende|åttende|niende|tiende)"
    r"(?:\s+og\s+(?:første|annet|andre|tredje|fjerde|femte|sjette|syvende|åttende|niende|tiende))*"
    r"\s+ledd"
    r"(?:\s+(?:første|annet|andre|tredje|fjerde)\s+punktum)?"
    r"(?:\s+bokstav\s+[a-zæøå])?",
    re.IGNORECASE | re.UNICODE,
)
REPEALED_ACT_START_RE = re.compile(
    # Do not treat "lov" inside "om endringer i lov …" as a new repealed act.
    # Allow a missing space after ':' / '.' (NLOD text extraction often glues them).
    r"(?:(?<=^)|(?<=\s)|(?<=[:.]))(?<!endringer i )(?<!endring i )(?:midlertidig\s+)?(?:lov|forskrift)\s+(?:av\s+)?"
    r"\d{1,2}\.?\s+\w+\s+\d{4}",
    re.IGNORECASE | re.UNICODE,
)
# OPPHEVER bodies are scanned by _iter_oppheves_bodies (date-aware; not [^.;]+).
OPPHEVER_RE = re.compile(
    r"\boppheves\b\s+(?P<body>(?:lov|forskrift)\b.+)",
    re.IGNORECASE | re.UNICODE,
)
HREF_SECTION_RE = re.compile(
    r"/§\s*(?P<body>[^/#?\s]+)",
    re.IGNORECASE | re.UNICODE,
)
# Lovdata's link to a chapter: lov/2005-06-17-90/kap30, forskrift/.../kapII (issue #127). Never a section.
HREF_CHAPTER_RE = re.compile(
    r"/kap(?P<num>\d+[a-z]?|[ivxlc]+)(?=$|[/#?\s])",
    re.IGNORECASE | re.UNICODE,
)
CONDITION_TRIGGER_RE = re.compile(
    r"(?:^|[;:.]\s*)(?P<trigger>dersom|hvis|med mindre|forutsatt at|i den utstrekning)\b"
    r"|\b(?P<trigger2>vilkår for)\b",
    re.IGNORECASE | re.UNICODE,
)
WHITESPACE_RE = re.compile(r"\s+")

SKIP_CLASSES = {
    "changesToParent",
    "footnotereference",
    "footnote",
    "document-index",
    "document-index-item",
    "toc",
    "table-of-contents",
}


def _slug(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = cleaned.replace("§", "s")
    cleaned = re.sub(r"[^\w\-]+", "-", cleaned, flags=re.UNICODE)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return cleaned or "ref"


def _norm_space(text: str) -> str:
    return WHITESPACE_RE.sub(" ", unescape(text)).strip()


def _normalize_section_body(body: str) -> str:
    """Normalize '2 A-1' / '2A-1' / '3-2 a' → compact id form."""
    text = _norm_space(body)
    text = re.sub(rf"\s+([{LETTER}])-", r"\1-", text)
    text = re.sub(rf"\s+([{LETTER}])$", r"\1", text)
    text = text.replace(" ", "")
    return text


def _expand_letter_range(number: str, start: str, end: str) -> list[str]:
    """Expand ``12`` + ``a``–``c`` to ``['12a', '12b', '12c']`` (inclusive Latin).

    A reversed pair (``c``–``a``) gives only ``['12c']``.
    """
    left = (start or "").lower()
    right = (end or "").lower()
    base = _normalize_section_body(number)
    if not (
        len(left) == 1
        and len(right) == 1
        and left.isascii()
        and right.isascii()
        and left.isalpha()
        and right.isalpha()
        and base
    ):
        return [f"{base}{left}"] if base and left else ([base] if base else [])
    lo, hi = ord(left), ord(right)
    if hi < lo:
        # "12 c-a" is not a range. Keep the one section the text names and
        # do not emit the second letter as a target of its own.
        return [f"{base}{left}"]
    return [f"{base}{chr(code)}" for code in range(lo, hi + 1)]


def _letter_range_after(text: str, end: int) -> re.Match[str] | None:
    """Match a letter-range tail immediately after a § token (`` a-c``)."""
    return LETTER_RANGE_TAIL_RE.match(text[end:] if text else "")


def _text_of(node: Tag | NavigableString | None) -> str:
    if node is None:
        return ""
    if isinstance(node, NavigableString):
        return _norm_space(str(node))
    parts: list[str] = []
    for descendant in node.descendants:
        if isinstance(descendant, NavigableString):
            parent = descendant.parent
            if isinstance(parent, Tag):
                classes = set(parent.get("class", []))
                if classes & SKIP_CLASSES:
                    continue
                if parent.name == "article" and "changesToParent" in classes:
                    continue
                if parent.name == "sup" and "footnotereference" in classes:
                    continue
            parts.append(str(descendant))
    if parts:
        return _norm_space("".join(parts))
    return _norm_space(node.get_text(" ", strip=True))


def _stable_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _parse_section_number(
    text: str,
    href: str | None = None,
    *,
    known_sections: set[str] | None = None,
) -> str | None:
    """Parse a § number from display text, preferring a more specific href fragment.

    Spaced ``i`` (``§ 15 i loven``) is not a letter suffix unless the href confirms
    ``Ni`` or ``Ni`` exists among ``known_sections``.
    """
    match = SECTION_NUM_RE.search(text)
    from_text = _normalize_section_body(match.group("body")) if match else None
    # "§ 12 a-c" is a letter range; the single-number form is the range start.
    if match and from_text and re.fullmatch(r"\d+(?:-\d+)?", from_text):
        tail = _letter_range_after(text, match.end())
        if tail:
            expanded = _expand_letter_range(from_text, tail.group("a"), tail.group("b"))
            if expanded:
                from_text = expanded[0]
    from_href = _section_from_href(href)
    if from_href and from_text:
        # Href wins when it extends the text form with a letter suffix the stop/hyphen rules dropped.
        if from_href.lower() != from_text.lower() and from_href.lower().startswith(from_text.lower()):
            return from_href
        if re.fullmatch(rf"{re.escape(from_text)}[{LETTER}]", from_href, re.IGNORECASE):
            return from_href
    if from_href and not from_text:
        return from_href
    # Optional confirmed spaced-i: "§ 216 i" when 216i is known or href says so.
    # Never treat preposition "i loven/lov/forskriften/…" as a letter suffix.
    if from_text and known_sections is not None:
        spaced_i = re.search(
            rf"§(?:\s*§)?\s*({SECTION_CORE})\s+i\b(?!\s+(?:loven|lov\b|forskriften|forskrift\b|denne|den\b|det\b|de\b))",
            text,
            re.UNICODE | re.IGNORECASE,
        )
        if spaced_i:
            base = _normalize_section_body(spaced_i.group(1))
            candidate = f"{base}i"
            if from_href and from_href.lower() == candidate.lower():
                return from_href
            if candidate in known_sections or candidate.lower() in {
                s.lower() for s in known_sections
            }:
                return candidate
    return from_text


def _chapter_from_href(href: str | None) -> str | None:
    """The chapter number a Lovdata link names (``lov/2005-06-17-90/kap30`` gives ``30``), when it names no section."""
    if not href or HREF_SECTION_RE.search(href):
        return None
    match = HREF_CHAPTER_RE.search(href)
    return match.group("num") if match else None


def _section_from_href(href: str | None) -> str | None:
    """Parse target section from Lovdata href fragments like lov/.../§3-2a.

    Some links in the packs end with a full stop, "lov/1814-05-17/§19.": it is not part of the number.
    """
    if not href:
        return None
    match = HREF_SECTION_RE.search(href)
    if not match:
        return None
    return _normalize_section_body(match.group("body").rstrip(".,;:")) or None


def _period_is_date_or_abbr(rest: str, index: int) -> bool:
    """True when '.' at index is a date day ("19. juni") or abbreviation ("nr.", "m.v.", "jf.")."""
    prev = rest[max(0, index - 8) : index]
    nxt = rest[index + 1 : index + 2]
    after = rest[index + 1 : index + 24].lstrip()
    if index > 0 and rest[index - 1].isdigit():
        # Only treat as date when a month name follows — not "§§ 23-27. Fra …".
        if re.match(MONTH_NAME_RE, after, re.IGNORECASE):
            return True
        return False
    if re.search(r"nr\s*$", prev, re.IGNORECASE):
        return True
    # Cross-reference abbreviations often followed by a space + next citation.
    if re.search(r"\b(?:jf|jfr|f|jfr|mv|mm)\s*$", prev, re.IGNORECASE):
        return True
    # Intra-abbreviation: "m.v." / "m.m." (letter immediately after the dot).
    if nxt and nxt.islower():
        return True
    return False


def _oppheves_period_continues(rest: str, index: int) -> bool:
    """True when '.' at index must not end an OPPHEVER body.

    Date/abbreviation periods stay inside the body. A trailing ``m.v.`` /
    ``m.m.`` period continues when another repeal act follows (``og``/``samt``
    + lov/forskrift). A sentence period continues when the next sentence is
    another dated Lov/lov/forskrift act (list-form repeals).
    """
    if _period_is_date_or_abbr(rest, index):
        return True
    prev = rest[max(0, index - 8) : index]
    after = rest[index + 1 :].lstrip()
    if _TRAILING_ABBR_PERIOD_RE.search(prev):
        if re.match(r"(?:og|samt)\s+(?:lov|forskrift)\b", after, re.IGNORECASE):
            return True
        if REPEAL_ACT_HEAD_RE.match(after):
            return True
        return False
    if REPEAL_ACT_HEAD_RE.match(after):
        return True
    return False


def _iter_oppheves_bodies(text: str) -> list[str]:
    """Explicit repeal bodies after 'oppheves'; one act per body after splitting.

    Accepts ``oppheves lov …``, list intros (``oppheves:``, ``oppheves følgende
    lover:``), and ``oppheves eller endres følgende …:``. Does not treat a
    following ``Forskrifter gitt med hjemmel i lov A og lov B`` sentence as a
    repeal list.
    """
    bodies: list[str] = []
    for match in re.finditer(r"\boppheves\b", text, re.IGNORECASE):
        rest = text[match.end() :]
        # "oppheves:" / "Følgende lov oppheves: Midlertidig lov …"
        rest = rest.lstrip()
        if rest.startswith(":"):
            rest = rest[1:].lstrip()
        intro = OPPHEVES_INTRO_RE.match(rest)
        consumed = intro.end() if intro else 0
        rest = rest[consumed:]
        if rest.startswith(":"):
            rest = rest[1:].lstrip()
        if not re.match(r"(?:midlertidig\s+)?(?:lov|forskrift)\b", rest, re.IGNORECASE):
            continue
        index = 0
        while index < len(rest):
            char = rest[index]
            if char == ";":
                break
            if char == ".":
                if _oppheves_period_continues(rest, index):
                    index += 1
                    continue
                break
            index += 1
        body = _norm_space(rest[:index].rstrip(" ."))
        if body:
            bodies.extend(_split_repealed_acts(body))
    # Dedupe while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for body in bodies:
        key = body.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(body)
    return unique


def _trim_repealed_act_part(part: str) -> str:
    """Drop glue / Instruks tails that must not ride on a lov OPPHEVER target."""
    part = _norm_space(part).rstrip(" .,;")
    part = re.sub(
        r"\s+\b(?:fra\s+samme\s+tid|trår\s+i\s+kraft|gjelder\s+fra)\b.*$",
        "",
        part,
        flags=re.IGNORECASE,
    ).strip()
    # Do not merge a following "Instruks …" into a repealed lov target.
    part = re.split(r"\s+\bInstruks\b", part, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    # Drop trailing "og" / "samt" glue (including after Instruks cut).
    part = re.sub(r"\s+\b(?:og|samt)\b\s*$", "", part, flags=re.IGNORECASE).strip()
    return part.rstrip(" .,;")


def _split_repealed_acts(body: str) -> list[str]:
    """Split a repeal clause that lists several dated lov/forskrift acts."""
    text = _norm_space(body)
    if not text:
        return []
    starts = [m.start() for m in REPEALED_ACT_START_RE.finditer(text)]
    if len(starts) <= 1:
        trimmed = _trim_repealed_act_part(text)
        return [trimmed] if trimmed else [text]
    parts: list[str] = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        part = _trim_repealed_act_part(text[start:end])
        if part and re.search(r"\d{4}|\bnr\.?\s*\d+", part, re.I):
            parts.append(part)
    return parts or [text]


def _hjemmel_clause_body(text: str, start: int) -> str:
    """Return the hjemmel object clause starting at ``start`` (after 'hjemmel i').

    Stops at sentence/bullet boundaries and at soft stop words (etter, jf.,
    dersom, artikkel, …) so the object does not overrun into the next clause.
    En-dash section ranges (``§§ 17-1 – 17-13``) are kept intact.
    """
    rest = text[start:]
    index = 0
    while index < len(rest):
        char = rest[index]
        if char in ";\n•":
            break
        # Bullet-like " - " / " – " at a boundary — but not section ranges.
        if char in "-–—" and (index == 0 or rest[index - 1].isspace()):
            nxt = rest[index + 1 : index + 2]
            if not nxt or nxt.isspace():
                before = rest[:index].rstrip()
                after = rest[index + 1 :].lstrip()
                if re.search(rf"(?:§(?:\s*§)?\s*)?{SECTION_CORE}$", before, re.UNICODE) and re.match(
                    rf"(?:§(?:\s*§)?\s*)?{SECTION_CORE}", after, re.UNICODE
                ):
                    index += 1
                    continue
                break
        if char == ".":
            if _period_is_date_or_abbr(rest, index):
                index += 1
                continue
            break
        # New list item after a finished object ("… sanksjon overtrer …").
        if index > 0 and re.match(r"\bovertrer\b", rest[index:], re.IGNORECASE):
            break
        stop = _HJEMMEL_STOP_WORD_RE.match(rest, index)
        if stop and (index == 0 or rest[index - 1].isspace() or rest[index - 1] in ",;"):
            break
        index += 1
    return _norm_space(rest[:index])


def _is_generic_hjemmel_object(body: str) -> bool:
    """True for vacuous objects like 'denne lov', 'loven', 'dette kapittelet'."""
    return bool(_GENERIC_HJEMMEL_OBJECT_RE.match(_norm_space(body)))


def _hjemmel_is_non_authorization(text: str, match_start: int) -> bool:
    """True for ownership / transfer / 'uten at dette har hjemmel' (not structural auth)."""
    prefix = text[max(0, match_start - 32) : match_start]
    return bool(_NON_AUTH_HJEMMEL_PREFIX_RE.search(prefix))


def _expand_section_range_pair(left: str, right: str) -> list[str]:
    """Expand plain or chapter-dashed ranges; return [left, right] when not expandable."""
    if re.fullmatch(r"\d+", left) and re.fullmatch(r"\d+", right):
        lo, hi = int(left), int(right)
        if 0 < hi - lo <= 80:
            return [str(value) for value in range(lo, hi + 1)]
    left_m = re.fullmatch(r"(\d+)-(\d+)", left)
    right_m = re.fullmatch(r"(\d+)-(\d+)", right)
    if left_m and right_m and left_m.group(1) == right_m.group(1):
        lo, hi = int(left_m.group(2)), int(right_m.group(2))
        if 0 <= hi - lo <= 80:
            chap = left_m.group(1)
            return [f"{chap}-{value}" for value in range(lo, hi + 1)]
    return [left, right]


def _section_numbers_in_hjemmel_body(body: str) -> list[str]:
    """Extract § numbers from a hjemmel clause, tolerating ledd qualifiers and ranges."""
    text = _norm_space(body)
    if not text or _is_generic_hjemmel_object(text):
        return []
    # Strip ledd/punktum/bokstav qualifiers so list splitters see bare numbers.
    cleaned = _LEDD_QUAL_RE.sub(" ", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    numbers: list[str] = []
    seen: set[str] = set()

    def _add(num: str | None) -> None:
        if not num or num in seen:
            return
        seen.add(num)
        numbers.append(num)

    # Explicit "N til M" / en-dash / "N-M til N-K" ranges before generic scans.
    range_sep = rf"(?:\s+til\s+|\s*{DASH_RANGE}\s*)"
    for match in re.finditer(
        rf"(§(?:\s*§)?\s*)?({SECTION_CORE}){range_sep}(§(?:\s*§)?\s*)?({SECTION_CORE})",
        cleaned,
        re.IGNORECASE | re.UNICODE,
    ):
        left = _normalize_section_body(match.group(2))
        right = _normalize_section_body(match.group(4))
        for num in _expand_section_range_pair(left, right):
            _add(num)

    # "paragrafene 4 eller 6" / "paragrafene 4 og 6" without § marks.
    for match in re.finditer(
        rf"\bparagrafene\s+({SECTION_CORE})(?:\s*(?:,|/|\bog\b|\beller\b)\s*({SECTION_CORE}))+",
        cleaned,
        re.IGNORECASE | re.UNICODE,
    ):
        for part in re.findall(rf"({SECTION_CORE})", match.group(0), re.UNICODE):
            _add(_normalize_section_body(part))

    # Letter ranges "§ 12 a-c" before generic § tokens (those drop the hyphen range).
    letter_range_spans: list[tuple[int, int]] = []
    for match in LETTER_RANGE_RE.finditer(cleaned):
        letter_range_spans.append((match.start(), match.end()))
        for num in _expand_letter_range(match.group("num"), match.group("a"), match.group("b")):
            _add(num)

    # All remaining § tokens (incl. spaced §§).
    for match in re.finditer(
        rf"§(?:\s*§)?\s*({SECTION_BODY})", cleaned, re.UNICODE
    ):
        if any(match.start() < end and match.end() > start for start, end in letter_range_spans):
            continue
        _add(_normalize_section_body(match.group(1)))
    # List tails without a new § mark: ", 26", "og 30", "/ 31"
    # Only when the clause already introduced a § (avoid swallowing dates).
    if numbers or re.search(r"§", cleaned):
        for match in re.finditer(
            rf"(?:(?<=,)|(?<=\bog\b)|(?<=\beller\b)|(?<=/))\s*({SECTION_CORE})\b",
            cleaned,
            re.IGNORECASE | re.UNICODE,
        ):
            _add(_normalize_section_body(match.group(1)))

    return numbers


def _citation_names_foreign_law(citation: str) -> bool:
    """True when the citation text itself names a statute/regulation title."""
    text = _norm_space(citation)
    if not text:
        return False
    if re.search(
        r"[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå\-]*(?:loven|lova|forskriften|forskrifta)\b",
        text,
        re.I,
    ):
        return True
    if re.match(r"(?:lov|forskrift)\s+om\b", text, re.I):
        return True
    if re.match(r"(?:lov|forskrift)\s+\d{1,2}\.?\s+\w+\s+\d{4}", text, re.I):
        return True
    return False


def _parse_section_header(text: str) -> tuple[str, str] | None:
    match = SECTION_HEADER_RE.match(_norm_space(text))
    if not match:
        return None
    number = _normalize_section_body(match.group("body"))
    title = _norm_space(match.group("title") or "").lstrip(". ").strip()
    return number, title


def _parse_article_number(text: str) -> str | None:
    match = ART_NUM_RE.search(text)
    if not match:
        return None
    if match.group("roman"):
        return f"art-{match.group('roman').upper()}"
    num = match.group("num") or match.group("num2") or match.group("num3")
    return f"art-{num}" if num else None


def _has_class(tag: Tag, name: str) -> bool:
    classes = tag.get("class") or []
    if isinstance(classes, str):
        return name in classes.split()
    return name in classes


def _is_skipped(tag: Tag) -> bool:
    classes = set(tag.get("class") or [])
    if classes & SKIP_CLASSES:
        return True
    if tag.name in {"nav"} and any("index" in c or "toc" in c for c in classes):
        return True
    return False


def _is_regulation_href(href: str | None) -> bool:
    return bool(re.search(r"(?:^|/)forskrift/", href or "", re.IGNORECASE))


def _outside_address(href: str | None) -> str | None:
    """The address of a link to anything but a law or a regulation: an EU act, a treaty, a protocol, a file (issue #360)."""
    if not href or href.startswith("#") or LOV_HREF_RE.search(href) or LOV_ID_RE.search(href):
        return None
    return href


def _same_outside_address(one: str | None, other: str | None) -> bool:
    """True for two equal addresses. Lovdata writes some acts with a "*" ("eu/32014l0065*", "eu/32001*2157"); it counts as the same act."""
    if not one or not other or one == other:
        return one == other
    if "*" not in one + other:
        return False
    one, other = one.rstrip("*").lower(), other.rstrip("*").lower()
    return len(one) == len(other) and all(a == b or "*" in (a, b) for a, b in zip(one, other))


def _goes_to(node: dict[str, Any], href: str | None, law: str | None, section: str | None, chapter: str | None) -> bool:
    """True when a reference node goes to this place. A law and a regulation can have the same date and number."""
    if node.get("target_law") != law or str(node.get("target_section") or "").lower() != str(section or "").lower():
        return False
    if (node.get("target_chapter") or None) != (chapter or None):
        return False
    if not _same_outside_address(_outside_address(node.get("href")), _outside_address(href)):
        return False
    return not href or not node.get("href") or _is_regulation_href(node["href"]) == _is_regulation_href(href)


def _is_open(node: dict[str, Any], section: str | None, chapter: str | None) -> bool:
    """True when a reference node says no law, and nothing else that this place contradicts."""
    if node.get("target_law") or node.get("href") or node.get("target_chapter") or chapter:
        return False
    return not node.get("target_section") or str(node["target_section"]).lower() == str(section or "").lower()


class GraphBuilder:
    """Accumulate nodes/edges with globally unique IDs."""

    def __init__(self, lov_id: str | None = None) -> None:
        self.lov_id = lov_id
        self.nodes: list[dict[str, Any]] = []
        self.edges: list[dict[str, Any]] = []
        self._node_ids: set[str] = set()
        self._edge_keys: set[tuple[str, str, str]] = set()
        self._edge_ordinal = 0
        self._references: dict[str, list[dict[str, Any]]] = {}  # by the words of the citation, first made first
        self.section_ids_by_number: dict[str, list[str]] = {}
        # Edges made from links that go to a section of another document and whose own words are a section number alone,
        # each with every such link it was read from (issue #313). See mark_own_numbers.
        self.bare_links: dict[tuple[str, str, str], list[Tag]] = {}
        self._named_links: set[tuple[str, str, str]] = set()
        self.sections_with_words_left_out: list[str] = []
        self.pictures: set[int] = set()  # id() of each picture that the node of its section tells of
        self.acts_by_name: dict[str, str] = {}
        self.in_sections: set[int] = set()  # id() of each element that is a section of the graph: what stands in no such element is outside_text

    def count_pictures(self, element: Tag) -> None:
        """Say on the section made last how many pictures its element has. They are not carried, and the page says that they stand there (issue #516)."""
        found = _pictures(element)
        if found:
            self.nodes[-1]["pictures"] = len(found)
            self.pictures.update(id(p) for p in found)

    def say_where_the_ledd_stand(self, element: Tag) -> None:
        """Say on the section made last that its ledd stand inside numbered parts, so that no one counts the parts as ledd (issue #522)."""
        if _ledd_stand_inside_parts(element):
            self.nodes[-1]["ledd_inside_parts"] = True

    def add_node(self, node: dict[str, Any], *, allow_existing: bool = False) -> str:
        node_id = str(node["id"])
        if node_id in self._node_ids:
            if allow_existing:
                return node_id
            raise InputError(f"duplicate node id: {node_id}")
        self._node_ids.add(node_id)
        self.nodes.append(node)
        if node.get("type") == "section" and node.get("number"):
            self.section_ids_by_number.setdefault(str(node["number"]), []).append(node_id)
        return node_id

    def add_edge(
        self,
        edge_type: str,
        from_id: str,
        to_id: str,
        *,
        evidence: str | None = None,
    ) -> str | None:
        if from_id not in self._node_ids or to_id not in self._node_ids:
            return None
        key = (edge_type, from_id, to_id)
        if key in self._edge_keys:
            return None
        self._edge_keys.add(key)
        self._edge_ordinal += 1
        edge_id = f"edge:{edge_type}:{from_id}:{to_id}:{self._edge_ordinal}"
        edge: dict[str, Any] = {
            "id": edge_id,
            "type": edge_type,
            "from": from_id,
            "to": to_id,
        }
        if evidence:
            edge["evidence"] = evidence
        self.edges.append(edge)
        return edge_id

    def get_or_create_reference(
        self,
        citation: str,
        *,
        href: str | None = None,
        target_section: str | None = None,
        target_law: str | None = None,
        target_chapter: str | None = None,
    ) -> str | None:
        """The node for a citation: found by its words and by the place they go to.

        The place is the law, section and chapter (issue #345), or the whole address when the link goes to something that is
        not a law: an EU act has no law id (issue #360).
        """
        citation_norm = _norm_space(citation)
        if not citation_norm:
            return None
        same_words = self._references.setdefault(citation_norm.lower(), [])
        outside = _outside_address(href)
        known = bool(outside) or (target_law is not None and not str(target_law).startswith("other:"))
        node = next((n for n in same_words if _goes_to(n, href, target_law, target_section, target_chapter)), None) if known else None
        if node is None:
            # A citation that does not say its law takes the first node with its words, and a node that does not say its
            # law takes the law of the first link with its words.
            node = next((n for n in same_words[:1] if not known or _is_open(n, target_section, target_chapter)), None)
        if node is not None:
            if href and not node.get("href"):
                node["href"] = href
            if target_section and not node.get("target_section"):
                node["target_section"] = target_section
            if target_law and not node.get("target_law"):
                node["target_law"] = target_law
            return str(node["id"])
        ref_id = f"reference:{_slug(citation_norm)}"
        if same_words:
            # The same words, another place: "§ 7" of arvelova beside "§ 7" of another law (issue #345).
            place = "-".join(str(part) for part in (target_law, outside, target_section, target_chapter and f"kap{target_chapter}") if part)
            ref_id = f"{ref_id}--{'forskrift-' if _is_regulation_href(href) else ''}{_slug(place)}"
        if ref_id in self._node_ids:
            ref_id = f"{ref_id}-{len(self._references)}"
        resolved = self._is_own_law_resolvable(
            target_section, target_law, citation=citation_norm
        )
        self.add_node(
            {
                "id": ref_id,
                "type": "reference",
                "citation": citation_norm,
                "href": href,
                "target_section": target_section,
                "target_law": target_law,
                **({"target_chapter": target_chapter} if target_chapter else {}),
                "resolved": resolved,
            }
        )
        same_words.append(self.nodes[-1])
        return ref_id

    def _is_own_law_resolvable(
        self,
        target_section: str | None,
        target_law: str | None,
        *,
        citation: str | None = None,
    ) -> bool:
        """Resolve only when the citation is known to be this law.

        Unset target_law is own-law only when the citation does not name another
        statute. Named-law citations without href stay unresolved.
        """
        if not target_section:
            return False
        if target_law and str(target_law).startswith("other:"):
            return False
        if target_law and self.lov_id and target_law != self.lov_id:
            return False
        if (not target_law or str(target_law).startswith("other:")) and citation:
            if _citation_names_foreign_law(citation):
                return False
        if not target_law and citation and _citation_names_foreign_law(citation):
            return False
        ids = self.section_ids_by_number.get(str(target_section)) or []
        return len(ids) == 1

    def move_links_off_shared_numbers(self) -> int:
        """Take a link off a section whose number another section of the document also carries (issue #114).

        A link is placed while the document is read, and at that point only the first section with the number
        has been seen. The source names the number alone, so once all sections exist such a link is moved to a
        reference node that keeps the number and the link as written. The edge keeps its place and its running
        number. Returns how many edges were moved.
        """
        shared = {ids_id: number for number, ids in self.section_ids_by_number.items() if len(ids) > 1 for ids_id in ids}
        moved = 0
        kept: list[dict[str, Any]] = []
        for edge in self.edges:
            number = shared.get(edge["to"]) if edge["type"] != "CONTAINS" else None
            if number is None:
                kept.append(edge)
                continue
            evidence = str(edge.get("evidence") or "")
            reference = self.get_or_create_reference(
                evidence if "/" in evidence else f"§ {number}", href=evidence if "/" in evidence else None,
                target_section=number, target_law=self.lov_id)
            self._edge_keys.discard((edge["type"], edge["from"], edge["to"]))
            moved += 1
            key = (edge["type"], edge["from"], reference)
            if reference is None or key in self._edge_keys:
                continue  # the same link from the same place is already there
            self._edge_keys.add(key)
            ordinal = edge["id"].rsplit(":", 1)[1]
            kept.append({**edge, "to": reference, "id": f"edge:{edge['type']}:{edge['from']}:{reference}:{ordinal}"})
        self.edges[:] = kept
        return moved

    def note_link(self, source_id: str, anchor: Tag, label: str, target_law: str | None, target_section: str) -> None:
        """Remember a link to a section of another document, for mark_own_numbers."""
        if not target_law or target_law == self.lov_id:
            return
        key = (source_id, target_law, target_section.lower())
        if BARE_NUMBER_RE.fullmatch(label):
            self.bare_links.setdefault(key, []).append(anchor)
        else:
            self._named_links.add(key)

    def mark_own_numbers(self) -> int:
        """Set ``own_section_number`` on an edge whose link can as well mean a section of its own document (issue #313).

        That is: the link's words are a section number alone, the words beside it name no other document, and this
        document has a section with that number. The edge still goes where Lovdata's link goes. When the same section
        names the target in several places, all of them must be like this. Returns how many edges were marked.
        """
        numbers = {number.lower(): number for number in self.section_ids_by_number}
        references = {node["id"]: node for node in self.nodes if node["type"] == "reference"}
        marked = 0
        for edge in self.edges:
            target = references.get(edge["to"])
            if edge["type"] != "HENVISER_TIL" or target is None:
                continue
            key = (edge["from"], str(target.get("target_law")), str(target.get("target_section")).lower())
            links = self.bare_links.get(key)
            if not links or key in self._named_links or key[2] not in numbers:
                continue
            if all(names_no_other_document(*_text_beside(anchor)) for anchor in links):
                edge["own_section_number"] = numbers[key[2]]
                marked += 1
        return marked

    def resolve_references(self) -> None:
        """Mark same-law reference targets resolved once all sections exist.

        Other-law hrefs (target_law ≠ this law) and named-law citations without a
        confirming same-law id stay unresolved even if a local section shares the
        number.
        """
        for node in self.nodes:
            if node.get("type") != "reference":
                continue
            target = node.get("target_section")
            target_law = node.get("target_law")
            citation = node.get("citation")
            if target_law and str(target_law).startswith("other:"):
                node["resolved"] = False
                continue
            if target_law and self.lov_id and target_law != self.lov_id:
                node["resolved"] = False
                continue
            if (not target_law) and citation and _citation_names_foreign_law(citation):
                node["resolved"] = False
                continue
            if not target:
                node["resolved"] = False
                continue
            ids = self.section_ids_by_number.get(str(target)) or []
            node["resolved"] = len(ids) == 1


def _format_lov_id(y: str, m: str, d: str, n: str | None) -> str:
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}-{int(n or 0)}"


_KIND_FILENAME_RE = re.compile(r"(?:^|/)sf-\d{8}-", re.IGNORECASE)


def _kind_from_metadata(text: str) -> str | None:
    """Document kind stated by one Lovdata header field, or ``None`` when it does not say.

    Covers ``dd.eli`` (``/eli/forskrift/…``), ``dd.refid`` (``forskrift/…``),
    ``dd.legacyID`` (``FOR-…`` / ``LOV-…``) and ``dd.dokid`` (``SF/forskrift/…``,
    ``NL/lov/…``).
    """
    low = text.strip().lower()
    if not low:
        return None
    if "/eli/forskrift/" in low or low.startswith(("for-", "forskrift/")) or "/forskrift/" in low:
        return "forskrift"
    if "/eli/lov/" in low or low.startswith(("lov-", "lov/")) or "/lov/" in low:
        return "law"
    return None


def _detect_document_kind(soup: BeautifulSoup, source_hint: str | None = None) -> str:
    """Return ``forskrift`` when Lovdata metadata marks a regulation, else ``law``.

    The document's own header decides. The file path is used only when the
    header says nothing, and then only Lovdata's ``sf-YYYYMMDD-N`` filename
    pattern counts: a directory or a filename prefix must never turn a statute
    into a regulation.
    """
    for sel in ("dd.eli", "dd.refid", "dd.legacyID", "dd.dokid"):
        dd = soup.select_one(sel)
        if dd:
            kind = _kind_from_metadata(_text_of(dd))
            if kind:
                return kind
    if source_hint and _KIND_FILENAME_RE.search(source_hint):
        return "forskrift"
    return "law"


def _detect_lov_id(soup: BeautifulSoup, source_hint: str | None = None) -> str:
    legacy = soup.select_one("dd.legacyID")
    if legacy:
        legacy_text = _text_of(legacy)
        meta = LOV_ID_META_RE.search(legacy_text) or FOR_ID_META_RE.search(legacy_text)
        if meta:
            return _format_lov_id(*meta.groups())
    refid = soup.select_one("dd.refid")
    if refid:
        match = LOV_ID_RE.search(_text_of(refid)) or LOV_HREF_RE.search(_text_of(refid))
        if match:
            return _format_lov_id(*match.groups())
    for anchor in soup.find_all("a", href=True):
        match = LOV_ID_RE.search(anchor["href"]) or LOV_HREF_RE.search(anchor["href"])
        if match:
            return _format_lov_id(*match.groups())
    blob = soup.get_text(" ", strip=True)
    meta = LOV_ID_META_RE.search(blob) or FOR_ID_META_RE.search(blob)
    if meta:
        return _format_lov_id(*meta.groups())
    if source_hint:
        nl = re.search(r"(?:nl|sf)-(\d{4})(\d{2})(\d{2})-(\d+)", source_hint)
        if nl:
            return _format_lov_id(*nl.groups())
        path_match = re.search(r"(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?", source_hint)
        if path_match:
            return _format_lov_id(*path_match.groups())
    return "unknown-law"


def _detect_title(soup: BeautifulSoup) -> str:
    dd_title = soup.select_one("dd.title")
    if dd_title and _text_of(dd_title):
        return _text_of(dd_title)
    for h1 in soup.find_all("h1"):
        text = _text_of(h1)
        if text and "meny" not in text.lower() and "verktøy" not in text.lower():
            return text
    title = soup.find("title")
    if title:
        text = _text_of(title)
        return text.split(" - Lovdata")[0].strip() or text
    return "Ukjent lov"


def _detect_short_title(soup: BeautifulSoup) -> str | None:
    dd = soup.select_one("dd.titleShort")
    return _text_of(dd) or None


def _detect_ministries(soup: BeautifulSoup) -> list[str]:
    """The ministries Lovdata's header names (``dd.ministry``, "Departement"), as written and in its order.

    A few documents name more than one. The names are those Lovdata uses on the day of the pack, so an old act has
    today's ministry, and a regulation may have Stortinget or Statsministerens kontor. An empty list: the header names none.
    """
    dd = soup.select_one("dd.ministry")
    if dd is None:
        return []
    names = [_text_of(li) for li in dd.find_all("li")] or [_text_of(dd)]
    return list(dict.fromkeys(name for name in names if name))


def _detect_dokid(soup: BeautifulSoup) -> str | None:
    """Lovdata DokumentID (``dd.dokid``), e.g. ``SF/forskrift/2011-12-16-1256``."""
    dd = soup.select_one("dd.dokid")
    text = _text_of(dd) if dd else ""
    return text or None


def _eli_from_lov_id(lov_id: str, *, kind: str = "law") -> str | None:
    """Derive ELI path from lov_id when header ELI is absent (fixtures / legacy)."""
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})-(\d+)", lov_id)
    if not match:
        return None
    y, m, d, n = match.groups()
    segment = "forskrift" if kind == "forskrift" else "lov"
    return f"/eli/{segment}/{y}/{m}/{d}/{int(n)}"


def _canonical_eli(path_or_url: str) -> str:
    """Normalize any ELI string to ``https://lovdata.no/eli/…`` using the path."""
    text = _norm_space(path_or_url)
    if "/eli/" not in text:
        raise InputError(f"ELI missing /eli/ path: {path_or_url!r}")
    path = text[text.index("/eli/") :]
    path = path.split("?")[0].split("#")[0].rstrip("/")
    return f"{ELI_HOST}{path}"


def _detect_eli(soup: BeautifulSoup, *, lov_id: str, kind: str = "law") -> str:
    """Canonical ELI from Lovdata ``dd.eli`` (required on every law/forskrift node)."""
    dd = soup.select_one("dd.eli")
    if dd:
        text = _text_of(dd)
        if text and "/eli/" in text:
            return _canonical_eli(text)
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if "/eli/" in href:
            return _canonical_eli(href)
        label = _text_of(anchor)
        if label and "/eli/" in label:
            return _canonical_eli(label)
    derived = _eli_from_lov_id(lov_id, kind=kind)
    if derived:
        return _canonical_eli(derived)
    raise InputError(
        f"{kind} node missing ELI (no dd.eli / eli link for lov_id={lov_id!r})"
    )


def _unambiguous_single_iso_date(text: str | None) -> str | None:
    """Return YYYY-MM-DD only when the whole field is exactly one ISO date."""
    if not text:
        return None
    stripped = _norm_space(text).rstrip(" .;")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stripped):
        return stripped
    return None


def _detect_document_validity(
    soup: BeautifulSoup,
) -> tuple[str | None, str | None, str | None]:
    """Map Lovdata in-force / repeal metadata to valid_from / valid_to / raw.

    - ``date_in_force_raw`` ← verbatim ``dd.dateInForce`` text (never dropped)
    - ``valid_from`` ← ISO only when that field is an unambiguous single date
    - ``valid_to`` ← only when an explicit end/repeal date field exists
    Multi-date and prose values keep raw text and leave ``valid_from`` null.
    Never invent dates.
    """
    date_in_force = soup.select_one("dd.dateInForce")
    raw = _text_of(date_in_force) if date_in_force else None
    raw = raw or None
    valid_from = _unambiguous_single_iso_date(raw)
    valid_to: str | None = None
    # Reserved for future NLOD fields (e.g. ceased/repealed-to). Do not use
    # lastChangeInForce — that is the date of the latest amendment, not expiry.
    for sel in ("dd.dateTo", "dd.ceased", "dd.repealedTo", "dd.inForceTo"):
        dd = soup.select_one(sel)
        if dd:
            valid_to = _unambiguous_single_iso_date(_text_of(dd))
            if valid_to:
                break
    return valid_from, valid_to, raw


def _is_div_heading(tag: Tag) -> bool:
    return tag.name == "div" and tag.get("role") == "heading"


def _own_div_heading(parent: Tag) -> Tag | None:
    """The ``<div role="heading">`` that is this section's own heading, or None.

    It must be a child of the section itself, and not the header of a legal article, which the pack writes the
    same way at that depth. A section without an ``id`` gives None: a chapter id is taken from the source's anchor.
    """
    if not parent.get("id"):
        return None
    for child in parent.children:
        if isinstance(child, Tag) and _is_div_heading(child) and not _has_class(child, "legalArticleHeader"):
            return child
    return None


def _heading_of(parent: Tag, *, div_headings: bool = False, own_div: bool = False) -> tuple[str, str, str] | None:
    """Number, title and key of one ``<section>`` read as a heading, or None when it has no heading to read.

    Lovdata writes a heading below level 6 as ``<div role="heading" aria-level="7">``. With ``own_div`` such a
    heading is read when it is the section's own (issue #110). With ``div_headings`` it is also looked for
    further down, as for the headings above a section's own heading (issue #108).
    """
    heading = _own_div_heading(parent) if (own_div or div_headings) else None
    if heading is None and div_headings:
        heading = parent.find(
            lambda tag: bool(re.match(r"^h[1-6]$", tag.name))
            or (_is_div_heading(tag) and not _has_class(tag, "legalArticleHeader"))
        )
    elif heading is None:
        heading = parent.find(re.compile(r"^h[1-6]$"))
    if heading is not None and _is_div_heading(heading):
        # The pack breaks such a heading in two lines with <br/>: a line break stands for a space.
        text = _norm_space(" ".join(
            "" if isinstance(child, Tag) and child.name == "br" else _text_of(child) for child in heading.children
        ))
    else:
        text = _text_of(heading) if heading else ""
    match = CHAPTER_RE.match(text) if text else None
    section_key = parent.get("id") or parent.get("data-name") or "kap"
    if match:
        number, title = match.groups()
        return number, _norm_space(title), section_key
    data_name = parent.get("data-name") or ""
    if data_name.startswith("kap"):
        number = data_name.replace("kap", "")
        return number, text or f"Kapittel {number}", section_key
    if text:
        return section_key, text, section_key
    return None


def _chapter_context(article: Tag, lov_id: str) -> tuple[str, str, str]:
    for parent in article.parents:
        if not isinstance(parent, Tag) or parent.name != "section":
            continue
        found = _heading_of(parent, own_div=True)
        if found:
            return found
    return "0", "Uten kapittel", "0"


def _headings_above(article: Tag) -> list[tuple[str, str, str]]:
    """The headings above the section's own heading, nearest first (issue #108).

    Only a heading the source gives an ``id`` is returned: a chapter id is taken from the source's anchor and
    never made up. A heading without one is passed over, and the chain goes on to the next heading above it.
    """
    chain: list[tuple[str, str, str]] = []
    own_seen = False
    for parent in article.parents:
        if not isinstance(parent, Tag) or parent.name != "section":
            continue
        if not own_seen:
            # The section's own heading is the one ``_chapter_context`` gives.
            own_seen = _heading_of(parent, own_div=True) is not None
            continue
        found = _heading_of(parent, div_headings=True)
        if found and parent.get("id"):
            chain.append(found)
    return chain


def _add_headings_above(
    builder: GraphBuilder, law_node_id: str, lov_id: str, nesting: dict[str, list[tuple[str, str, str]]]
) -> None:
    """Add a chapter node for each heading that stands above another heading, and the edge between the two.

    Run last for a document, so that no edge made before it gets another number in its id.
    """
    by_id = {node["id"]: node for node in builder.nodes if node.get("type") == "chapter"}
    for lower_id, chain in nesting.items():
        child_id = lower_id
        for number, title, key in chain:
            upper_id = f"chapter:{lov_id}:{_slug(str(key))}"
            child = by_id[child_id]
            if upper_id == child_id or "parent_chapter_id" in child:
                # The same anchor twice, or the headings above this one are already in from another chapter.
                break
            if upper_id not in by_id:
                by_id[upper_id] = {"id": upper_id, "type": "chapter", "law_id": law_node_id, "number": str(number), "title": title}
                builder.add_node(by_id[upper_id])
                builder.add_edge("CONTAINS", law_node_id, upper_id)
            child["parent_chapter_id"] = upper_id
            builder.add_edge("CONTAINS", upper_id, child_id)
            child_id = upper_id


def _article_section_id(article: Tag, lov_id: str) -> str:
    """Stable unique section id using element id / ancestor path / Lovdata URL."""
    # Prefer document-unique HTML id (Lovdata URLs can collide across treaty parts).
    html_id = article.get("id")
    if html_id:
        return f"section:{lov_id}:{html_id}"
    parts: list[str] = []
    for parent in reversed(list(article.parents)):
        if isinstance(parent, Tag) and parent.name == "section":
            parts.append(parent.get("id") or parent.get("data-name") or "sec")
    parts.append(article.get("data-name") or "article")
    if any(parts):
        return f"section:{lov_id}:{_slug('/'.join(parts))}"
    url = article.get("data-lovdata-url") or article.get("data-lovdata-URL")
    if url:
        return f"section:{_slug(url)}"
    raise InputError("legalArticle missing id/data-name for stable section id")


def _section_addresses(soup: BeautifulSoup, articles: Iterable[Tag]) -> dict[int, str]:
    """The address of each article, chapter or part at Lovdata, by ``id()`` of its element (issue #411).

    Built from three things the file itself states: its ``<base href>``, its RefID (``lov/2011-06-24-30``) and the
    article's own path (``data-lovdata-URL``, ``NL/lov/2011-06-24-30/§3-2a``: the DokumentID and the article's place in
    the document). Put together they are the form the packs' own links to a section have, ``lov/2011-06-24-30/§3-2a``
    under the same base. If one of them is missing, or they do not agree, there is no address. An address that several
    articles of the document share names none of them, so none of them gets it. Nothing is asked of lovdata.no.
    """
    base = soup.find("base", href=True)
    ref = soup.select_one("dd.refid")
    refid, dokid = _text_of(ref) if ref else "", _detect_dokid(soup) or ""
    if base is None or base["href"] != f"{ELI_HOST}/" or not refid or dokid.partition("/")[2] != refid:
        return {}
    places: dict[int, str] = {}
    for article in articles:
        path = article.get("data-lovdata-url") or article.get("data-lovdata-URL") or ""
        place = path.removeprefix(f"{dokid}/")
        if place and place != path:
            places[id(article)] = place
    shared = Counter(places.values())
    return {key: f"{base['href']}{refid}/{place}" for key, place in places.items() if shared[place] == 1}


def _is_list(tag: Tag) -> bool:
    return tag.name in {"ol", "ul"} or _has_class(tag, "listArticle") or _has_class(tag, "defaultList")


def _spaced_words(strings: Iterable[str | None]) -> str:
    """The strings of the file as one text with a space between them; None stands where a block begins or ends.

    Where the next string opens with ``. , ; :`` and the file has no space and no block before it, none is put there (issue #1530):
    "<a>lov …</a>." is "lov ….", and a space the file does have is kept.
    """
    found: list[str] = []
    apart = True  # whether the file itself parts the next word from the one before
    for string in strings:
        if string is None:
            apart = True
            continue
        word = string.strip()
        if not word:
            apart = apart or bool(string)
            continue
        if found and (apart or string[0].isspace() or word[0] not in ".,;:"):
            found.append(" ")
        found.append(word)
        apart = string[-1].isspace()
    return _norm_space("".join(found))


def _strings_and_blocks(tag: Tag) -> Iterable[str | None]:
    """The strings under ``tag``, without those in a footnote mark or a note, however deep it stands (issue #501); None where a block or a line begins or ends."""
    edge = tag.name in _BLOCK_TAGS or tag.name in {"br", "th", "blockquote"}
    if edge:
        yield None
    for child in tag.children:
        if isinstance(child, Tag):
            if not _is_skipped(child):
                yield from _strings_and_blocks(child)
        elif type(child) is NavigableString:
            yield str(child)
    if edge:
        yield None


def _ledd_own_text(legal_p: Tag) -> str:
    """Text of a ledd excluding nested list items (space-join avoids glued continuations)."""
    strings: list[str | None] = []
    for child in legal_p.children:
        if isinstance(child, NavigableString):
            strings.append(str(child))
        elif isinstance(child, Tag) and not _is_skipped(child):
            strings.extend([None] if _is_list(child) else _strings_and_blocks(child))
    return _spaced_words(strings)


def _words_and_lists(node: Tag, *, spaced: bool = False) -> list[str | Tag]:
    """The words of ``node`` and the lists in it, in the order they stand, with a space where a block begins or ends.

    Each ledd inside a point is a piece of its own, and so is a heading (issue #500); the cells of a table are not. With ``spaced`` the words are joined as ``_ledd_own_text`` joins them.
    """
    pieces: list[str | Tag] = []
    words: list[str | None] = []  # None: a block begins or ends; only kept apart from the words when spaced

    def flush() -> None:
        text = _spaced_words(words) if spaced else _norm_space("".join(words))
        words.clear()
        if text:
            pieces.append(text)

    def walk(tag: Tag, in_table: bool = False) -> None:
        for child in tag.children:
            if isinstance(child, NavigableString):
                words.append(str(child))
            elif isinstance(child, Tag) and not _is_skipped(child):
                if child.name in {"ol", "ul"}:
                    flush()
                    pieces.append(child)
                    continue
                edge = child.name in _BLOCK_TAGS or child.name in {"br", "th", "blockquote"}
                between = (None if spaced else " ") if edge else ""
                ledd = not spaced and not in_table and bool(set(child.get("class") or []) & _LINES_IN_A_POINT)
                if ledd:
                    flush()
                words.append(between)
                walk(child, in_table or child.name == "table")
                words.append(between)
                if ledd or (_has_class(child, "miscHeadline") and not spaced):
                    flush()

    walk(node)
    flush()
    return pieces


def _points_of(items: Tag, ledd_key: str | None) -> list[tuple[str, str, str | None, str | None]]:
    """The points of a list in reading order, each with its own words only (issue #471).

    A point's own points follow it as blocks of their own. Words that stand after those are a block without a label.
    A point that opens with a list has no words to carry its label, so the first point under it carries both ("1. a.").
    """
    blocks: list[tuple[str, str, str | None, str | None]] = []
    for li in items.find_all("li", recursive=False):
        value = li.get("data-name") or li.get("value")
        label = str(value) if value is not None else None
        for piece in _words_and_lists(li):
            if isinstance(piece, Tag):
                under = _points_of(piece, ledd_key)
                if under and label is not None:
                    text, kind, first, _ = under[0]
                    under[0] = (text, kind, f"{label} {first}" if first else label, ledd_key)
                    label = None
                blocks.extend(under)
            else:
                blocks.append((piece, "punkt", label, ledd_key))
                label = None
    return blocks


# The blocks of words in a point: each is a line.
_LINES_IN_A_POINT = frozenset({"legalP", "numberedLegalP", "defaultP", "centeredP", "leddfortsettelse"})
MARGIN_NUMBER = "nummer"  # the kind of a block in an article with its number in the margin
OTHER_BLOCK = "avsnitt"  # the kind of a text block that the pack does not mark as a ledd or a point
# Articles that only hold other blocks: text marked as changed, and a section of another act as it is to read.
_HOLDS_BLOCKS = frozenset({"document-change", "change", "futureLegalArticle"})
# Spans that stand as a line of their own beside blocks.
_LINE_CLASSES = frozenset({"data-marginOriginalId", "miscHeadline", "futureLegalArticleHeader", "futuretitle"})
_NOT_COMPARED_RE = re.compile(r"\s+|[–—*-]")


def _is_ledd(tag: Tag) -> bool:
    return tag.name == "article" and (_has_class(tag, "legalP") or _has_class(tag, "numberedLegalP"))


def _ledd_blocks(tag: Tag, ledd_key: str) -> list[tuple[str, str, str | None, str | None]]:
    """A ledd in reading order: its words, the points of each list where the list stands, and the words after a list.

    Words after a list are of kind ``fortsettelse``: they belong to the ledd and are not a new one (issue #487).
    """
    if not tag.find(["ol", "ul"]):
        text = _ledd_own_text(tag) or _text_of(tag)
        return [(text, "ledd", None, None)] if text else []
    blocks: list[tuple[str, str, str | None, str | None]] = []
    kind, parent = "ledd", None
    for piece in _words_and_lists(tag, spaced=True):
        if isinstance(piece, Tag):
            blocks.extend(_points_of(piece, ledd_key))
        else:
            blocks.append((piece, kind, None, parent))
            kind, parent = "fortsettelse", ledd_key
    return blocks


def _with_whole_ledd(blocks: Iterable[tuple[str, str, str | None, str | None]]) -> list[tuple[str, str]]:
    """The blocks as (text, kind), each ledd as one text with its words after a list: what the readers of conditions and references read."""
    whole: list[tuple[str, str]] = []
    ledd = -1
    for text, kind, *_ in blocks:
        if kind == "fortsettelse" and ledd >= 0:
            whole[ledd] = (f"{whole[ledd][0]} {text}", "ledd")
            continue
        if kind == "ledd":
            ledd = len(whole)
        whole.append((text, "ledd" if kind == "fortsettelse" else kind))
    return whole


def _margin_point_blocks(tag: Tag) -> list[tuple[str, str, str | None, str | None]]:
    """An article with its number in the margin ("1.1."): a ``nummer`` with that number, each block in it a line of its own (issue #488).

    The ledd in it stand inside the number, as in "nr. 1.1 andre ledd". They are not ledd of the section, so the kind is one of its own.
    """
    number = tag.find("span", class_="data-marginOriginalId", recursive=False)
    label = _text_of(number) or None if number else None
    blocks: list[tuple[str, str, str | None, str | None]] = []
    for part in _runs(tag):
        if part is number or (isinstance(part, Tag) and _is_skipped(part)):
            continue
        for piece in [part] if isinstance(part, str) or part.name in {"ol", "ul"} else _words_and_lists(part):
            under = _points_of(piece, None) if isinstance(piece, Tag) else [(piece, MARGIN_NUMBER, None, None)]
            if under and label is not None:
                text, _, first, _ = under[0]
                under[0] = (text, MARGIN_NUMBER, f"{label} {first}" if first else label, None)
                label = None
            blocks.extend(under)
    return blocks or ([(label, MARGIN_NUMBER, None, None)] if label else [])


def _runs(tag: Tag) -> list[str | Tag]:
    """What stands right under ``tag``: each block, and the running words between blocks as one text."""
    found: list[str | Tag] = []
    words: list[str] = []
    for child in [*tag.children, None]:
        if isinstance(child, Tag) and _is_skipped(child):
            continue
        apart = child is None or (isinstance(child, Tag) and (child.name in _BLOCK_TAGS or child.name in {"blockquote", "footer"} or bool(set(child.get("class") or []) & _LINE_CLASSES)))
        if not apart:
            words.append(" " if isinstance(child, Tag) and child.name == "br" else _raw_words(child))
            continue
        text = _norm_space("".join(words))
        words.clear()
        if text:
            found.append(text)
        if child is not None:
            found.append(child)
    return found


def _raw_words(node: Tag | NavigableString) -> str:
    if isinstance(node, Tag):
        return "" if _is_skipped(node) else "".join(_raw_words(child) for child in node.children)
    return str(node) if type(node) is NavigableString else ""


def _is_own_heading(tag: Tag) -> bool:
    """The heading of the section, or of a part under it: it is the title of a node and not a line of the text."""
    return _has_class(tag, "legalArticleHeader") or (
        tag.parent is not None and tag.parent.name == "section" and (bool(re.match(r"^h[1-6]$", tag.name)) or _is_div_heading(tag))
    )


def _section_blocks(section: Tag, *, act: bool = False) -> list[tuple[str, str, str | None, str | None]]:
    """Every text block under a section as (text, kind, list_label, parent_ledd_key), in the order of the source (issue #488).

    What the pack marks as a ledd is a ``ledd``; so is a ``defaultP`` in an act without section markup (``act``), where the
    pack marks nothing better. Any other block is an ``avsnitt``: it is read, whatever its markup, and not counted as a ledd.
    """
    blocks: list[tuple[str, str, str | None, str | None]] = []
    ledd_index = 0

    def read(parent: Tag) -> None:
        nonlocal ledd_index
        for part in _runs(parent):
            if isinstance(part, str):
                blocks.append((part, OTHER_BLOCK, None, None))
            elif _is_own_heading(part):
                continue
            elif part.name in {"ol", "ul"}:
                blocks.extend(_points_of(part, None))
            elif _is_ledd(part) or (act and _has_class(part, "defaultP")):
                ledd_index += 1
                blocks.extend(_ledd_blocks(part, f"ledd-{ledd_index}"))
            elif _has_class(part, "marginIdArticle"):
                blocks.extend(_margin_point_blocks(part))
            elif part.name in {"section", "div", "blockquote", "footer"} or set(part.get("class") or []) & _HOLDS_BLOCKS:
                read(part)
            elif _has_class(part, "leddfortsettelse") and ledd_index:
                blocks.extend(_other_blocks(part, "fortsettelse", f"ledd-{ledd_index}"))
            else:
                blocks.extend(_other_blocks(part))

    read(section)
    return blocks


_PART_IN_BRACKETS_RE = re.compile(r"[\W_]*\(\w+\)\s*")  # "(1)", also "*(3)"
_HEADING_LIMIT = 120
# Verbs a short ledd is written with, beside those of ``_VERB``: the ones that stand most often in the packs of 26 December 2026, and
# "-es" ("beregnes"), but not a genitive ("partenes") or "felles". Only looked for in words that end in a full stop (issue #625).
_SENTENCE_VERB_RE = re.compile(
    r"\b(?:avgjør|avgjer|avviser|behandler|behandlar|beholder|bekrefter|benytter|beskriver|bestemmer|betaler|betyr|bortfaller|bruker|bør|dekker|faller|fastset|fastsetter|fatter|foreligger|foreslår|foretas|forfaller|"
    r"forstås|fremgår|framgår|fører|følger|følgjer|gir|gjev|gjer|gjør|godkjenner|heftar|hefter|hører|inneholder|inngår|innkaller|innstiller|innebærer|kommer|krever|krev|leder|legger|medfører|menes|mister|"
    r"mottar|omfatter|omfattar|oppfyller|opphører|oppnemner|oppnevner|oppstår|plikter|pålegger|regulerer|representerer|skjer|skriv|skriver|står|sørger|søker|tas|teller|tel|tilbyr|tilfaller|tildeler|tilsvarer|"
    r"treffer|treng|trenger|utferdiger|utgjør|utgjer|utnemner|utpeker|utsteder|uttas|velger|vert|vil|vedtar|viser|vurderer)\b|\b(?!felles\b)[a-zæøå]{2,}(?<!en)es\b")
_SENTENCE_WORDS = 6   # with more words than this, and a full stop, it is a sentence whatever its verb
_ENDS_AS_A_HEADING_RE = re.compile(r"\bjf\. [^.]*(?:§+ ?[\w-]+)?\.$|\b(?:m\. ?m|m\. ?v|mv|osv|o\. ?l)\.$", re.IGNORECASE)  # "Karakterforbedring jf. forskrift … § 16.", "Inngjerding m.m."


def _is_a_sentence(words: str) -> bool:
    """A full stop and a verb, or a full stop and more words than a heading mostly has. Not when it stands in brackets."""
    if not words.endswith(".") or words.startswith("("):
        return False
    return bool(_SENTENCE_VERB_RE.search(words)) or len(words.split()) > _SENTENCE_WORDS and not _ENDS_AS_A_HEADING_RE.search(words)


def _opens_with_a_heading(part: Tag) -> tuple[bool, Tag | None]:
    """Whether the words after "(1)", before any block or list in the part, are a heading: short, without a verb of ``_VERB`` and no sentence. And that block."""
    words, after = [], None
    for child in part.children:
        if isinstance(child, Tag) and child.name in {"article", "ol", "ul", "table"}:
            after = child
            break
        words.append(child.get_text() if isinstance(child, Tag) else str(child))
    heading = _PART_IN_BRACKETS_RE.sub("", without_markers(_norm_space("".join(words))), count=1)
    return 0 < len(heading) <= _HEADING_LIMIT and not re.search(_VERB, f" {heading}", re.IGNORECASE) and not _is_a_sentence(heading), after


def _ledd_stand_inside_parts(element: Tag) -> bool:
    """True when a section is divided into numbered parts that are not ledd themselves, so that its ledd cannot be counted (issue #522).

    A part written "(1)" is a ledd, and a ``legalP`` in it is a further paragraph of that ledd. Parts of two kinds are not ledd:
    those with another number ("5.1", "2.", "A.", "«3."), and those where "(1)" has a heading and the text stands in a ``legalP``
    under it ("(1) (Feriepengegrunnlaget)" in ferieloven § 10). One such heading among ledd changes nothing: the first part must have one.
    """
    parts = [p for p in element.find_all("article", class_="numberedLegalP")
             if p.find_parent("article", class_=["legalP", "numberedLegalP"]) is None and p.find_parent("li") is None and not _is_skipped(p)]
    if not any(_PART_IN_BRACKETS_RE.match(without_markers(_text_of(p))) for p in parts):
        return bool(parts)
    opened = [_opens_with_a_heading(p) for p in parts]
    return opened[0][0] and any(heading and after is not None and _has_class(after, "legalP") for heading, after in opened)


def _other_blocks(tag: Tag, kind: str = OTHER_BLOCK, ledd_key: str | None = None) -> list[tuple[str, str, str | None, str | None]]:
    """A block that is no ledd of its own: its words, and the points of the lists in it."""
    return [
        block
        for piece in _words_and_lists(tag)
        for block in (_points_of(piece, ledd_key) if isinstance(piece, Tag) else [(piece, kind, None, ledd_key)])
    ]


def _act_blocks(section: Tag) -> list[tuple[str, str, str | None, str | None]]:
    """The text blocks of a part of an act that has no section markup, without those that only show that something is left out."""
    return [block for block in _section_blocks(section, act=True) if block[1] in {"punkt", MARGIN_NUMBER} or block[0] not in {"– – –", "- - -"}]


def _signs(text: str) -> str:
    return _NOT_COMPARED_RE.sub("", unescape(text))


def _is_empty_point(li: Tag) -> bool:
    """A point with its number and nothing in it: no words, no note and no picture, as "e." in article 58 no. 1 of forskrift 2022-04-07-636.

    Under a section the readers make no text of it, so its number is not a word that is left out. (The reader of the text outside the sections
    keeps the number.) A point with anything in it is compared as before.
    """
    return not li.get_text().strip() and li.find("img") is None


def _source_signs(section: Tag) -> str:
    """The words under a section as they stand in the file, with the number of each point: no spaces, dashes or Lovdata's notes.

    It knows no kind of block, so a block the readers above do not know is in it all the same.
    """
    found: list[str] = []

    def walk(tag: Tag) -> None:
        for child in tag.children:
            if isinstance(child, Tag):
                if _is_skipped(child) or _is_own_heading(child):
                    continue
                if child.name == "li" and not _is_empty_point(child):
                    found.append(str(child.get("data-name") or child.get("value") or ""))
                walk(child)
            elif type(child) is NavigableString:
                found.append(str(child))

    walk(section)
    return _signs("".join(found))


def _leaves_words_out(section: Tag, blocks: Iterable[tuple[str, str, str | None, str | None]]) -> bool:
    """Is a word of the section missing in its blocks, or out of its order?

    Signs the blocks have and the source does not are let through: some readers keep a footnote mark (issue #501).
    """
    read = iter(_signs("".join(f"{label or ''}{text}" for text, _, label, _ in blocks)))
    return not all(sign in read for sign in _source_signs(section))


_ROW = "\ue000"  # stands where a table row begins until the lines are written; a sign no text has


def _is_heading_of_section(tag: Tag) -> bool:
    return isinstance(tag, Tag) and _is_own_heading(tag) and not _has_class(tag, "legalArticleHeader")


def _pictures(tag: Tag) -> list[Tag]:
    """The pictures under an element, or the element itself (issue #516). The little sign for a file type inside a link is no picture of the law."""
    found = [tag] if tag.name == "img" else tag.find_all("img")
    return [p for p in found if not any(_is_skipped(e) for e in p.parents if isinstance(e, Tag))
            and (re.search(r"\d", str(p.get("src") or "")) or p.find_parent("a") is None)]


def _outside_signs(main: Tag, in_sections: set[int]) -> str:
    """The words of a document that stand in no section of the graph, as they are in the file, headings and all.

    Left out are the document's own title and a heading over sections: those are the titles of other nodes. It knows no kind
    of block and nothing of how the text is divided, so what the reader below does not know is in it all the same.
    """
    found: list[str] = []

    def walk(tag: Tag) -> None:
        for child in tag.children:
            if isinstance(child, Tag):
                if _is_skipped(child) or id(child) in in_sections or (tag is main and child.name == "h1"):
                    continue
                if _is_heading_of_section(child) and any(id(e) in in_sections for e in tag.find_all(["article", "section"])):
                    continue
                if child.name == "li":
                    found.append(str(child.get("data-name") or child.get("value") or ""))
                walk(child)
            elif type(child) is NavigableString:
                found.append(str(child))

    walk(main)
    return _signs("".join(found))


def _outside_texts(soup: BeautifulSoup, in_sections: set[int], document_id: str) -> tuple[list[dict[str, Any]], bool]:
    """The text of a document that stands outside its sections, as nodes in the order of the source, and whether a word is left out (issue #515).

    That is annexes, EU acts, remarks, and words before, between or after the sections. One node is the text that stands together
    under one heading: a heading or a section that comes between divides it. A heading with nothing under it is a node with no text.
    ``after_sections`` says how many of the document's sections come before it. The words are compared with the file.

    A text about private persons (``private_persons``) is not carried: its node has ``withheld`` and no text. A name that was read and
    may not be shown is taken out, and ``names_left_out`` says in how many places. Both are compared with the source's own words all the same.
    A table has one line per row, with " | " between the cells. The file's tree is taken apart here, so this is read last.
    """
    main = soup.find("main", class_="documentBody")
    if main is None:
        return [], False
    in_file = _outside_signs(main, in_sections)
    containers = [main, *(s for s in main.find_all("section") if id(s) not in in_sections)]
    addresses = _section_addresses(soup, containers[1:])
    over_sections = {id(c): any(id(e) in in_sections for e in c.find_all(["article", "section"])) for c in containers}
    # (the element, the elements above it, sections before, the parts of its text)
    runs: list[tuple[Tag, list[Tag], int, list[Any]]] = []
    titles: dict[int, str] = {}
    seen = 0

    def walk(container: Tag, above: list[Tag]) -> None:
        nonlocal seen
        titles[id(container)] = " ".join(str(w) for h in container.children if _is_heading_of_section(h) for w in _words_and_lists(h))
        parts: list[Any] = []
        first = len(runs), seen

        def end() -> None:
            if any(_signs(_raw_words(part)) or (isinstance(part, Tag) and _pictures(part)) for part in parts):
                runs.append((container, above, seen, list(parts)))
            parts.clear()

        def read(tag: Tag) -> None:
            nonlocal seen
            for part in list(tag.children):
                if not isinstance(part, Tag):
                    parts.append(part)
                elif _is_skipped(part) or _is_heading_of_section(part) or (tag is main and part.name == "h1"):
                    continue
                elif id(part) in in_sections:
                    end()
                    seen += 1 + sum(1 for e in part.find_all(["article", "section"]) if id(e) in in_sections)
                elif part.name == "section":
                    end()
                    walk(part, [*above, container])
                elif part.find(lambda e: e.name == "section" or id(e) in in_sections):
                    read(part)  # a block that only holds sections
                else:
                    parts.append(part)

        read(container)
        end()
        if titles[id(container)] and first == (len(runs), seen):
            runs.append((container, above, seen, []))

    walk(main, [])
    nodes: list[dict[str, Any]] = []
    said: list[str] = []
    told: set[int] = set()
    times: Counter[str] = Counter()
    for container, above, before, parts in runs:
        holder = soup.new_tag("div")
        for part in parts:
            holder.append(part.extract())
        for note in [e for e in holder.find_all(True) if _is_skipped(e)]:
            note.extract()  # footnote marks and notes on changes, wherever they stand
        holder.smooth()  # the words on each side of a mark are one text again, with no space put between them
        for point in holder.find_all("li"):
            number = point.get("data-name") or point.get("value")
            if number and not _raw_words(point).strip():  # a point to fill in, or taken out: its number is all it says
                point.string = str(number)
                del point["data-name"], point["value"]
        tables, pictures = holder.find_all("table"), len(_pictures(holder))
        for row in holder.find_all("tr"):
            row.insert(0, NavigableString(_ROW))
            for cell in row.find_all(["td", "th"], recursive=False)[1:]:
                cell.insert_before(NavigableString(" | "))
        blocks = _section_blocks(holder)
        lines = [line.strip() for words, _, label, _ in blocks for line in (f"{label} {words}" if label else words).split(_ROW)]
        text = "\n".join(line for line in lines if line.strip(" |"))
        anchor = container.get("id") or next((p["id"] for p in container.parents if isinstance(p, Tag) and p.get("id")), None) or "dokument"
        times[anchor] += 1
        address = addresses.get(id(container))
        nodes.append({
            "id": f"outside_text:{document_id}:{_slug(anchor)}" + (f"--{times[anchor]}" if times[anchor] > 1 else ""),
            "type": "outside_text", "law_id": document_id, "ordinal": len(nodes) + 1, "after_sections": before,
            "title": titles[id(container)] or None, "headings_above": [titles[id(e)] for e in above if titles[id(e)]], "part": times[anchor], "text": text or None, "tables": len(tables),
            "source_anchor": container.get("id"),
            **({"pictures": pictures} if pictures else {}),
            **({"lovdata_url": address, "lovdata_url_built_by": "connector"} if address else {}),
        })
        shown, places = without_held_names(text, nodes[-1]["id"])
        if is_about_private_persons(titles[id(container)], shown, len(tables), nodes[-1]["id"]):
            nodes[-1].update(text=None, tables=0, withheld=PRIVATE_PERSONS)
        elif places:
            nodes[-1].update(text=shown, names_left_out=places)
        # each heading once, where it first stands; one over sections is no part of what is compared
        said += [titles[id(e)] for e in [*above, container] if id(e) not in told and not over_sections[id(e)]]
        told.update(id(e) for e in [*above, container])
        said.append(text)
    return nodes, _signs("".join(said)).replace("|", "") != in_file.replace("|", "")


def _extract_conditions(builder: GraphBuilder, parent_id: str, texts: Iterable[str]) -> None:
    ordinal = 0
    for text in texts:
        match = CONDITION_TRIGGER_RE.search(text)
        if not match:
            continue
        ordinal += 1
        trigger = (match.group("trigger") or match.group("trigger2") or "").lower()
        condition_id = f"condition:{parent_id}:{ordinal}"
        builder.add_node(
            {
                "id": condition_id,
                "type": "condition",
                "parent_id": parent_id,
                "text": text,
                "trigger": trigger or None,
            }
        )
        builder.add_edge("CONTAINS", parent_id, condition_id, evidence="conditional phrasing")


# A link whose words are a section number and nothing else: "§ 3-2", "§§ 6", "13".
BARE_NUMBER_RE = re.compile(rf"§{{0,2}}\s*{SECTION_BODY}", re.UNICODE)
_BLOCK_TAGS = frozenset({"article", "section", "div", "p", "li", "ul", "ol", "table", "tr", "td", "h1", "h2", "h3", "h4", "h5", "h6"})


def _text_beside(anchor: Tag) -> tuple[str, str]:
    """The text of the section before and after a link, with a line break between blocks and without Lovdata's notes."""
    section = anchor.find_parent("article", class_="legalArticle") or anchor.find_parent("section") or anchor.parent
    before: list[str] = []
    after: list[str] = []
    side = before

    def walk(node: Tag) -> None:
        nonlocal side
        for child in node.children:
            if child is anchor:
                side = after
            elif isinstance(child, NavigableString):
                side.append(str(child))
            elif isinstance(child, Tag) and not _is_skipped(child) and not _has_class(child, "changesToParent"):
                block = child.name in _BLOCK_TAGS
                if block:
                    side.append("\n")
                walk(child)
                if block:
                    side.append("\n")

    walk(section)
    return tuple(re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]+", " ", "".join(part))) for part in (before, after))


def _href_law_id(href: str | None) -> str | None:
    if not href:
        return None
    match = LOV_HREF_RE.search(href) or LOV_ID_RE.search(href)
    if not match:
        return None
    return _format_lov_id(*match.groups())


def _resolve_internal_section(
    builder: GraphBuilder,
    number: str | None,
    *,
    target_law: str | None = None,
    citation: str | None = None,
) -> str | None:
    """Resolve locally only when the law is known to be this law.

    Law-unknown citations may resolve only when the text does not name another
    statute (``citation``) and ``target_law`` is not a foreign/other marker.
    """
    if not number:
        return None
    if target_law and str(target_law).startswith("other:"):
        return None
    if target_law and builder.lov_id and target_law != builder.lov_id:
        return None
    if not target_law and citation and _citation_names_foreign_law(citation):
        return None
    ids = builder.section_ids_by_number.get(number) or []
    if len(ids) == 1:
        return ids[0]
    return None


def _is_junk_named_law(label: str) -> bool:
    """Drop false 'lov/forskrift om …' captures (e.g. 'forskrift om a' / 'forskrift om at')."""
    low = _norm_space(label).lower()
    match = re.match(r"(?:lov|forskrift)\s+om\s+(.+)$", low, re.UNICODE)
    if not match:
        return False
    rest = match.group(1).strip()
    if not rest:
        return True
    first = rest.split()[0]
    if first in _JUNK_OM_TAILS:
        return True
    if len(first) <= 1:
        return True
    return False


def _law_uses_dashed_sections(builder: GraphBuilder, target_law: str | None) -> bool:
    """True when the *current* law graph has dashed § numbers (e.g. 3-2). Other laws unknown → False."""
    if target_law and builder.lov_id and target_law != builder.lov_id:
        return False
    return any("-" in num for num in builder.section_ids_by_number)


def _expand_plain_range(
    start: str,
    end: str,
    *,
    builder: GraphBuilder,
    target_law: str | None,
) -> list[str]:
    """Expand N-M to inclusive integers when the target has no dashed § numbering."""
    if not (start.isdigit() and end.isdigit()):
        return [f"{start}-{end}"]
    lo, hi = int(start), int(end)
    if lo > hi or hi - lo > 80:
        return [f"{start}-{end}"]
    dashed = f"{start}-{end}"
    if _law_uses_dashed_sections(builder, target_law):
        if dashed in builder.section_ids_by_number:
            return [dashed]
        # Prefer a real dashed id over a speculative range when endpoints are missing.
        if start not in builder.section_ids_by_number and end not in builder.section_ids_by_number:
            return [dashed]
    return [str(i) for i in range(lo, hi + 1)]


def _anchor_following_text(anchor: Tag) -> str:
    """Plain text immediately after an anchor, stopping before the next link and before a footnote mark.

    Lovdata writes ``<a>forsikringsloven</a>,<sup class="footnotereference">1</sup>``: the 1 is the note's number, not
    § 1 (issue #372).
    """
    parts: list[str] = []
    for sibling in anchor.next_siblings:
        if isinstance(sibling, NavigableString):
            parts.append(str(sibling))
            continue
        if isinstance(sibling, Tag):
            if sibling.name == "a" or "footnotereference" in (sibling.get("class") or []):
                break
            # Inline wrappers without nested links — take text once, then stop.
            if sibling.find("a"):
                break
            parts.append(sibling.get_text())
            break
        break
    return "".join(parts)


def _iter_list_continuation_sections(following: str) -> list[str]:
    """Parse ', 6, 7 … eller 20' / 'og 4' / 'til 7' into section numbers."""
    sections: list[str] = []
    pos = 0
    while pos < len(following):
        match = SECTION_LIST_CONTINUE_RE.match(following, pos)
        if not match:
            break
        body = _normalize_section_body(match.group("body"))
        if body:
            sections.append(body)
        pos = match.end()
        # Allow a bare trailing word like "første" without aborting the list.
        # Stop if next non-space is a letter-start that is not a connector.
        rest = following[pos:]
        if rest and not re.match(
            r"\s*(?:,|og\b|eller\b|til\b|§)", rest, re.IGNORECASE | re.UNICODE
        ):
            # Consume ordinal phrases ("første ledd") then continue if another connector follows.
            ordinal = re.match(
                r"\s+(?:første|annet|andre|tredje|fjerde|femte)\s+ledd\b",
                rest,
                re.IGNORECASE | re.UNICODE,
            )
            if ordinal:
                pos += ordinal.end()
                continue
            break
    return sections


def _mark_span(covered: list[tuple[int, int]], start: int, end: int) -> None:
    if start < end:
        covered.append((start, end))


def _span_covered(covered: list[tuple[int, int]], start: int, end: int) -> bool:
    for c_start, c_end in covered:
        if start < c_end and end > c_start:
            return True
    return False


def _find_inherited_target_law(
    text: str,
    start: int,
    link_spans: list[tuple[int, int, str | None]],
) -> str | None:
    """Inherit target_law from a linked citation that overlaps or immediately precedes this match."""
    best: tuple[int, str | None] | None = None
    for c_start, c_end, target_law in link_spans:
        if start < c_end and start + 1 > c_start:
            # Overlap — prefer the tightest preceding/covering span.
            if best is None or c_end > best[0]:
                best = (c_end, target_law)
        elif c_end <= start and start - c_end <= 24:
            # Continuation / adjacent after a named-law link.
            between = text[c_end:start]
            if re.fullmatch(r"\s*§§?\s*", between) or re.fullmatch(r"\s*", between):
                if best is None or c_end > best[0]:
                    best = (c_end, target_law)
    return best[1] if best else None


def _other_law_named_before(text: str, start: int, builder: GraphBuilder) -> bool:
    """True when surrounding text names another law just before this § match."""
    window = text[max(0, start - 80) : start]
    # xxxloven / forskriften immediately before (optional genitive s / §§)
    if re.search(
        rf"[A-Za-zÆØÅæøå][A-Za-zÆØÅæøå\-]*(?:loven|forskriften)s?\s*§*\s*$",
        window,
        re.IGNORECASE | re.UNICODE,
    ):
        return True
    if re.search(
        r"(?:lov|forskrift)\s+om\s+[^,.;(§]{3,80}\s*§*\s*$",
        window,
        re.IGNORECASE | re.UNICODE,
    ):
        return True
    return False


# What can stand between a section number and the act it is in: the parts of the section, and more sections of the same act.
# Possessive, so that a long list of numbers is read once.
_ORDINAL_LEDD = r"(?:første|fyrste|andre|annet|anna|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende|siste|\d+\.)"
_PART_OF_SECTION = (
    rf"(?:{_ORDINAL_LEDD}(?:\s*(?:,|og|eller|til)\s*{_ORDINAL_LEDD})*+\s+(?:ledd(?:et)?|punktum|setning)"
    rf"|(?:bokstav(?:ene)?|litra)\s+[a-zæøå](?!\w)\)?|(?:nr|nummer|punkt|pkt)\.?\s*\d+(?:\.\d+)*[a-z]?(?!\w)|\(\d+\)|ledd)"
)
_MORE_SECTIONS = rf"(?:,|og|eller|til|og/eller|[–—-])\s*(?:§+\s*{SECTION_BODY}|\d+(?:-\d+)*(?:\s?[a-z](?!\w))?|{_PART_OF_SECTION})"
_BESIDE_SECTION_RE = re.compile(rf"(?:\s*(?:{_PART_OF_SECTION}|{_MORE_SECTIONS}))*+\s*", re.IGNORECASE | re.UNICODE)
_DATE = r"(?:av\s+)?(?P<day>\d{1,2})\.?\s*(?P<month>[a-zæøå]+)\.?\s+(?P<year>\d{2,4})(?:\s+(?:nr|nummer)\.?\s*(?P<nr>\d+))?"
# The title of an act in running text. It ends at a sign or at a verb of the sentence. A point in a date ("9. juni"), in "nr." and in "m.v."
# does not end it, nor does the comma of a list ("produksjon, transport og omsetning av agn"). The last point of "m.v." belongs to the title;
# the title goes on after it only to a date ("lov om løsgjengeri m.v. av 31. mai 1900").
_TITLE_LIMIT = 120
_VERB = r"\s+(?:kan|skal|må|er|var|blir|får|har|gis|gjelder|gjeld|gjelda|fastsettes|oppheves|suspenderes|trer|tilsvarende|bare)(?!\w)"
_TITLE_ENDS_RE = re.compile(rf"\s*(?:[,.;:()§]|$)|{_VERB}", re.IGNORECASE)
_DATE_AFTER_TITLE_RE = re.compile(r"^(?P<title>(?:(?!\blov\b|\bforskrift\b).)+?)\s+av\s+(?P<day>\d{1,2})\.?\s*(?P<month>[a-zæøå]+)\s+(?P<year>\d{4})(?:,?\s+nr\.?\s*(?P<nr>\d+))?", re.IGNORECASE)
_TITLE = (
    rf"(?P<title>(?:(?!{_VERB})"
    r"(?:[^,.;:()§]|(?<=\d)\.(?=\s*(?-i:[a-zæøå]))|(?<=\bnr)\.|(?<=\bm)\.(?=\s?[mv]\b)|(?<=[.\sm][mv])\.(?=\s+av\s+\d)|,(?=\s+(?-i:[a-zæøå]+)\s+og\s)))"
    rf"{{3,{_TITLE_LIMIT}}})"
)
_AND_SO_ON_RE = re.compile(r"\bm(?:\.\s?)?[mv]$", re.IGNORECASE)
_IN_AN_ACT_RE = re.compile(
    rf"i\s+(?:(?:lov|lova|loven|forskrift|forskriften|forskrifta)\s+(?:{_DATE}|nr\.?\s*\d+|om\s+(?!at\b){_TITLE})"
    rf"|(?P<name>[a-zæøå][a-zæøå\-]+(?:loven|lova|forskriften|forskrifta))"
    rf"|(?P<parent>loven|lova|forskriften|forskrifta|forskriftene))(?!\w)(?P<her>\s+her\b)?",
    re.IGNORECASE | re.UNICODE,
)
_TO_READ_RE = re.compile(r"skal\s+(?:nå\s+)?(?:lyde|lese)\b", re.IGNORECASE)


class OtherAct(NamedTuple):
    """The act that the words after a section number place it in. ``words`` is "" when they only say that it is not this document."""

    words: str = ""
    address: str | None = None  # "forskrift/2004-10-01-1339", when the words or the document's own links say which act it is


def _acts_by_name(soup: BeautifulSoup) -> dict[str, str]:
    """What the document's own links say a short name stands for: "fagskoleloven § 8" that goes to lov/2018-06-08-28. A name two acts share is left out."""
    found: dict[str, set[str]] = {}
    for anchor in soup.find_all("a", href=True):
        name = re.match(r"[a-zæøå\-]+(?:loven|lova|forskriften|forskrifta)(?!\w)", _text_of(anchor), re.IGNORECASE)
        act = re.match(r"(?:lov|forskrift)/\d{4}-\d{2}-\d{2}(?:-\d+)?(?=/|$)", anchor["href"], re.IGNORECASE)
        if name and act:
            found.setdefault(name.group(0).lower(), set()).add(act.group(0))
    return {name: next(iter(acts)) for name, acts in found.items() if len(acts) == 1}


def _other_act_named_after(text: str, end: int, builder: GraphBuilder) -> OtherAct | None:
    """The act a section number is in, when words after it say so: "§ 3 første ledd i forskrift av … nr. 92" (issue #494).

    None when nothing says that it is another act: "i forskriften her", "i loven" in the law itself, or the document's own name.
    """
    at = _BESIDE_SECTION_RE.match(text, end).end()
    if _TO_READ_RE.match(text, at):  # "§ 12 skal lyde:", a changed text
        return OtherAct()
    found = _IN_AN_ACT_RE.match(text, at)
    if not found or found.group("her"):
        return None
    words = _norm_space(found.group(0))
    document = next((n for n in builder.nodes if n["type"] in {"law", "forskrift"}), {})
    if parent := found.group("parent"):
        if _TO_READ_RE.match(text, _BESIDE_SECTION_RE.match(text, found.end()).end()):  # "§ 1 i forskriften skal lyde:"
            return OtherAct()
        return OtherAct(words) if parent.lower().startswith("lov") != (document.get("type") == "law") else None
    if name := found.group("name"):
        own = f"{document.get('title') or ''} {document.get('short_title') or ''}".lower()
        return None if name.lower() in own else OtherAct(words, builder.acts_by_name.get(name.lower()))
    dated = found if found.group("day") else None
    if title := found.group("title"):
        kind_of_act = words[:words.lower().index(" om ") + 4]
        if dated := _DATE_AFTER_TITLE_RE.match(title):  # "lov om skattefrie fondsavsetninger av 14. desember 1962 nr. 1"
            words = kind_of_act + _norm_space(dated.group(0))
        elif not _TITLE_ENDS_RE.match(text, found.end()):  # no end in sight: the words of the sentence are not shown as a title
            return OtherAct(kind_of_act + "…")
        else:
            words = re.sub(r"(?:\s+(?:av|nr)(?:\s+\d+)?\.?|\s+(?:og|eller|etter|for|ved|til|i|med))+$", "", words)
            if text.startswith("§", found.end()):  # "… kapittel 4 eller tillegg etter § 3": the next citation has begun
                words = re.sub(r"\s+(?:og|eller)\s+\w+$", "", words)
            if _AND_SO_ON_RE.search(words) and text.startswith(".", found.end()):
                words += "."
    if dated:
        month = next((i for i, m in enumerate(_MONTHS, start=1) if dated.group("month").lower().startswith(m)), 0)
        day = f"{dated.group('year')}-{month:02d}-{int(dated.group('day')):02d}"
        number, own = dated.group("nr"), str(builder.lov_id or "")
        if own == f"{day}-{number}" if number else own.startswith(f"{day}-"):
            return None
        kind = "lov" if words.lower().startswith("i lov") else "forskrift"
        return OtherAct(words, f"{kind}/{day}-{number}" if number and month and len(dated.group("year")) == 4 else None)
    return OtherAct(words)


def _extract_structure_refs(
    builder: GraphBuilder,
    source_id: str,
    texts: Iterable[str],
    anchors: Iterable[Tag],
    *,
    law_node_id: str,
) -> None:
    text_list = list(texts)
    anchor_list = [a for a in anchors if isinstance(a, Tag)]
    _ = law_node_id  # kept for call-site compatibility / future evidence

    # Per-text coverage of linked citations (and their list/range continuations).
    covered_by_text: dict[int, list[tuple[int, int]]] = {i: [] for i in range(len(text_list))}
    link_spans_by_text: dict[int, list[tuple[int, int, str | None]]] = {
        i: [] for i in range(len(text_list))
    }
    # Sections already cited from a Lovdata link in this source (dedupe key).
    linked_section_keys: set[tuple[str | None, str]] = set()

    def link_ref(
        citation: str,
        edge_type: str,
        *,
        href: str | None = None,
        target_section: str | None = None,
        target_law: str | None = None,
        target_chapter: str | None = None,
        evidence: str,
        require_concrete: bool = False,
        mark_linked: bool = False,
    ) -> None:
        resolved_law = target_law if target_law is not None else _href_law_id(href)
        concrete = bool(
            target_section or resolved_law or (href and LOV_HREF_RE.search(href))
        )
        if require_concrete and not concrete:
            return
        # Prefer href fragment when it carries a letter suffix the label lost.
        if href and target_section:
            href_section = _section_from_href(href)
            if href_section and href_section != target_section:
                if href_section.lower().startswith(target_section.lower()) or re.fullmatch(
                    rf"{re.escape(target_section)}[{LETTER}]", href_section, re.I
                ):
                    target_section = href_section
        if mark_linked and target_section:
            key = (resolved_law, str(target_section).lower())
            if key in linked_section_keys:
                return
            linked_section_keys.add(key)
        # Named-law citations without a concrete same-law id stay foreign.
        if (
            resolved_law is None
            and evidence == "named citation"
            and _citation_names_foreign_law(citation)
        ):
            resolved_law = "other:named"
        to_id = _resolve_internal_section(
            builder,
            target_section,
            target_law=resolved_law,
            citation=citation,
        )
        if to_id is None:
            to_id = builder.get_or_create_reference(
                citation,
                href=href,
                target_section=target_section,
                target_law=resolved_law,
                target_chapter=target_chapter,
            )
        if to_id:
            builder.add_edge(edge_type, source_id, to_id, evidence=evidence)

    def _anchor_href_for_section(section: str) -> str | None:
        for anchor in anchor_list:
            a_href = anchor.get("href")
            a_label = _text_of(anchor)
            a_section = (
                _parse_section_number(a_label, a_href) if a_label else _section_from_href(a_href)
            )
            if a_section == section and a_href:
                return a_href
        return None

    def _cover_label_in_texts(
        label: str,
        *,
        target_law: str | None,
        extra_after: str = "",
    ) -> None:
        if not label:
            return
        needle = _norm_space(label)
        if not needle:
            return
        for index, text in enumerate(text_list):
            # Search with flexible whitespace.
            pattern = re.escape(needle).replace(r"\ ", r"\s+")
            for match in re.finditer(pattern, text, re.IGNORECASE | re.UNICODE):
                end = match.end()
                if extra_after:
                    # Also cover trailing list/range text that we emitted as continuations.
                    trailing = text[end : end + len(extra_after) + 8]
                    if _norm_space(trailing).startswith(_norm_space(extra_after)[:12]):
                        # Cover through the continuation we parsed.
                        cont = _iter_list_continuation_sections(text[end:])
                        range_m = SECTION_RANGE_AFTER_RE.match(text[end:])
                        if range_m:
                            end = end + range_m.end()
                        elif cont:
                            # Walk SECTION_LIST_CONTINUE_RE to true end.
                            pos = end
                            while True:
                                m = SECTION_LIST_CONTINUE_RE.match(text, pos)
                                if not m:
                                    break
                                pos = m.end()
                            end = pos
                _mark_span(covered_by_text[index], match.start(), end)
                link_spans_by_text[index].append((match.start(), end, target_law))

    def _emit_section_list(
        sections: list[str],
        *,
        href: str | None,
        target_law: str | None,
        evidence: str,
        base_citation: str | None = None,
    ) -> None:
        for section in sections:
            citation = f"§ {section}"
            if base_citation and "§" not in base_citation:
                citation = f"{base_citation} § {section}"
            # Build a synthetic href sharing the same law id when possible.
            cont_href = href
            if href and section:
                law_part = re.match(
                    r"((?:lov|forskrift)/\d{4}-\d{2}-\d{2}-\d+)", href, re.I
                )
                if law_part:
                    cont_href = f"{law_part.group(1)}/§{section}"
            link_ref(
                citation,
                "HENVISER_TIL",
                href=cont_href,
                target_section=section,
                target_law=target_law,
                evidence=evidence,
                mark_linked=True,
            )

    # --- Anchors (+ list/range continuations in following sibling text) ---
    for anchor in anchor_list:
        if any(isinstance(p, Tag) and _is_skipped(p) for p in anchor.parents):
            continue
        href = anchor.get("href")
        label = _text_of(anchor)
        if not label and not href:
            continue
        # A link to a chapter is never read as a link to a section, whatever its text says (issue #127).
        chapter = _chapter_from_href(href)
        section = _parse_section_number(label, href) if label and "§" in label and not chapter else None
        if not section:
            section = _section_from_href(href)
        bare_number = bool(re.fullmatch(rf"\d+[{LETTER}]?(?:-\d+[{LETTER}]?)?", label or ""))
        outside = bool(_outside_address(href))
        # "23" that links to article 23 of an EU act is not § 23, and "12 til 14a" there is not § 14a (issue #360).
        outside_article = bare_number and outside
        if not section and not chapter and bare_number and not outside_article:
            section = _section_from_href(href) or _normalize_section_body(label)
        target_law = _href_law_id(href)
        # A chapter link is keyed by its href, so "30" for a chapter never merges with "30" for a section.
        citation = href if chapter else (label or href)
        following = "" if outside_article else _anchor_following_text(anchor)

        if section:
            link_ref(
                citation,
                "HENVISER_TIL",
                href=href,
                target_section=section,
                target_law=target_law,
                evidence=href or "anchor citation",
                mark_linked=True,
            )
            builder.note_link(source_id, anchor, label, target_law, section)
            letter_tail = None
            if re.fullmatch(r"\d+(?:-\d+)?", str(section)):
                letter_tail = LETTER_RANGE_TAIL_RE.match(following)
            if letter_tail:
                expanded = _expand_letter_range(
                    str(section), letter_tail.group("a"), letter_tail.group("b")
                )
                _emit_section_list(
                    expanded,
                    href=href,
                    target_law=target_law,
                    evidence="linked letter range",
                )
            cont = _iter_list_continuation_sections(following)
            if cont:
                _emit_section_list(
                    cont,
                    href=href,
                    target_law=target_law,
                    evidence="linked section list",
                )
                for number in cont:  # "§§ 27, 29": one link, and the words beside it are beside the whole list
                    builder.note_link(source_id, anchor, label, target_law, number)
            _cover_label_in_texts(label, target_law=target_law, extra_after=following)
        else:
            # Named-law link without § — still emit the law reference, then §§ ranges after it. A chapter link carries
            # its chapter; the corpus builder places it on the chapter node (issue #127).
            link_ref(
                citation,
                "HENVISER_TIL",
                href=href,
                target_section=None,
                target_law=target_law,
                target_chapter=chapter,
                evidence=href or "anchor citation",
            )
            range_match = SECTION_RANGE_AFTER_RE.match(following)
            if range_match:
                expanded = _expand_plain_range(
                    range_match.group("a"),
                    range_match.group("b"),
                    builder=builder,
                    target_law=target_law,
                )
                _emit_section_list(
                    expanded,
                    href=href,
                    target_law=target_law,
                    evidence="linked section range",
                    base_citation=label,
                )
            else:
                # Rare: "grannelovens" then "§ 10" as plain text (usually linked separately).
                # A number after an EU act is a footnote mark, the next point of a list, a date, the next act or an
                # article, and never a section (issue #362).
                cont = [] if outside else _iter_list_continuation_sections(following)
                if cont:
                    _emit_section_list(
                        cont,
                        href=href,
                        target_law=target_law,
                        evidence="linked section list",
                        base_citation=label,
                    )
            _cover_label_in_texts(label, target_law=target_law, extra_after="" if outside else following)
            if range_match:
                # Cover " §§ 6-8" in plain texts after the law name.
                for index, text in enumerate(text_list):
                    for match in re.finditer(
                        re.escape(_norm_space(label)).replace(r"\ ", r"\s+"),
                        text,
                        re.IGNORECASE | re.UNICODE,
                    ):
                        trail = SECTION_RANGE_AFTER_RE.match(text[match.end() :])
                        if trail:
                            _mark_span(
                                covered_by_text[index],
                                match.start(),
                                match.end() + trail.end(),
                            )
                            link_spans_by_text[index].append(
                                (match.start(), match.end() + trail.end(), target_law)
                            )

    # HJEMMEL_IN_TEXT from full "hjemmel i …" clauses (ledd-tolerant lists, dated lov, named laws). It is a type of its own:
    # the words are mostly a mention of what something else was made under, not the provision's own basis (issue #174).
    # HJEMLER is only what a regulation's header names (_ingest_metadata_edges).
    # Not an unbounded anchor-proximity window — only targets inside the clause text / matching hrefs.
    # Join blocks only when the hjemmel object is split across legalP siblings.
    hjemmel_scan_texts = list(text_list)
    needs_hjemmel_join = any(
        re.search(r"hjemmel(?:en)?\s+i\s+følgende\b", t, re.IGNORECASE)
        or re.search(r"hjemmel(?:en)?\s+i\s*$", t, re.IGNORECASE)
        for t in text_list
    )
    if needs_hjemmel_join and len(text_list) > 1:
        joined = " ".join(text_list)
        if joined not in hjemmel_scan_texts:
            hjemmel_scan_texts.append(joined)

    seen_hjemmel_bodies: set[str] = set()
    # Dedupe HJEMMEL_IN_TEXT on (source, href) — same Lovdata target once per section.
    seen_hjemmel_keys: set[tuple[str, ...]] = set()

    def _hjemmel_href_key(href: str | None) -> str | None:
        if not href:
            return None
        # Collapse ledd/setning/bokstav fragments to the § (or law) target.
        return re.sub(
            r"/(?:ledd|setning|bokstav|nummer)/[^/\s]*",
            "",
            href,
            flags=re.IGNORECASE,
        )

    def _emit_hjemmel_in_text(
        citation: str,
        *,
        href: str | None = None,
        target_section: str | None = None,
        target_law: str | None = None,
    ) -> None:
        href_key = _hjemmel_href_key(href)
        candidates: list[tuple[str, ...]] = []
        if href_key:
            candidates.append((source_id, "href", href_key))
        if target_section:
            candidates.append(
                (source_id, "sec", str(target_law or ""), str(target_section).lower())
            )
        candidates.append((source_id, "cit", citation.lower()))
        if any(key in seen_hjemmel_keys for key in candidates):
            return
        for key in candidates:
            seen_hjemmel_keys.add(key)
        link_ref(
            citation,
            "HJEMMEL_IN_TEXT",
            href=href,
            target_section=target_section,
            target_law=target_law,
            evidence="hjemmel i",
            require_concrete=True,
        )

    for text in hjemmel_scan_texts:
        for start_match in HJEMMEL_START_RE.finditer(text):
            if _hjemmel_is_non_authorization(text, start_match.start()):
                continue
            body = _hjemmel_clause_body(text, start_match.end())
            if not body or _is_generic_hjemmel_object(body):
                continue
            # Prefer the longest clause when both a fragment and a joined scan match.
            body_key = body.lower()
            if any(body_key != other and body_key in other for other in seen_hjemmel_bodies):
                continue
            seen_hjemmel_bodies = {
                other for other in seen_hjemmel_bodies if other not in body_key
            }
            seen_hjemmel_bodies.add(body_key)
            href_match = LOV_HREF_RE.search(body)
            href = href_match.group(0) if href_match else None
            sections = _section_numbers_in_hjemmel_body(body)
            # Kapittel targets: "arkivlova kapittel 2" / "kapittel 2"
            for kap in re.finditer(
                rf"(?:([A-Za-zÆØÅæøå][A-Za-zÆØÅæøå\-]*(?:loven|lova|forskriften|forskrifta))\s+)?"
                rf"kapittel\s+(\d+[{LETTER}]?)\b",
                body,
                re.IGNORECASE | re.UNICODE,
            ):
                law_label = kap.group(1)
                kap_num = kap.group(2)
                citation = (
                    f"{law_label} kapittel {kap_num}"
                    if law_label
                    else f"kapittel {kap_num}"
                )
                matched_href = href
                if law_label:
                    for anchor in anchor_list:
                        a_label = _text_of(anchor)
                        if a_label and law_label.lower()[:20] in a_label.lower():
                            matched_href = anchor.get("href")
                            break
                _emit_hjemmel_in_text(
                    citation,
                    href=matched_href,
                    target_law=_href_law_id(matched_href)
                    or ("other:named" if law_label else None),
                )
            # Dated statute: "lov 10. desember 1948 nr. 3" or "lov 3 mai 1871" (no nr.).
            for dated in re.finditer(
                r"\b((?:lov|forskrift)\s+\d{1,2}\.?\s+\w+\s+\d{4}(?:\s+nr\.?\s*\d+)?)",
                body,
                re.IGNORECASE | re.UNICODE,
            ):
                dated_body = _norm_space(dated.group(1))
                matched_href = href
                if not matched_href:
                    for anchor in anchor_list:
                        a_label = _text_of(anchor)
                        if a_label and (
                            a_label.lower() in dated_body.lower()
                            or dated_body.lower() in a_label.lower()
                        ):
                            matched_href = anchor.get("href")
                            break
                _emit_hjemmel_in_text(
                    dated_body,
                    href=matched_href,
                    # Dated statutes without a resolvable href still count as concrete
                    # foreign targets ("lov 3 mai 1871" has no nr. / path).
                    target_law=_href_law_id(matched_href) or "other:dated",
                )
            foreign_clause = _citation_names_foreign_law(body) or bool(
                re.search(
                    rf"§[^.;]{{0,40}}?\bi\s+(?:lov|forskrift|[A-Za-zÆØÅæøå\-]+(?:loven|lova|forskriften|forskrifta))\b",
                    body,
                    re.IGNORECASE | re.UNICODE,
                )
            )
            if sections:
                for section in sections:
                    matched_href = None
                    # Only bind an anchor when its label sits in this clause (avoids
                    # grabbing a same-law §N link from elsewhere in the article).
                    for anchor in anchor_list:
                        a_href = anchor.get("href")
                        a_label = _text_of(anchor)
                        a_sec = _section_from_href(a_href) or (
                            _parse_section_number(a_label, a_href) if a_label else None
                        )
                        if a_sec != section:
                            continue
                        if a_label and a_label[:48] in body:
                            matched_href = a_href
                            break
                    if matched_href is None and not foreign_clause:
                        matched_href = href or _anchor_href_for_section(section)
                    target_law = _href_law_id(matched_href)
                    if foreign_clause and (
                        not target_law or target_law == builder.lov_id
                    ):
                        target_law = "other:named"
                    _emit_hjemmel_in_text(
                        f"§ {section}",
                        href=matched_href,
                        target_section=section,
                        target_law=target_law,
                    )
            # Named-law targets inside the clause (incl. "lov om … § N").
            for named in NAMED_LAW_RE.finditer(body):
                label = _norm_space(named.group("label"))
                if _is_junk_named_law(label) or _is_generic_hjemmel_object(label):
                    continue
                raw_section = named.group("section")
                named_section = (
                    _parse_section_number(f"§ {raw_section}") if raw_section else None
                )
                citation = label if not named_section else f"{label} § {named_section}"
                matched_href = href
                if named_section:
                    matched_href = href or _anchor_href_for_section(named_section)
                if not matched_href:
                    for anchor in anchor_list:
                        a_label = _text_of(anchor)
                        if a_label and label.lower()[:24] in a_label.lower() and anchor.get(
                            "href"
                        ):
                            matched_href = anchor.get("href")
                            break
                _emit_hjemmel_in_text(
                    citation,
                    href=matched_href,
                    target_section=named_section,
                    target_law=_href_law_id(matched_href) or "other:named",
                )
            # Path-style lov/… inside the clause
            if href and not sections:
                _emit_hjemmel_in_text(
                    body,
                    href=href,
                    target_section=_section_from_href(href),
                    target_law=_href_law_id(href),
                )

    # What follows "… skal lyde:" is the text of another act as it is to read, and its bare numbers are that act's (issue #494).
    first_changed = next((i for i, text in enumerate(text_list) if re.search(r"skal\s+(?:nå\s+)?lyde\s*:?\s*$", text, re.IGNORECASE)), len(text_list))
    seen_opphever: set[str] = set()
    for text_index, text in enumerate(text_list):
        covered = covered_by_text[text_index]
        link_spans = link_spans_by_text[text_index]

        for body in _iter_oppheves_bodies(text):
            if not re.search(r"\b(lov|forskrift)\b", body, re.I):
                continue
            if not re.search(r"\d{4}|\bnr\.?\s*\d+", body, re.I):
                continue
            key = body.lower()
            if key in seen_opphever:
                continue
            seen_opphever.add(key)
            ref_id = builder.get_or_create_reference(body)
            if ref_id:
                builder.add_edge("OPPHEVER", source_id, ref_id, evidence="oppheves")

        for match in NAMED_LAW_RE.finditer(text):
            if _span_covered(covered, match.start(), match.end()):
                continue
            label = _norm_space(match.group("label"))
            if _is_junk_named_law(label):
                continue
            raw_section = match.group("section")
            section = _parse_section_number(f"§ {raw_section}") if raw_section else None
            inherited = _find_inherited_target_law(text, match.start(), link_spans)
            # Double-§ range "loven §§ 6-8" without being covered yet.
            if section and re.match(r"\d+$", section.split("-")[0] or ""):
                # If the named match captured only the first number of a §§ A-B range, expand.
                after_label = text[match.start() + len(match.group("label")) :]
                range_m = re.match(
                    rf"\s*§§\s*(\d+)\s*-\s*(\d+)\b", after_label, re.UNICODE
                )
                if range_m and not raw_section:
                    expanded = _expand_plain_range(
                        range_m.group(1),
                        range_m.group(2),
                        builder=builder,
                        target_law=inherited,
                    )
                    for num in expanded:
                        citation = f"{label} § {num}"
                        foreign = inherited if inherited else (
                            "other:named" if _other_law_named_before(text, match.start(), builder) else None
                        )
                        # Skip if this section was already linked for the same law.
                        if (foreign or inherited, num.lower()) in linked_section_keys:
                            continue
                        link_ref(
                            citation,
                            "HENVISER_TIL",
                            target_section=num,
                            target_law=foreign or inherited,
                            evidence="named citation",
                        )
                    continue
            citation = label if not section else f"{label} § {section}"
            foreign_law = inherited
            if foreign_law is None and (
                _citation_names_foreign_law(label)
                or (section and _other_law_named_before(text, match.start(), builder))
            ):
                foreign_law = "other:named"
            if section and (foreign_law, section.lower()) in linked_section_keys:
                continue
            if section is None and inherited and (inherited, "") in linked_section_keys:
                continue
            link_ref(
                citation,
                "HENVISER_TIL",
                target_section=section,
                target_law=foreign_law,
                evidence="named citation",
            )

        for match in BARE_SECTION_RE.finditer(text):
            if not match.start() and re.match(r"\.\d", text[match.end():]):
                continue  # "§ 7.1. Veiledningens innhold": the heading of a part of the section, not a citation (issue #494)
            covered_match = _span_covered(covered, match.start(), match.end())
            letter_tail_probe = None
            probe_num = _normalize_section_body(match.group("body") or "")
            if probe_num and re.fullmatch(r"\d+(?:-\d+)?", probe_num):
                letter_tail_probe = _letter_range_after(text, match.end())
            if covered_match and not letter_tail_probe:
                continue
            if covered_match and letter_tail_probe:
                # Linked "§ 12" may cover the number while " a-c" remains a range.
                if _span_covered(
                    covered, match.end(), match.end() + letter_tail_probe.end()
                ):
                    continue
            num = _normalize_section_body(match.group("body"))
            if not num:
                continue
            inherited = _find_inherited_target_law(text, match.start(), link_spans)
            letter_tail = None
            if re.fullmatch(r"\d+(?:-\d+)?", num):
                letter_tail = _letter_range_after(text, match.end())
            if letter_tail:
                nums = _expand_letter_range(
                    num, letter_tail.group("a"), letter_tail.group("b")
                )
            else:
                # §§ A-B range: expand when not a dashed section id of this law.
                range_parts = re.fullmatch(r"(\d+)-(\d+)", num)
                double_para = bool(
                    re.search(r"§§\s*$", text[: match.start() + 2])
                    or text[max(0, match.start() - 1) : match.start() + 2].count("§") >= 2
                )
                if range_parts and (
                    double_para or not _law_uses_dashed_sections(builder, inherited)
                ):
                    # Confirm double-§: look at the match including leading §.
                    lead = text[max(0, match.start() - 1) : match.start() + 2]
                    if "§§" in lead or (
                        inherited and not _law_uses_dashed_sections(builder, inherited)
                    ):
                        nums = _expand_plain_range(
                            range_parts.group(1),
                            range_parts.group(2),
                            builder=builder,
                            target_law=inherited,
                        )
                    else:
                        nums = [num]
                else:
                    nums = [num]
            foreign_law = inherited
            if foreign_law is None and _other_law_named_before(text, match.start(), builder):
                foreign_law = "other:named"
            in_act = None if foreign_law else OtherAct() if text_index > first_changed else _other_act_named_after(text, match.end(), builder)
            if in_act is not None:
                foreign_law = _href_law_id(in_act.address) or "other:named"
            for section_num in nums:
                matched_href = _anchor_href_for_section(section_num)
                href_law = _href_law_id(matched_href) if matched_href else None
                linked = bool(href_law and builder.lov_id and href_law != builder.lov_id) and not (in_act and in_act.address)
                if linked:  # a link in the section goes to this number of another act: it says which
                    foreign_law = href_law if in_act is not None else foreign_law or href_law
                # One edge per citation — skip if a Lovdata link already claimed this §.
                if any(key_sec == section_num.lower() for _, key_sec in linked_section_keys):
                    if foreign_law is None or (foreign_law, section_num.lower()) in linked_section_keys:
                        continue
                if (foreign_law, section_num.lower()) in linked_section_keys:
                    continue
                link_ref(
                    f"§ {section_num} {in_act.words}" if in_act and in_act.words and not linked else f"§ {section_num}",
                    "HENVISER_TIL",
                    href=f"{in_act.address}/§{section_num}" if in_act and in_act.address else matched_href if linked else None,
                    target_section=section_num,
                    target_law=foreign_law,
                    evidence="bare section citation",
                )

        for match in KAPITTEL_REF_RE.finditer(text):
            if _span_covered(covered, match.start(), match.end()):
                continue
            num = match.group("num")
            link_ref(f"kapittel {num}", "HENVISER_TIL", evidence="kapittel citation")


def _normalize_based_on_href(href: str | None) -> str | None:
    if not href:
        return None
    text = href.strip()
    text = re.sub(
        r"/(?:ledd|setning|bokstav|nummer)/[^/\s]*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return text.rstrip("/") or None


def _hjemler_covers_target(
    builder: GraphBuilder,
    from_id: str,
    *,
    href: str | None,
    target_law: str | None,
    target_section: str | None,
) -> bool:
    """True when a HJEMLER edge from ``from_id`` already names this href/target."""
    nodes = {n["id"]: n for n in builder.nodes}
    href_key = _normalize_based_on_href(href)
    for edge in builder.edges:
        if edge.get("type") != "HJEMLER" or edge.get("from") != from_id:
            continue
        dst = nodes.get(edge.get("to"))
        if not dst:
            continue
        dst_href = _normalize_based_on_href(dst.get("href") or "")
        if href_key and dst_href and href_key == dst_href:
            return True
        dst_section = dst.get("target_section") or dst.get("number")
        dst_law = dst.get("target_law")
        if dst.get("type") in {"law", "forskrift"} and dst.get("lov_id"):
            dst_law = dst.get("lov_id")
            dst_section = None
        if target_section and dst_section and str(dst_section).lower() == str(target_section).lower():
            if not target_law or not dst_law or dst_law == target_law:
                return True
        if (
            not target_section
            and target_law
            and dst_law == target_law
            and not dst_section
        ):
            return True
    return False


def _ingest_metadata_edges(builder: GraphBuilder, soup: BeautifulSoup, law_node_id: str) -> None:
    changes = soup.select_one("dd.changesToDocuments")
    if changes:
        for anchor in changes.find_all("a", href=True):
            href = anchor.get("href")
            label = _text_of(anchor) or href
            ref_id = builder.get_or_create_reference(label, href=href, target_section=_section_from_href(href), target_law=_href_law_id(href))
            if ref_id:
                builder.add_edge("ENDRER", law_node_id, ref_id, evidence="metadata changesToDocuments")

    # basedOn is the primary deterministic HJEMLER path for regulations.
    based = soup.select_one("dd.basedOn")
    if not based:
        return
    for anchor in based.find_all("a", href=True):
        href = anchor.get("href")
        if not href:
            continue
        target_law = _href_law_id(href)
        target_section = _section_from_href(href)
        if _hjemler_covers_target(
            builder,
            law_node_id,
            href=href,
            target_law=target_law,
            target_section=target_section,
        ):
            continue
        to_id = _resolve_internal_section(
            builder,
            target_section,
            target_law=target_law,
            citation=href,
        )
        if to_id is None and target_law and builder.lov_id and target_law == builder.lov_id and not target_section:
            to_id = law_node_id
        if to_id is None:
            citation = _text_of(anchor) or href
            to_id = builder.get_or_create_reference(
                citation,
                href=href,
                target_section=target_section,
                target_law=target_law,
            )
        if to_id:
            builder.add_edge(
                "HJEMLER",
                law_node_id,
                to_id,
                evidence="metadata basedOn",
            )


_MONTHS = ("jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des")
# Headings Lovdata puts over the text a ministry wrote to explain a regulation: "Merknader til de enkelte bestemmelsene".
_REMARKS_RE = re.compile(r"merknad|kommentar|veiled|rettleiing|retningslinj", re.IGNORECASE)


def _names_act_by_date(text: str, lov_id: str) -> bool:
    """True when the text gives the act's date in words, as "lov 20. juni 2014 nr. 43" gives 2014-06-20-43."""
    year, month, day = lov_id.split("-")[:3]
    return bool(re.search(rf"(?<!\d){int(day)}\.?\s*{_MONTHS[int(month) - 1]}\w*\.?\s*{year}(?!\d)", text, re.IGNORECASE))


def _ingest_links_outside_sections(builder: GraphBuilder, soup: BeautifulSoup, document_id: str) -> int:
    """Lovdata's links in the text that stands outside the document's sections (issue #312).

    That is the words before the first section, a delegation written as a list, annexes, and the remarks (merknader)
    after the text. Each target gives one HENVISER_TIL edge from the document itself, with ``place``: ``remarks`` when
    the text stands under a heading such as "Merknader", else ``outside_sections`` (which wins when it stands in both).

    Remarks can be older than the act they seem to name: in a regulation of 2005, "helseregisterloven § 6" is the act of
    2001, and Lovdata's link goes to the act of 2014. A link to an act made after the document is therefore read only
    when the paragraph it stands in gives that act's date. Returns how many targets were left out by that rule alone.
    """
    main = soup.find("main", class_="documentBody")
    if main is None:
        return 0
    has_articles = main.select_one("article.legalArticle") is not None
    found: dict[tuple[str, str], tuple[Tag, str]] = {}
    left_out: set[tuple[str, str]] = set()
    for anchor in main.find_all("a", href=True):
        parents = [p for p in anchor.parents if isinstance(p, Tag)]
        parents = parents[:next(i for i, p in enumerate(parents) if p is main)]
        if any(_is_skipped(p) or _has_class(p, "changesToParent") or _has_class(p, "legalArticle") for p in parents):
            continue
        headed = [p for p in parents if p.name == "section"]
        if headed and not has_articles:
            continue  # a document without articles: its parts are sections in the graph, and are read there
        href = str(anchor["href"])
        target_law = _href_law_id(href)
        if not target_law:
            continue
        part = _section_from_href(href) or (f"kap{_chapter_from_href(href)}" if _chapter_from_href(href) else "")
        key = (("f" if href.startswith("forskrift/") else "") + target_law, part.lower())
        if builder.lov_id and target_law[:10] > builder.lov_id[:10]:
            block = next((p for p in parents if p.name in ("article", "li", "td", "p")), anchor.parent)
            if not _names_act_by_date(_text_of(block), target_law):
                left_out.add(key)
                continue
        headings = [_text_of(h) for p in headed if (h := p.find(re.compile(r"^h[1-6]$")))]
        place = "remarks" if any(_REMARKS_RE.search(h) for h in headings) else "outside_sections"
        if key not in found or (found[key][1] == "remarks" and place != "remarks"):
            found[key] = (anchor, place)
    for anchor, place in found.values():
        href = str(anchor["href"])
        target_law, number, chapter = _href_law_id(href), _section_from_href(href), _chapter_from_href(href)
        to_id = _resolve_internal_section(builder, number, target_law=target_law, citation=href)
        if to_id is None and target_law == builder.lov_id:
            continue  # the document naming itself as a whole, or a part of itself that is no section in the graph
        if to_id is None:
            # Named by its address, not its words: "§ 5" stands for many laws in one set of remarks (issue #345).
            address = re.sub(r"/(?:ledd|setning|bokstav|nummer)/[^/\s]*", "", href, flags=re.IGNORECASE)
            to_id = builder.get_or_create_reference(address, href=address, target_section=number, target_law=target_law, target_chapter=chapter)
        if to_id and builder.add_edge("HENVISER_TIL", document_id, to_id, evidence=href):
            builder.edges[-1]["place"] = place
    return len(left_out - set(found))


SECTION_RANGE_RE = re.compile(rf"§§\s*(\d+\s*[{LETTER}]?)\s*(?:til|[-–—])\s*(\d+\s*[{LETTER}]?)", re.IGNORECASE)


def _section_range(data_name: str) -> tuple[str, str] | None:
    """First and last number of an article that stands for a run of sections, as "§§ 14 til 91" (issue #112).

    Lovdata marks such an article with ``§§`` in ``data-name``. It is one node; its ``number`` is the run,
    written with an en dash, and never the first number alone.
    """
    match = SECTION_RANGE_RE.fullmatch(data_name.strip())
    if not match:
        return None
    return _normalize_section_body(match.group(1)), _normalize_section_body(match.group(2))


def _extract_article_number(article: Tag) -> str | None:
    data_name = article.get("data-name") or ""
    value = article.select_one(".legalArticleValue")
    header_text = _text_of(article.select_one(".legalArticleHeader")) or _text_of(value)
    number = None

    span = _section_range(data_name)
    if span:
        return f"{span[0]}–{span[1]}"
    if data_name.startswith("§"):
        number = _parse_section_number(data_name if "§ " in data_name else data_name.replace("§", "§ ", 1))
        if number is None:
            number = _normalize_section_body(data_name.lstrip("§"))
    elif data_name:
        number = _parse_article_number(data_name)
        if number is None and re.fullmatch(rf"a[IVXLCDM]+", data_name, re.I):
            number = f"art-{data_name[1:].upper()}"
        # "a5", "a5a": Lovdata's own name for article 5 and 5a. The heading may be in another language
        # ("Article 5", "Artikel 5a") and is then not read, so the name is used (issue #114).
        if number is None and (named := re.fullmatch(rf"a(\d+[{LETTER}]?)", data_name, re.I)):
            number = f"art-{named.group(1)}"
        if number is None and "/" in data_name:
            number = data_name.replace("/", "-")
        elif number is None and re.fullmatch(rf"\d+[{LETTER}]?", data_name.strip()):
            number = data_name.strip()

    value_text = _text_of(value) if value is not None else ""
    if number is None and value_text:
        number = _parse_section_number(value_text) or _parse_article_number(value_text)
    if number is None and header_text:
        parsed = _parse_section_header(header_text)
        number = parsed[0] if parsed else _parse_article_number(header_text)
    return number


def _parse_nlod(
    soup: BeautifulSoup, *, source: str, builder: GraphBuilder, law_node_id: str, lov_id: str,
    nesting: dict[str, list[tuple[str, str, str]]] | None = None,
) -> bool:
    main = soup.find("main", class_="documentBody")
    articles = soup.select("main.documentBody article.legalArticle") or soup.select("article.legalArticle")
    if main is None and not articles:
        return False

    chapters_seen: set[str] = set()
    article_section_ids: list[str] = []
    addresses = _section_addresses(soup, articles)

    for article in articles:
        if not isinstance(article, Tag):
            continue
        number = _extract_article_number(article)
        if not number:
            continue

        title_el = article.select_one(".legalArticleTitle")
        header_text = _text_of(article.select_one(".legalArticleHeader"))
        title = _text_of(title_el) if title_el else ""
        if not title and header_text:
            parsed = _parse_section_header(header_text)
            title = parsed[1] if parsed else ""
        title = title.lstrip(". ").strip()
        if not title:
            title = f"§ {number}" if not number.startswith("art-") else number.replace("art-", "Art ")

        chap_num, chap_title, chap_key = _chapter_context(article, lov_id)
        chapter_id = f"chapter:{lov_id}:{_slug(str(chap_key))}"
        if chapter_id not in chapters_seen:
            chapters_seen.add(chapter_id)
            builder.add_node(
                {
                    "id": chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": str(chap_num),
                    "title": chap_title,
                }
            )
            builder.add_edge("CONTAINS", law_node_id, chapter_id)
            if nesting is not None:
                nesting[chapter_id] = _headings_above(article)

        section_id = _article_section_id(article, lov_id)
        status = "repealed" if re.search(r"\(Opphevet\)", title, re.I) else "in_force"
        builder.add_node(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": chapter_id,
                "number": number,
                "title": title,
                "status": status,
                "source_anchor": article.get("id"),
            }
        )
        if id(article) in addresses:
            builder.nodes[-1]["lovdata_url"] = addresses[id(article)]
            builder.nodes[-1]["lovdata_url_built_by"] = "connector"
        builder.count_pictures(article)
        builder.say_where_the_ledd_stand(article)
        span = _section_range(article.get("data-name") or "")
        if span:
            builder.nodes[-1]["number_first"], builder.nodes[-1]["number_last"] = span
        article_section_ids.append(section_id)
        builder.in_sections.add(id(article))
        builder.add_edge("CONTAINS", chapter_id, section_id)

        blocks = _section_blocks(article)
        if _leaves_words_out(article, blocks):
            builder.sections_with_words_left_out.append(section_id)
        ledd_ids: dict[str, str] = {}
        paragraph_ids: list[str] = []
        ordinal = 0
        for text, kind, label, parent_ledd in blocks:
            ordinal += 1
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            node = {
                "id": paragraph_id,
                "type": "paragraph",
                "section_id": section_id,
                "ordinal": ordinal,
                "text": text,
                "kind": kind if not label else f"{kind}:{label}",
            }
            builder.add_node(node)
            paragraph_ids.append(paragraph_id)
            if kind == "ledd":
                ledd_ids[f"ledd-{len(ledd_ids) + 1}"] = paragraph_id
                builder.add_edge("CONTAINS", section_id, paragraph_id)
            elif parent_ledd and parent_ledd in ledd_ids:
                builder.add_edge("CONTAINS", ledd_ids[parent_ledd], paragraph_id)
            else:
                builder.add_edge("CONTAINS", section_id, paragraph_id)

        _extract_conditions(builder, section_id, [text for text, kind in _with_whole_ledd(blocks) if kind == "ledd"])

        anchors = [
            a
            for a in article.find_all("a", href=True)
            if not any(isinstance(p, Tag) and _is_skipped(p) for p in a.parents)
            and not any(
                isinstance(p, Tag) and _has_class(p, "changesToParent") for p in a.parents
            )
        ]
        # Join only when "oppheves" is split from its lov/forskrift target across blocks.
        relation_texts = [words for text, _ in _with_whole_ledd(blocks) if (words := without_markers(text))]  # a block can be a mark alone
        needs_oppheves_join = any(
            re.search(r"\boppheves\b", t, re.I)
            and not re.search(
                r"\boppheves\b(?:\s+eller\s+endres)?\s*(?:følgende[^:.:]{0,40})?:?\s*(?:lov|forskrift)\b",
                t,
                re.I,
            )
            for t in relation_texts
        )
        if needs_oppheves_join and len(relation_texts) > 1:
            relation_texts.append(" ".join(relation_texts))
        _extract_structure_refs(
            builder,
            section_id,
            relation_texts,
            anchors,
            law_node_id=law_node_id,
        )
        # changesToParent notes are excluded from ledd/anchors; no HENVISER_TIL spam.

    # Laws without legalArticle (often amendment/repeal/commencement acts): synthesize
    # sections from Roman-numeral / heading parts that wrap legalP blocks.
    if not articles:
        root = main or soup
        # The pack states a path for a chapter or a part too (issue #580). Every part of the document is counted, also
        # one that becomes no section, so an address two of them share is given to neither.
        addresses = _section_addresses(soup, root.find_all("section"))
        for section in root.find_all("section"):
            if not isinstance(section, Tag):
                continue
            heading = section.find(re.compile(r"^h[1-6]$"))
            heading_text = _text_of(heading) if heading else (section.get("data-name") or "")
            parts = _act_blocks(section)
            if not parts:
                if _source_signs(section):
                    builder.sections_with_words_left_out.append(f"section:{lov_id}:{_slug(section.get('id') or heading_text)}")
                continue
            # References are read from the running words, lists and all: "Følgende forskrifter oppheves:" needs what follows it.
            running = [
                _text_of(p)
                for p in section.find_all("article")
                if (_has_class(p, "legalP") or _has_class(p, "defaultP")) and not _is_skipped(p)
            ]
            blocks = [without_markers(text) for text in running if text and text not in {"– – –", "- - -"}]
            chap_match = CHAPTER_RE.match(heading_text) if heading_text else None
            if chap_match:
                chap_num, chap_title = chap_match.groups()
            else:
                chap_num = (section.get("data-name") or heading_text or "del").replace(" ", "-")[:32]
                chap_title = heading_text or str(chap_num)
            section_key = section.get("id") or str(chap_num)
            chapter_id = f"chapter:{lov_id}:{_slug(section_key)}"
            if chapter_id not in chapters_seen:
                chapters_seen.add(chapter_id)
                builder.add_node(
                    {
                        "id": chapter_id,
                        "type": "chapter",
                        "law_id": law_node_id,
                        "number": str(chap_num),
                        "title": _norm_space(chap_title),
                    }
                )
                builder.add_edge("CONTAINS", law_node_id, chapter_id)
            section_id = f"section:{lov_id}:{_slug(section_key)}"
            if _leaves_words_out(section, parts):
                builder.sections_with_words_left_out.append(section_id)
            builder.add_node(
                {
                    "id": section_id,
                    "type": "section",
                    "law_id": law_node_id,
                    "chapter_id": chapter_id,
                    "number": str(chap_num),
                    "title": _norm_space(heading_text or str(chap_num)),
                    "status": "in_force",
                    "source_anchor": section.get("id"),
                }
            )
            if id(section) in addresses:
                builder.nodes[-1]["lovdata_url"] = addresses[id(section)]
                builder.nodes[-1]["lovdata_url_built_by"] = "connector"
            builder.in_sections.add(id(section))
            builder.count_pictures(section)
            builder.say_where_the_ledd_stand(section)
            builder.add_edge("CONTAINS", chapter_id, section_id)
            for ordinal, (text, kind, label, _) in enumerate(parts, start=1):
                paragraph_id = f"paragraph:{section_id}:{ordinal}"
                builder.add_node(
                    {
                        "id": paragraph_id,
                        "type": "paragraph",
                        "section_id": section_id,
                        "ordinal": ordinal,
                        "text": text,
                        "kind": kind if not label else f"{kind}:{label}",
                    }
                )
                builder.add_edge("CONTAINS", section_id, paragraph_id)
            anchors = [
                a
                for a in section.find_all("a", href=True)
                if not any(isinstance(p, Tag) and _is_skipped(p) for p in a.parents)
            ]
            _extract_structure_refs(builder, section_id, blocks, anchors, law_node_id=law_node_id)

    return sum(1 for n in builder.nodes if n["type"] == "section") > 0


def _paragraph_blocks_legacy(section_header: Tag) -> list[str]:
    blocks: list[str] = []

    def append_unique(text: str) -> None:
        if text and text not in blocks:
            blocks.append(text)

    for sibling in section_header.next_siblings:
        if isinstance(sibling, NavigableString) or not isinstance(sibling, Tag):
            continue
        if sibling.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            break
        if _is_skipped(sibling):
            continue
        nested = sibling.find_all(class_=re.compile(r"\b(avsnitt|ledd)\b"))
        if nested:
            for child in nested:
                if not any(isinstance(p, Tag) and _is_skipped(p) for p in child.parents):
                    append_unique(_text_of(child))
            continue
        classes = " ".join(sibling.get("class", []))
        if "avsnitt" in classes or "ledd" in classes or sibling.name in {"p", "li"}:
            append_unique(_text_of(sibling))
        elif "paragraf" in classes:
            for child in sibling.find_all(["p", "li"]):
                append_unique(_text_of(child))
    return blocks


def _parse_legacy(soup: BeautifulSoup, *, builder: GraphBuilder, law_node_id: str, lov_id: str) -> bool:
    root: Tag = soup.find(class_=re.compile(r"main-content|dokument")) or soup
    current_chapter_id: str | None = None
    found = False

    for header in root.find_all(re.compile(r"^h[1-6]$")):
        if not isinstance(header, Tag):
            continue
        if any(isinstance(p, Tag) and _is_skipped(p) for p in header.parents):
            continue
        text = _text_of(header)
        if not text:
            continue

        chapter_match = CHAPTER_RE.match(text)
        if chapter_match and header.name in {"h2", "h3"}:
            number, chapter_title = chapter_match.groups()
            current_chapter_id = f"chapter:{lov_id}:{number}"
            builder.add_node(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": number,
                    "title": _norm_space(chapter_title),
                    "source_anchor": header.get("id"),
                },
                allow_existing=True,
            )
            builder.add_edge("CONTAINS", law_node_id, current_chapter_id)
            continue

        parsed = _parse_section_header(text)
        if not parsed:
            if not text.lstrip().startswith("§"):
                continue
            continue

        found = True
        number, section_title = parsed
        if current_chapter_id is None:
            current_chapter_id = f"chapter:{lov_id}:0"
            builder.add_node(
                {
                    "id": current_chapter_id,
                    "type": "chapter",
                    "law_id": law_node_id,
                    "number": "0",
                    "title": "Uten kapittel",
                },
                allow_existing=True,
            )
            builder.add_edge("CONTAINS", law_node_id, current_chapter_id)

        section_id = f"section:{lov_id}:{number}"
        status = "repealed" if re.search(r"\(Opphevet\)", section_title, re.I) else "in_force"
        builder.add_node(
            {
                "id": section_id,
                "type": "section",
                "law_id": law_node_id,
                "chapter_id": current_chapter_id,
                "number": number,
                "title": section_title,
                "status": status,
                "source_anchor": header.get("id"),
            }
        )
        builder.add_edge("CONTAINS", current_chapter_id, section_id)

        blocks = _paragraph_blocks_legacy(header)
        for ordinal, block in enumerate(blocks, start=1):
            paragraph_id = f"paragraph:{section_id}:{ordinal}"
            builder.add_node(
                {
                    "id": paragraph_id,
                    "type": "paragraph",
                    "section_id": section_id,
                    "ordinal": ordinal,
                    "text": block,
                    "kind": "ledd",
                }
            )
            builder.add_edge("CONTAINS", section_id, paragraph_id)

        _extract_conditions(builder, section_id, blocks)
        anchors: list[Tag] = []
        for sibling in header.next_siblings:
            if isinstance(sibling, Tag) and sibling.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                break
            if isinstance(sibling, Tag) and not _is_skipped(sibling):
                anchors.extend(sibling.find_all("a", href=True))
        _extract_structure_refs(builder, section_id, blocks, anchors, law_node_id=law_node_id)

    return found


def parse_law_html(
    html: str,
    *,
    source: str = "inline",
    validate: bool = True,
) -> dict[str, Any]:
    """Parse Lovdata NLOD XML/HTML (or synthetic fixture HTML) into a law graph."""
    if not html or not html.strip():
        raise InputError("empty input: expected Lovdata HTML/XML content")
    # The parser is lenient, so a document cut off mid-way would otherwise
    # come out as a smaller graph that still validates.
    if re.search(r"<html\b", html, re.IGNORECASE) and not re.search(r"</html\s*>", html, re.IGNORECASE):
        raise InputError(f"input looks truncated: <html> is never closed in {source!r}")

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception as exc:  # pragma: no cover
        raise InputError(f"failed to parse HTML/XML: {exc}") from exc

    title = _detect_title(soup)
    lov_id = _detect_lov_id(soup, source_hint=source)
    kind = _detect_document_kind(soup, source_hint=source)
    eli = _detect_eli(soup, lov_id=lov_id, kind=kind)
    valid_from, valid_to, date_in_force_raw = _detect_document_validity(soup)
    # Statutes: law:{lov_id}. Regulations: forskrift:{lov_id} (never share the
    # law: prefix — two date-nr collisions exist with gjeldende-lover).
    law_node_id = f"forskrift:{lov_id}" if kind == "forskrift" else f"law:{lov_id}"
    builder = GraphBuilder(lov_id=lov_id)
    law_node: dict[str, Any] = {
        "id": law_node_id,
        "type": kind,
        "title": title,
        "eli": eli,
        "lov_id": lov_id,
        "source_path": source,
        "valid_from": valid_from,
        "valid_to": valid_to,
    }
    if date_in_force_raw is not None:
        law_node["date_in_force_raw"] = date_in_force_raw
    short = _detect_short_title(soup)
    if short:
        law_node["short_title"] = short
    dokid = _detect_dokid(soup)
    if dokid:
        law_node["dokid"] = dokid
    ministries = _detect_ministries(soup)
    if ministries:
        law_node["ministries"] = ministries
    builder.add_node(law_node)
    builder.acts_by_name = _acts_by_name(soup)

    nesting: dict[str, list[tuple[str, str, str]]] = {}
    parsed = _parse_nlod(soup, source=source, builder=builder, law_node_id=law_node_id, lov_id=lov_id, nesting=nesting)
    if not parsed:
        parsed = _parse_legacy(soup, builder=builder, law_node_id=law_node_id, lov_id=lov_id)

    _ingest_metadata_edges(builder, soup, law_node_id)
    left_out = _ingest_links_outside_sections(builder, soup, law_node_id)
    builder.move_links_off_shared_numbers()
    builder.mark_own_numbers()
    builder.resolve_references()
    _add_headings_above(builder, law_node_id, lov_id, nesting)
    # Read last: it takes the file's tree apart, and no node or edge made before it gets another id.
    in_file = [p for body in soup.find_all("main", class_="documentBody") for p in _pictures(body)]
    outside_texts, outside_left_out = _outside_texts(soup, builder.in_sections, law_node_id)
    for node in outside_texts:
        builder.add_node(node)
    # valid_from/valid_to stay on the law node only (never copy dateInForce onto
    # later-added sections/edges). Section-level amendment dates are future work.

    section_count = sum(1 for n in builder.nodes if n["type"] == "section")
    # A document may have no sections: a resolution with a heading only, or an old law written as running text
    # (issue #113). It is then the document node, its metadata edges and its text (outside_text). That is accepted for a regulation,
    # and for a law only when the file is a Lovdata document (it states its DokumentID and has a document body);
    # anything else with no sections is refused, so that a wrong or cut input does not pass as an empty law.
    is_lovdata_document = bool(dokid) and soup.find("main", class_="documentBody") is not None
    if section_count == 0 and kind != "forskrift" and not is_lovdata_document:
        raise InputError(
            f"no sections extracted from {source!r}; "
            "expected NLOD article.legalArticle or legacy § headers"
        )

    graph = {
        "meta": {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "agent": AGENT_NAME,
            "input_sha256": _stable_hash(html),
            "law_id": lov_id,
            "title": title,
            # Targets named outside the sections only, by links to an act made after the document (issue #312).
            "links_to_a_later_act_left_out": left_out,
            # Sections where a word of the file is not in the text, or not in its place (issue #488). Empty unless a reader is at fault.
            "sections_with_words_left_out": builder.sections_with_words_left_out,
            # Whether a word outside the sections is in no outside_text, or not in its place (issue #515). False unless a reader is at fault.
            "outside_text_left_out": outside_left_out,
            # Pictures in the file that neither a section nor a text outside the sections tells of (issue #516). 0 unless a reader is at fault.
            "pictures": len(in_file),  # each once; a chapter and a part of it that are both sections of the graph each tell of the picture in the part
            "pictures_not_told_of": sum(1 for p in in_file if id(p) not in builder.pictures) - sum(n.get("pictures", 0) for n in outside_texts),
        },
        "nodes": builder.nodes,
        "edges": builder.edges,
    }

    if validate:
        assert_valid(graph, load_schema())
    return graph


def _read_tar_member(path: Path, member: str | None, *, allow_first: bool = False) -> tuple[str, str]:
    try:
        archive = tarfile.open(path, "r:bz2")
    except tarfile.TarError as exc:
        raise InputError(f"invalid or unreadable tar.bz2 archive: {path}: {exc}") from exc

    with archive:
        members = [
            m
            for m in archive.getmembers()
            if m.isfile() and m.name.lower().endswith((".html", ".htm", ".xhtml", ".xml"))
        ]
        if not members:
            raise InputError(f"no HTML/XML members in {path}")
        chosen = None
        if member:
            for item in members:
                if item.name == member or item.name.endswith(member):
                    chosen = item
                    break
            if chosen is None:
                raise InputError(f"member not found in archive: {member}")
        else:
            if not allow_first:
                raise InputError(
                    f"{path} is a multi-file archive; pass --member "
                    f"(e.g. nl/nl-20110624-030.xml) or --first for debugging"
                )
            chosen = sorted(members, key=lambda m: m.name)[0]
        extracted = archive.extractfile(chosen)
        if extracted is None:
            raise InputError(f"unable to read member: {chosen.name}")
        raw = extracted.read()
        try:
            data = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise InputError(f"member {chosen.name} is not valid UTF-8: {exc}") from exc
        if not data.strip():
            raise InputError(f"member {chosen.name} is empty")
        return data, f"{path}#{chosen.name}"


def parse_path(
    path: str | Path,
    *,
    member: str | None = None,
    validate: bool = True,
    allow_first: bool = False,
) -> dict[str, Any]:
    """Parse a local HTML/XML file or Lovdata .tar.bz2 pack member."""
    file_path = Path(path)
    if not file_path.exists():
        raise InputError(f"path not found: {file_path}")
    if file_path.is_dir():
        raise InputError(f"expected a file, got directory: {file_path}")

    if file_path.suffixes[-2:] == [".tar", ".bz2"] or file_path.name.endswith(".tar.bz2"):
        html, source = _read_tar_member(file_path, member, allow_first=allow_first)
        return parse_law_html(html, source=source, validate=validate)

    try:
        html = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"file is not valid UTF-8: {file_path}: {exc}") from exc
    except OSError as exc:
        raise InputError(f"unable to read {file_path}: {exc}") from exc
    return parse_law_html(html, source=str(file_path), validate=validate)


def iter_pack_members(path: str | Path) -> Iterable[str]:
    """Yield HTML/XML member names from a Lovdata .tar.bz2 pack."""
    file_path = Path(path)
    try:
        with tarfile.open(file_path, "r:bz2") as archive:
            for member in archive.getmembers():
                if member.isfile() and member.name.lower().endswith((".html", ".htm", ".xhtml", ".xml")):
                    yield member.name
    except tarfile.TarError as exc:
        raise InputError(f"invalid or unreadable tar.bz2 archive: {file_path}: {exc}") from exc
