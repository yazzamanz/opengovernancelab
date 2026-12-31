"""The source's own words for a fact, found in the source when the build runs (issue #669).

A fact in an AI summary has its proof beside it. Most summaries were written with the source's words in the draft (``passages``).
A fact can also say where the words stand (``find``), and then no words are typed in: the build looks them up and shows what it found.
A fact with neither has an address of exactly its figures at SSB (``ssb``), or says plainly why its source could not be read
(``no_proof``). A fact with none of the four stops the build.

``find`` is a list of places to look. A place is one of four:

- a page or a file outside: ``words`` are fragments, and the whole sentence round each is shown; ``rows`` are fragments of lines in a
  table, and the whole line is shown (with ``every``, all the lines that have the fragment; with ``until``, also the lines under it to the first that ends so, for a row
  of a table that a file has over several lines). ``url`` and ``title`` say where, when it is not the address of the fact itself.
  ``scripts/fact_words.py`` reads these before the build and gives them as a file (``--fact-words``);
- ``answers``: measures of ``kommune_outlook_figure``: the question and what this kommune answered;
- ``consultation``: an id in ``ministry_consultation``: its title and its deadline, as the ministries' list has them;
- ``section_id``: a section of this build, with ``words`` as above and ``in_force_state``, the state the law must still have, or ``any`` when the fact is as true
  the day the law comes into force.

A fragment is a key to search with and is never shown. It must fit one place in the source and no more. When a source does not answer,
or no longer has the words, the fact is shown without proof and the page says so in words (``REASONS``). For the rows in ``core/publish/sources``
a fragment that has never fitted its page or file stops the build instead (``Words.unmatched``, issue #1287): a typo would
else stand as «not found» until a reader saw it. One that fitted before stays «not found», since a page someone else edits must not hold the build.

Each source keeps its own words (``places``, issue #1097): the text of a law never stands as the words of a ministry, nor a consultation as the law's.

A page of Stortinget's recommendation on an audit that did not answer is not the end (issue #1499): the build holds Riksrevisjonen's conclusions, advice
and graded passages from the same recommendation, read from Stortinget's open data (``ministry_audit``). The fragments are looked for there, by the same rules, and the fact names
the audit in ``audit``, so the page can say where the words were read. A page that answered and no longer has the words stays «not found».
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import date
from typing import Any

INPUT, SOURCE = "fact_words", "fact-words"
ATTRIBUTION = "Sitatene er hentet fra kildene som er nevnt ved hver opplysning."
# Why a fact is shown without proof. The first is written in the draft; the others are found when the build runs. The page has the words for each (ki.js).
REFUSED, NOT_READ, NOT_FOUND = "refused", "not_read", "not_found"
REASONS = (REFUSED, NOT_READ, NOT_FOUND)
PROOFS = ("words", "ssb", "worked_out")
FROM_SOURCE, FROM_LAW, FROM_CONSULTATION = "source", "law", "consultation"   # whose words a place of ``places`` holds
AUDITS = "ministry_audit"
_ACT_ID = re.compile(r"(law|forskrift):(\d{4})-(\d\d)-(\d\d)-(\d+)$")
SHORTEST_KEY, LONGEST_WORDS, ANY_STATE, MOST_LINES = 2, 700, "any", 5
_NOTE = re.compile(r"((?:[a-zæøå)]|\d{4})\.)\d{1,3}(?=\s+[A-ZÆØÅ]|$)")   # the number of a footnote, set after the full stop
# A sentence ends where the next begins, also at the number of the next paragraph of a section ("(2)"), and at the mark of a point in a list ("•", and "o" for a point under it): a file's text has the whole list in one run.
_SENTENCE = re.compile(r"(?<!\bSt\.)(?<=[.!?])\s+(?=[«\"(–-]?\s?[A-ZÆØÅ]|\(\d+\)\s)|\s*[•\uf0b7]\s*|(?<=\S)\s+o\s+(?=\S)")
_HEADING_NUMBER, _CONTENTS, _END = re.compile(r"^\d+(?:\.\d+)+\.?\s+(?=[A-ZÆØÅ])"), re.compile(r"\.{4}"), " .:;,»[]"


def one_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\u00ad", "").split())


def _keys(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(k, str) and len(k) >= SHORTEST_KEY and k == one_line(k) for k in value)


def _is_day(value: Any) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def is_place(place: Any) -> bool:
    if not isinstance(place, Mapping):
        return False
    if "answers" in place:
        return set(place) == {"answers"} and bool(place["answers"]) and _keys(place["answers"])
    if "consultation" in place:
        return set(place) == {"consultation"} and isinstance(place["consultation"], str)
    if "section_id" in place:
        return set(place) == {"section_id", "words", "in_force_state"} and bool(place["words"]) and _keys(place["words"])
    named = ("url" in place) == ("title" in place) and str(place.get("url", "https://")).startswith("https://")
    if "until" in place and not (place.get("rows") and "every" not in place and _keys([place["until"]])):
        return False
    return named and set(place) <= {"url", "title", "words", "rows", "every", "until"} and place.get("every", True) is True and _keys(place.get("words", [])) and _keys(place.get("rows", [])) and bool(place.get("words") or place.get("rows"))


def _page(url: Any) -> str:
    """An address without its question and its last slash: the page of a recommendation and the same page whole (``?all=true``) are one."""
    return str(url).split("#")[0].split("?")[0].rstrip("/")


def audit_text(audit: Mapping[str, Any]) -> list[str]:
    """Riksrevisjonen's conclusions, advice and graded passages in an audit row, a line for each point and each point of its list, as the recommendation renders them."""
    return [one_line(t) for part in ("conclusions", "advice", "graded_sentences") for point in audit.get(part) or [] for t in (point.get("text"), *(point.get("items") or [])) if isinstance(t, str) and t.strip()]


def outside(place: Mapping[str, Any]) -> bool:
    return not {"answers", "consultation", "section_id"} & set(place)


def key(url: str, place: Mapping[str, Any]) -> str:
    """The name one place has in the file of words: the address and what is looked for there."""
    return json.dumps([place.get("url", url), place.get("words", []), place.get("rows", []), *(["every"] if place.get("every") else []), *(["until", place["until"]] if "until" in place else [])], ensure_ascii=False)


def asked_at(row: Mapping[str, Any]) -> str:
    """Where the words of a row in ``core/publish/sources`` are read: its file or its data, when the reader is sent to a page about it."""
    return str(row.get("pdf_url") or row.get("data_url") or row["url"])


def faults(fact: Mapping[str, Any]) -> list[str]:
    """What is wrong with how a fact of a draft is proved. A fault stops the build."""
    has = [k for k in ("passages", "ssb", "find", "no_proof") if fact.get(k)]
    if not has:
        return ["fact_without_proof"]
    wrong = ["more_than_one_proof"] if len(has) > 1 and has != ["passages", "ssb"] else []
    if "find" in has and not (isinstance(fact["find"], list) and all(is_place(p) for p in fact["find"])):
        wrong.append("place_not_read")
    if "no_proof" in has and fact["no_proof"] != REFUSED:
        wrong.append("reason_not_known")
    if "asked_on" in fact and not (fact.get("no_proof") == REFUSED and _is_day(fact["asked_on"])):
        wrong.append("asked_on_not_read")
    return wrong


def sentence_with(lines: Iterable[str], fragment: str) -> str | None:
    """The one sentence that has the fragment. When the fragment begins with a capital letter the sentence is taken from there on, since the text of a file
    does not tell a heading from the sentence under it. None when no sentence has it, or two that differ. A long report says the same in its summary, in a heading
    and in the text: the number of a heading and the sign at the end make no other sentence, and the list of contents is not read. A sentence that is
    the fragment and nothing more comes before the longer ones, as in ``rows_with``."""
    found: dict[str, str] = {}
    longest = max(fragment.split("."), key=len).strip()   # the number of a footnote is taken out after a full stop, so this piece stands in the line as it is
    for line in map(one_line, lines):
        if longest not in line:
            continue
        for sentence in _SENTENCE.split(_NOTE.sub(r"\1", line)):
            if (at := sentence.find(fragment)) >= 0 and not _CONTENTS.search(sentence):
                said = sentence[at:] if fragment[0].isupper() else _HEADING_NUMBER.sub("", sentence)
                known = found.get(said.rstrip(_END))
                if known is None or not known.endswith(".") and said.endswith("."):
                    found[said.rstrip(_END)] = said
    if (whole := fragment.rstrip(_END)) in found:
        return found[whole]
    return next(iter(found.values())) if len(found) == 1 and len(next(iter(found.values()))) <= LONGEST_WORDS else None


def rows_with(lines: Iterable[str], fragment: str, every: bool = False, until: str | None = None) -> list[str] | None:
    """The one line that has the fragment, whole, or ``every`` line that has it. A line that is the fragment and nothing more comes before the longer ones: Bø, and not Bømlo.
    With ``until`` the row goes on to the first line that ends so, and is one piece."""
    if until is not None:
        whole = [one_line(line).strip(" |") for line in lines]
        starts = [n for n, line in enumerate(whole) if fragment in line]
        end = next((n for n in range(starts[0], min(starts[0] + MOST_LINES, len(whole))) if whole[n].endswith(until)), None) if len(starts) == 1 else None
        return None if end is None else [" ".join(whole[starts[0]:end + 1])]
    found = list(dict.fromkeys(line for raw in lines if fragment in (line := one_line(raw).strip(" |"))))
    if fragment in found and not every:
        return [fragment]
    return found if found and (every or len(found) == 1) and all(len(line) <= LONGEST_WORDS for line in found) else None


def words_at(place: Mapping[str, Any], text: Iterable[str], rows: Iterable[str] | None = None) -> list[str] | None:
    """What the source says at a place, or None when one of the fragments is not found there. ``rows`` are the lines of the source where they are not its sentences."""
    text = list(text)
    lines = text if rows is None else list(rows)
    said = [*([s] if (s := sentence_with(text, k)) else None for k in place.get("words", [])), *(rows_with(lines, k, bool(place.get("every")), place.get("until")) for k in place.get("rows", []))]
    return None if None in said else list(dict.fromkeys(s for found in said for s in found))


def missing_at(place: Mapping[str, Any], text: Iterable[str], rows: Iterable[str] | None = None) -> list[str]:
    """The fragments of a place that fit no sentence or line of the source, or more than one: why ``words_at`` gave None (issue #1287)."""
    text = list(text)
    lines = text if rows is None else list(rows)
    return [k for k in place.get("words", []) if not sentence_with(text, k)] + [k for k in place.get("rows", []) if not rows_with(lines, k, bool(place.get("every")), place.get("until"))]


class Words:
    """Every place a summary may look in, for one build."""

    def __init__(self, read: Iterable[Mapping[str, Any]] = (), rows: Callable[[str], list[dict[str, Any]]] = lambda _: [], answered_on: str | None = None,
                 audits_read_on: str | None = None) -> None:
        self.read = {r["key"]: r for r in read}
        self.rows, self.answered_on, self.audits_read_on = rows, answered_on, audits_read_on

    def _one(self, place: Mapping[str, Any], url: str, code: str) -> tuple[list[str] | None, str | None, str | None, str | None]:
        """(the words, the day they were read, why there are none, the id of the audit row they were found in when the page did not answer)."""
        if outside(place):
            row = self.read.get(key(url, place))
            if row and row["words"]:
                return row["words"], row["read_on"], None, None
            why = row["why"] if row else NOT_READ
            if why == NOT_READ and (audit := self.from_audit(place, url)):
                return audit[0], self.audits_read_on, None, audit[1]
            return None, None, why, None
        if "answers" in place:
            asked = {m["id"]: m["asked"] for m in self.rows("kommune_outlook_measure")}
            said = {r["measure_id"]: r["text"] for r in self.rows("kommune_outlook_figure") if r["region_code"] == code and r["measure_id"] in place["answers"]}
            if not asked:
                return None, None, NOT_READ, None
            words = [f"{one_line(asked.get(m))} {said[m]}" for m in place["answers"] if said.get(m)]
            return (words, self.answered_on, None, None) if len(words) == len(place["answers"]) else (None, None, NOT_FOUND, None)
        if "consultation" in place:
            rows = self.rows("ministry_consultation")
            row = next((r for r in rows if r["id"] == place["consultation"] and r.get("deadline")), None)
            return ([f"{one_line(row['title'])} Frist: {row['deadline']}"], row.get("list_saved"), None, None) if row else (None, None, NOT_FOUND if rows else NOT_READ, None)
        sections = self.rows("section")
        section = next((s for s in sections if s["id"] == place["section_id"]), None)
        words = words_at(place, [section["text"]]) if section else None
        return (words, None, None, None) if words else (None, None, NOT_FOUND if sections else NOT_READ, None)

    def from_audit(self, place: Mapping[str, Any], url: str) -> tuple[list[str], str] | None:
        """The words of a place on a recommendation's page, found in the audit row of the same recommendation, and the row's id (issue #1499).
        None when no row has that page, when the place looks for rows of a table, or when a fragment fits no sentence there or more than one."""
        if place.get("rows") or not place.get("words"):
            return None
        at = _page(place.get("url", url))
        audit = next((a for a in self.rows(AUDITS) if a.get("recommendation_url") and _page(a["recommendation_url"]) == at), None)
        words = words_at(place, audit_text(audit)) if audit else None
        return (words, audit["id"]) if audit and words else None

    def unmatched(self, fact: Mapping[str, Any], url: str, new: bool = True) -> list[str]:
        """A line for each page or file outside that was read and has no place for a fragment of the fact: the fragment and the address (issue #1287).
        With ``new`` only the places that have never fitted (a typo, or a row just written); without, those that fitted before and not now, or
        where no earlier run tells. A source that did not answer is in neither."""
        out = []
        for place in filter(outside, fact.get("find", [])):
            row = self.read.get(key(url, place))
            if row and not row["words"] and row["why"] == NOT_FOUND and (row.get("new") is True) == new:
                missing = row.get("missing") or [*place.get("words", []), *place.get("rows", [])]
                out += [f"«{k}» fits no place, or more than one, in {row['url'] or place.get('url', url)}" for k in missing]
        return out

    def moved_law(self, fact: Mapping[str, Any]) -> bool:
        """True when a law the fact rests on is gone or no longer in the state the fact says: then the sentence itself may be wrong."""
        for place in (p for p in fact.get("find", []) if "section_id" in p and self.rows("section")):
            section = next((s for s in self.rows("section") if s["id"] == place["section_id"]), None)
            if section is None or place["in_force_state"] != ANY_STATE and next(d for d in self.rows("document") if d["id"] == section["document_id"]).get("in_force_state") != place["in_force_state"]:
                return True
        return False

    def of(self, fact: Mapping[str, Any], url: str, code: str, source: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """``passages``, ``no_proof``, ``also`` (the other places the words stand), ``places`` (the same words, each source's by itself) and, when it is
        known, ``read_on`` for a fact with ``find``. All its places, or no proof. ``source`` is the publisher and the title the fact itself names."""
        found = [self._one(place, url, code) for place in fact["find"]]
        why = next((w for _, _, w, _ in found if w), None)
        if why:
            return {"passages": [], "no_proof": why, "also": [], "places": [], "audit": []}
        named = {"publisher": (source or {}).get("publisher"), "title": (source or {}).get("title"), "url": url}
        said_read = fact.get("read_on", (source or {}).get("read_on"))   # the day the draft gives, for a place that has none of its own
        passages, also, places, own = [], [], [], None
        for place, (words, day, _, _) in zip(fact["find"], found, strict=True):
            passages += words
            if "section_id" in place:
                law = self._law(place)
                also.append({k: law[k] for k in ("title", "url")})
                places.append({"from": FROM_LAW, "publisher": None, **law, "read_on": None, "words": words, "also": []})
                if place["in_force_state"] == "not_in_force":
                    passages.append(f"I kraft fra: {law['in_force']['raw']}")
            elif "consultation" in place:
                places.append({"from": FROM_CONSULTATION, **self._consultation(place, named), "read_on": day or said_read, "words": words, "also": [], "in_force": None})
            else:   # the pages, files and answers the fact's own source and the places beside it give
                if own is None:
                    places.append(own := {"from": FROM_SOURCE, **named, "read_on": day, "words": [], "also": [], "in_force": None})
                own["words"] += words
                own["read_on"] = min((d for d in (own["read_on"], day) if d), default=None)
                if "url" in place:
                    also.append(other := {"title": place["title"], "url": place["url"]})
                    own["also"].append(other)
        if own:
            own["read_on"] = own["read_on"] or said_read
        days = [d for _, d, _, _ in found if d]
        audits = list(dict.fromkeys(a for _, _, _, a in found if a))
        return {"passages": passages, "no_proof": None, "also": also, "places": places, "audit": audits, **({"read_on": min(days)} if days else {})}

    def _consultation(self, place: Mapping[str, Any], named: Mapping[str, Any]) -> dict[str, Any]:
        """The name and address of a consultation: the fact's own where the fact names the same page, else as the ministries' list has them."""
        row = next(r for r in self.rows("ministry_consultation") if r["id"] == place["consultation"])
        same = not row.get("url") or row["url"].rstrip("/") == str(named["url"]).rstrip("/")
        return dict(named) if same else {"publisher": "regjeringen.no", "title": one_line(row["title"]), "url": row["url"]}

    def _law(self, place: Mapping[str, Any]) -> dict[str, Any]:
        """A section by the law's name, date and number, since a new law often has the short name of the one it replaces, and what is known of when it applies."""
        section = next(s for s in self.rows("section") if s["id"] == place["section_id"])
        law = next(d for d in self.rows("document") if d["id"] == section["document_id"])
        decree = next((d for d in self.rows("in_force_decree") if d["document_id"] == law["id"]), None)
        return {"title": f"{act_name(law)} § {section['number']}", "url": section.get("lovdata_url") or law["eli"],
                "in_force": {"state": law.get("in_force_state"), "next": law.get("in_force_next"), "raw": law.get("date_in_force_raw"), "decree": decree and {k: decree[k] for k in ("state", "date", "in_part")}}}


def act_name(law: Mapping[str, Any]) -> str:
    """«Forvaltningsloven, lov 20.6.2025 nr. 81»: the short name with the date and number in the id, or the name alone when the id has none."""
    name, dated = law.get("short_title") or law["title"], _ACT_ID.match(law["id"])
    if not dated:
        return str(name)
    kind, year, month, day, number = dated.groups()
    return f"{name}, {'lov' if kind == 'law' else 'forskrift'} {int(day)}.{int(month)}.{year}" + (f" nr. {int(number)}" if int(number) else "")
