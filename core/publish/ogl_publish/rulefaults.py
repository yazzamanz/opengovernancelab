"""Possible faults in the rules themselves: what one line of the list has to say, and what the build works out from it.

The list is ``core/publish/drafts/rule_faults.jsonl``, one finding to a line, and it is the one place a fault in a law, a regulation,
a circular or another public source is written down. A finding is never proven by this project: it says what the text says, what it
does not fit with, why that matters and how it could be put right, so that the body responsible can look and decide.

``steps/rulefaults.py`` takes the lines into the build. ``scripts/rule_faults.py`` adds a line and reads the sources again, and
uses the same rules as the build, so a line that is let in there does not stop the build later.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from .modeltext import marking_faults

KIND = "rule_fault"
TYPES = ("instruks", "ordlyd", "logikk", "tall", "henvisning", "navn")
BASES = ("source_says", "text_shows", "models_agree")  # the source or its publisher says it; anyone who reads the two texts sees it; two models agree
WEIGHTS = (1, 2, 3)  # can lead to a wrong answer or act; sends the reader wrong or leaves a doubt; tidying, the meaning is clear
CLOSED = ("fixed", "not_a_fault")
STATES = ("open", "text_changed", "fixed", "not_a_fault")
FIELDS = frozenset({"id", "kind", "type", "weight", "basis", "mentions_kommune", "where", "quote", "wrong_nb", "why_nb", "against", "against_note_nb", "fix", "fix_nb",
                    "coming_nb", "written_on", "generated_by", "checked_by", "review_status", "closed"})
IN_LAW = frozenset({"document_id", "place"})
OUTSIDE = frozenset({"title", "publisher", "responsible", "url", "place", "read_on"})
NO_MINISTRY = "Ikke oppgitt hos Lovdata"
MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
_DOCUMENT = re.compile(r"(law|forskrift):(\d{4})-(\d\d)-(\d\d)-(\d+)")
_LIST_MARK = re.compile(r"^\s*(?:\(?(?:\d{1,3}|[a-zæøå]{1,2}|[ivx]{1,5})[.)]|[–—-])\s+", re.IGNORECASE)


def _day(value: Any) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def _said(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _address(value: Any) -> bool:
    return isinstance(value, str) and re.match(r"https://[^\s/]+", value) is not None


def plain(text: str | None) -> str:
    """Letters and figures alone, without the number or letter a list point begins with: what two printings of the same words share."""
    return re.sub(r"\W+", "", " ".join(_LIST_MARK.sub("", line) for line in (text or "").splitlines())).lower()


def stands_in(quote: str, text: str | None) -> bool:
    """Whether the words stand in the text. The marks of a list may be in the quote, in the text or in neither."""
    if not (words := plain(quote)):
        return False
    return words in plain(text) or words in re.sub(r"\W+", "", text or "").lower()


def place_key(place: str) -> str:
    """"§ 4-3 a" and "4-3a" are the same place."""
    return re.sub(r"[\s§]+", "", place).lower()


def line_id(line: Mapping[str, Any]) -> str:
    where = line["where"]
    key = "\n".join([where.get("document_id") or where["title"], str(where.get("place")), line["quote"], line["type"], ""])
    return "rule-fault-" + hashlib.sha256(key.encode()).hexdigest()[:10]


def shape_faults(line: Mapping[str, Any]) -> list[str]:
    """The fields of a line that are not as the contract has them. A finding without its proof is not let in."""
    where, against, fix, closed, checked = (line.get(k) for k in ("where", "against", "fix", "closed", "checked_by"))
    if set(line) != FIELDS:
        return sorted(set(line) ^ FIELDS)
    where = where if isinstance(where, Mapping) else {}
    in_law = set(where) == IN_LAW and _DOCUMENT.fullmatch(str(where["document_id"])) is not None and _said(where["place"])
    outside = set(where) == OUTSIDE and all(_said(where[k]) for k in ("title", "publisher", "responsible", "place")) and _address(where["url"]) and _day(where["read_on"])
    cited = isinstance(against, list) and all(
        isinstance(a, Mapping) and set(a) == {"document_id", "place", "quote"} and _DOCUMENT.fullmatch(str(a["document_id"])) is not None
        and (_said(a["place"]) and _said(a["quote"]) or a["place"] is None and a["quote"] is None) for a in against)
    good = {
        "where": in_law or outside, "type": line["type"] in TYPES, "weight": line["weight"] in WEIGHTS and not isinstance(line["weight"], bool), "basis": line["basis"] in BASES,
        "mentions_kommune": isinstance(line["mentions_kommune"], bool), "against": cited,
        **{k: _said(line[k]) for k in ("quote", "wrong_nb", "why_nb", "fix_nb")}, **{k: line[k] is None or _said(line[k]) for k in ("against_note_nb", "coming_nb")},
        "fix": fix is None or isinstance(fix, Mapping) and set(fix) == {"from", "to"} and _said(fix["from"]) and isinstance(fix["to"], str) and fix["from"] != fix["to"] and fix["from"] in str(line["quote"]),
        "checked_by": checked is None or isinstance(checked, Mapping) and _said(checked.get("model")) and _said(checked.get("version")),
        "closed": closed is None or isinstance(closed, Mapping) and set(closed) == {"how", "on", "now", "source", "why_nb"} and closed["how"] in CLOSED and _day(closed["on"])
                  and _said(closed["now"]) and _address(closed["source"]) and _said(closed["why_nb"]),
    }
    if not all(good.values()):
        return [name for name, ok in good.items() if not ok]
    faults = marking_faults(line)
    if line["id"] != line_id(line):
        faults.append("id")
    # Two readers agreeing is the basis, so the second one is named.
    if line["basis"] == "models_agree" and checked is None:
        faults.append("checked_by")
    return faults


def act(document_id: str, title: str | None) -> str:
    """An act as a rule cites it: "lov 27. juni 2008 nr. 71 om planlegging og byggesaksbehandling (plan- og bygningsloven)"."""
    kind, year, month, dayno, number = _DOCUMENT.fullmatch(document_id).groups()  # type: ignore[union-attr]
    name = re.sub(r"\s+", " ", title or "").strip()
    head = f"{'lov' if kind == 'law' else 'forskrift'} {int(dayno)}. {MONTHS[int(month) - 1]} {year}" + (f" nr. {number}" if number != "0" else "")
    if re.match(r"(?:lov|forskrift)\s+(?:om|til|for|av|angående|vedrørende|vedkommende)\b", name, re.IGNORECASE):
        return f"{head} {name.split(' ', 1)[1]}"
    return f"{head} «{name}»" if name else head


def amendment(line: Mapping[str, Any], title: str | None) -> str | None:
    """The correction as one sentence the responsible body can take into its own proposal; none when it has to make a choice first."""
    fix, where = line["fix"], line["where"]
    if not fix:
        return None
    at = f"I {act(where['document_id'], title)} {where['place']}" if "document_id" in where else f"I «{where['title']}», {where['place']},"
    words = " ".join(line["quote"].split())
    context = f"{'' if at.endswith(',') else ','} der det står «{words}»," if len(words) > len(fix["from"]) + 1 else ""
    change = f"skal «{fix['from']}» endres til «{fix['to']}»" if fix["to"].strip() else f"skal «{fix['from']}» tas ut"
    return f"{at}{context} {change}."


def state_of(line: Mapping[str, Any], stands: bool | None) -> str:
    """What is known of a finding today. ``stands`` is whether its words are still in the source, None when the build cannot read the source.

    Words that stand are open, whatever a line says. Words that are gone are a changed text, never a fixed fault, until somebody has read the
    new text and closed the line with it."""
    closed = line["closed"]
    if closed and closed["how"] == "not_a_fault":
        return "not_a_fault"
    if closed and not stands:
        return "fixed"
    return "text_changed" if stands is False else "open"


def order(row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Open before closed, what matters most first, and what the source itself says before what a model reads out of it."""
    return (STATES.index(row["state"]), row["weight"], BASES.index(row["basis"]), row["document_id"] or "", row["title"], row["place"], row["id"])


def counts(rows: Iterable[Mapping[str, Any]], key: str) -> dict[Any, int]:
    found: dict[Any, int] = {}
    for row in rows:
        for value in row[key] if isinstance(row[key], list) else [row[key]]:
            found[value] = found.get(value, 0) + 1
    return found
