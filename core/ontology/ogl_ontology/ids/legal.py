"""Law and regulation identifiers: Lovdata date-number ids and ELI (issue #4).

The date-number id (``lov_id``, ``YYYY-MM-DD-N``) and the ELI are two spellings
of the same Lovdata key, but one is not a plain rewrite of the other:

* the ELI number is padded to at least two digits (``1884-06-14-3`` is
  ``/eli/lov/1884/06/14/03``);
* a law with no number (``1814-05-17``) has the ELI number ``0``.

That rule was checked against the ELI Lovdata states in the header of every
document in the "gjeldende lover" pack dated 2026-12-22: it reproduces all 781
stated ELIs.
No pack of regulations is on main, so for ``forskrift`` the same rule is applied
but is not yet checked against Lovdata's own headers.
"""

from __future__ import annotations

import datetime
import re
import urllib.parse

from .citation import section_end

ELI_BASE = "https://lovdata.no/eli"
KINDS = ("lov", "forskrift")

_LOV_ID_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?")
_ELI_RE = re.compile(
    r"^(?:https?://(?:www\.)?lovdata\.no)?/?eli/(?P<kind>lov|forskrift)/"
    r"(?P<y>\d{4})/(?P<m>\d{2})/(?P<d>\d{2})/(?P<num>\d+)(?P<rest>.*)$"
)
# https://lovdata.no/dokument/NL/lov/1997-02-28-19/KAPITTEL_10-1#§25-1,
# https://lovdata.no/lov/1997-06-13-44, and the bare forms NL/lov/..., lov/...
_DOC_RE = re.compile(
    r"^(?:https?://(?:www\.)?lovdata\.no/)?(?:dokument/)?(?:(?P<base>[A-Z]{2,5})/)?"
    r"(?P<kind>lov|forskrift)/(?P<id>\d{4}-\d{2}-\d{2}(?:-\d+)?)(?![\d-])(?P<rest>.*)$"
)
# Lovdata document ids as printed in references: LOV-2011-06-24-30, FOR-2011-12-16-1256.
_DOKID_RE = re.compile(
    r"^(?P<kind>LOV|FOR)-(?P<id>\d{4}-\d{2}-\d{2}(?:-\d+)?)(?![\d-])(?P<rest>.*)$", re.IGNORECASE
)
# Law-graph node ids: law:2011-06-24-30 for a law, forskrift:2011-12-16-1256 for a regulation.
_NODE_RE = re.compile(r"^(?P<prefix>law|forskrift):(?P<id>\d{4}-\d{2}-\d{2}(?:-\d+)?)$")
_NODE_PREFIX = {"lov": "law", "forskrift": "forskrift"}
_BARE_RE = re.compile(r"^(?P<id>\d{4}-\d{2}-\d{2}(?:-\d+)?)$")

_MONTHS = {
    "januar": 1, "februar": 2, "mars": 3, "april": 4, "mai": 5, "juni": 6,
    "juli": 7, "august": 8, "september": 9, "oktober": 10, "november": 11, "desember": 12,
}  # fmt: skip
# "lov 24. juni 2011 nr. 30", "forskrift 16. desember 2011 nr. 1256", "lov 17. mai 1814".
_CITATION_RE = re.compile(
    r"\b(?P<kind>lov|forskrift)\s+(?:av\s+)?(?P<d>\d{1,2})\.?\s+(?P<month>[a-zæøå]+)\s+(?P<y>\d{4})"
    r"(?:\s+nr\.?\s*(?P<num>\d+))?",
    re.IGNORECASE,
)


class InvalidLegalId(ValueError):
    """The value is not a Lovdata date-number id or ELI."""


def _check_date(year: str, month: str, day: str, original: str) -> None:
    try:
        datetime.date(int(year), int(month), int(day))
    except ValueError:
        raise InvalidLegalId(f"not a date in a Lovdata id: {original!r}") from None


def normalise_lov_id(lov_id: str) -> str:
    """Return ``YYYY-MM-DD-N`` (or ``YYYY-MM-DD`` for a law with no number).

    Leading zeros on the number are dropped, because the law graph and the
    Lovdata document id both write ``1884-06-14-3``.
    """
    match = _LOV_ID_RE.fullmatch(lov_id.strip())
    if not match:
        raise InvalidLegalId(f"not a Lovdata date-number id: {lov_id!r}")
    year, month, day, number = match.groups()
    _check_date(year, month, day, lov_id)
    if number is None or int(number) == 0:
        return f"{year}-{month}-{day}"
    return f"{year}-{month}-{day}-{int(number)}"


DOCUMENT_BASE = "https://lovdata.no/dokument"
_DOCUMENT_PATH_RE = re.compile(r"^[A-Z]{2,5}/(?:lov|forskrift)/\d{4}-\d{2}-\d{2}(?:-\d+)?$")


def document_url(dokid: str | None, section_number: str | None = None) -> str | None:
    """The page where a person reads a law or regulation on lovdata.no, from Lovdata's own document path.

    ``dokid`` is the path Lovdata writes in the header of every file in its packs, such as ``NL/lov/2005-06-17-64``,
    ``SF/forskrift/2005-12-16-1477`` or ``DEL/forskrift/2011-12-16-1253``. The folder cannot be worked out from
    the id: central regulations, delegations, instructions and Storting resolutions lie in different folders.
    Without a ``dokid`` of that shape there is no link, and None is returned.

    The ELI is the identifier. Opened in a browser it shows a table of metadata that Lovdata marks as a beta,
    not the text. Nothing here is checked against lovdata.no, whose robots.txt disallows automated access.
    """
    if not dokid or not _DOCUMENT_PATH_RE.match(dokid):
        return None
    address = f"{DOCUMENT_BASE}/{dokid}"
    return f"{address}/§{section_number}" if section_number else address


def canonical_eli(lov_id: str, kind: str = "lov") -> str:
    """Canonical ELI for a date-number id: ``https://lovdata.no/eli/{kind}/YYYY/MM/DD/N``."""
    if kind not in KINDS:
        raise InvalidLegalId(f"kind must be one of {KINDS}: {kind!r}")
    year, month, day, *rest = normalise_lov_id(lov_id).split("-")
    number = rest[0].zfill(2) if rest else "0"
    return f"{ELI_BASE}/{kind}/{year}/{month}/{day}/{number}"


def lov_id_from_eli(eli: str) -> tuple[str, str]:
    """``(kind, lov_id)`` for an absolute or relative Lovdata ELI."""
    match = _ELI_RE.match(urllib.parse.unquote(eli.strip()))
    if not match:
        raise InvalidLegalId(f"not a Lovdata ELI: {eli!r}")
    return match["kind"], _id_from_eli_match(match, eli)


def _id_from_eli_match(match: re.Match[str], original: str) -> str:
    _check_date(match["y"], match["m"], match["d"], original)
    return normalise_lov_id(f"{match['y']}-{match['m']}-{match['d']}-{match['num']}")


def parse_document_ref(value: str) -> dict[str, str | None] | None:
    """Find the document a reference names. Returns ``None`` when no form matches.

    The result has ``kind`` (``lov``, ``forskrift``, or ``None`` when the form
    does not say), ``lov_id``, ``form`` (which spelling matched) and ``rest``
    (whatever followed the document, where a section may be).
    """
    text = urllib.parse.unquote(value).strip()
    try:
        if match := _ELI_RE.match(text):
            return _hit(match["kind"], _id_from_eli_match(match, value), "eli", match["rest"])
        if match := _DOC_RE.match(text):
            return _hit(match["kind"], normalise_lov_id(match["id"]), "document_url", match["rest"])
        if match := _DOKID_RE.match(text):
            kind = "lov" if match["kind"].upper() == "LOV" else "forskrift"
            return _hit(kind, normalise_lov_id(match["id"]), "dokid", match["rest"])
        if match := _NODE_RE.match(text):
            kind = "lov" if match["prefix"] == "law" else "forskrift"
            return _hit(kind, normalise_lov_id(match["id"]), "law_graph_id", "")
        if match := _BARE_RE.match(text):
            return _hit(None, normalise_lov_id(match["id"]), "lov_id", "")
        if (match := _CITATION_RE.search(text)) and match["month"].lower() in _MONTHS:
            month = _MONTHS[match["month"].lower()]
            raw = f"{match['y']}-{month:02d}-{int(match['d']):02d}"
            if match["num"]:
                raw += f"-{match['num']}"
            return _hit(match["kind"].lower(), normalise_lov_id(raw), "citation", text[match.end() :])
    except InvalidLegalId:
        return None
    return None


def _hit(kind: str | None, lov_id: str, form: str, rest: str) -> dict[str, str | None]:
    return {"kind": kind, "lov_id": lov_id, "form": form, "rest": rest}


def lov_id_from_any(value: str) -> str | None:
    """The date-number id named by any Lovdata URL, ELI, document id or citation."""
    parsed = parse_document_ref(value)
    return parsed["lov_id"] if parsed else None


def law_graph_id(lov_id: str, kind: str = "lov") -> str:
    """Law-graph node id: ``law:{id}`` for a law, ``forskrift:{id}`` for a regulation.

    The two prefixes keep a regulation apart from a law with the same
    date-number; two such pairs exist in the current packs.

    The id segment is the one ``law_graph_agent`` emits, which always has a
    number: a law Lovdata writes without one (``LOV-1814-05-17``) is the node
    ``law:1814-05-17-0``. ``lov_id`` stays in Lovdata's form (``1814-05-17``),
    so use this function, not string formatting, to get from one to the other.
    """
    if kind not in KINDS:
        raise InvalidLegalId(f"kind must be one of {KINDS}: {kind!r}")
    segment = normalise_lov_id(lov_id)
    if segment.count("-") == 2:
        segment += "-0"
    return f"{_NODE_PREFIX[kind]}:{segment}"


# § number as the law graph writes it: 19, 3a, 17aa, 3-2a, 2A-1, 3-3-1.
_LETTER = "A-Za-zÆØÅæøå"
# One or two letters written straight after the digits: 3a, 17aa.
_ATTACHED = rf"(?:[{_LETTER}]{{1,2}}(?![{_LETTER}]))?"
# A single letter after a space counts only when it stands alone: "§ 3-2 a".
# "§ 4 og 5", "§ 3-1 om helse" and "§ 1 jf. § 2" keep the bare number, and so
# do "i" and "å", which are words ("§ 4 i loven"). A letter before a hyphen
# ("§ 12 a-c", "§ 4 e-post") is not taken either, and neither is a point in the
# section: "§ 8-1 L.2", and "§ 5-4 a)" by citation.section_end.
_SPACED = rf"(?:\s+(?![iIåÅ])[{_LETTER}](?![{_LETTER}\d-]|\.\d))?"
_SECTION_RE = re.compile(
    r"§+\s*(?P<body>(?:"
    rf"\d+\s?[{_LETTER}]-\d+{_ATTACHED}"  # 2 A-1, 4A-2: letter in the chapter position
    rf"|\d+{_ATTACHED}(?:-\d+{_ATTACHED}){{0,2}}"  # 19, 3a, 17aa, 3-2a, 5-6, and 3-3-1 in regulations
    rf"){_SPACED})(?![{_LETTER}\d]|-\d)"
)


def section_number(text: str) -> tuple[str | None, str | None]:
    """``(number, raw)`` for the first ``§`` in ``text``.

    ``raw`` is what follows the ``§`` as written (``None`` when there is no
    ``§``, ``""`` for a bare one). ``number`` is the compact form the law graph
    uses in its ``number`` field (``3-2a``, ``2A-1``), or ``None`` when the text
    after the ``§`` is not a section number.

    A word after the number is never read as a letter suffix: ``§ 4 og 5`` is
    ``4``. Where the text is ambiguous the shorter number is returned, so
    ``§ 12 a-c`` gives ``12`` and ``§ 216 i`` gives ``216``. ``§ 5-4 a)`` is point a
    in ``5-4``.
    """
    decoded = urllib.parse.unquote(text)
    if "§" not in decoded:
        return None, None
    raw = decoded.split("§", 1)[1].lstrip("§").strip()
    match = _SECTION_RE.search(decoded)
    return _number(decoded, match)[0] if match else None, raw


def section_at(text: str, at: int) -> tuple[str, int] | None:
    """The section number after the ``§`` that stands at ``at``, by the rule ``section_number`` uses, and where it ends."""
    match = _SECTION_RE.match(text, at)
    return _number(text, match) if match else None


def _number(text: str, match: re.Match[str]) -> tuple[str, int]:
    end = section_end(text, match.start("body"), match.end())
    return re.sub(r"\s+", "", text[match.start("body"):end]), end
