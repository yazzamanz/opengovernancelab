"""Figures and quotes a ministry's issue may show beside the five signs, each from a named source (``core/publish/sources/issue_facts.jsonl``).

Some issues are a choice between plans, and the reader needs the prices, the law and what speaks against each. A language model picked these rows from public
documents. A row says where the source's own words stand (``find``, as in ``ogl_publish.factwords``) with address, publisher and, for a PDF, the page, and the build looks them up, also in the law. It may hold a figure
(``value``, ``unit``), and then the digits of the figure must stand in the words; a figure from a table of SSB names the ``table`` and the address the cell is read at (``data_url``) and has no words, and
one that is the sum of several cells has them in ``cells`` (code, name and figure of each). A row with ``reckon`` holds no figure:
the build works it out here from rows that have one, so that no sum is typed in. A row whose source refuses programs says so (``no_proof``), and is shown without the words: ``retold`` is what AI read there, in AI's own words, with the model, the day and
``review_status`` on the row itself, and the page marks it. The program that reads the pages asks nothing of regjeringen.no: there, and only there, the words may be typed in (``quote``, with ``typed_in: not_asked``), and the page says so.
Every row says where its words stand or why it has none, whichever page uses it (``proof_faults``, issues #1103 and #1121); a row without stops the build.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from . import factwords, ssbexact
from .kommunebrief import marking_faults

OPERATIONS = {"minus": 2, "each": 1, "indexed": 3, "how_many": 2, "exchanged": 2, "per": 2, "rate": 2}   # and how many rows each takes: a - b; a by a number; a at the prices of b and not of c; how many b for one a; a in another money at the rate b; what one b costs when they cost a in all; what one b is in a, when both are given for one euro
NUMBER_WORDS = {2: "to|two", 3: "tre|three", 4: "fire|four", 5: "fem|five", 6: "seks|six", 7: "sju|syv|seven", 8: "åtte|eight", 9: "ni|nine", 10: "ti|ten", 11: "elleve|eleven", 12: "tolv|twelve"}
SCALE = {"kroner": 1, "millioner kroner": 10**6, "milliarder kroner": 10**9}   # units that can be told in each other
COUNTED = {"årsverk": 1, "tusen årsverk": 1000}   # units a sum of money can be shared out over
NOT_ASKED, NEVER_ASKED = "not_asked", "https://www.regjeringen.no/"   # scripts/kommune_briefs/asking.py asks nothing of this site
WHY_TYPED_IN = "scripts/fact_words.py asks nothing of regjeringen.no (scripts/kommune_briefs/asking.py), so these words cannot be looked up with find and stay typed in"   # issue #1287
NAMED = 4   # how many cells of a sum the page names; the rest are told together


def told(value: float, decimals: int = 1) -> str:
    """A figure as it is written in Norwegian: one decimal at most unless the row says more, none from ten thousand, and a space between thousands."""
    words = f"{value:,.{0 if value >= 10_000 else decimals}f}".replace(",", " ").replace(".", ",")
    return words.rstrip("0").rstrip(",") if "," in words else words


def row_faults(row: Mapping[str, Any]) -> list[str]:
    """What is wrong with one row of the file by itself."""
    if "reckon" in row:
        how = row["reckon"]
        out = [] if OPERATIONS.get(how["op"]) == len(how["of"]) and ("by" in how) == (how["op"] == "each") else ["unknown_operation"]
        return out + ([] if "value" not in row and "quote" not in row else ["a_sum_typed_in"])
    looked_up = "find" in row or "no_proof" in row
    out = [fault for fault in factwords.faults(row)] if looked_up else []
    out += ["lacks_retold"] if row.get("no_proof") and "value" not in row and not row.get("retold") else []   # what AI read there, told in AI's words and marked so
    out += [f"retold_{fault}" for fault in marking_faults(row)] if row.get("retold") else []   # AI's text in a source file carries its own mark (AGENTS.md, rule 4)
    out += ["typed_in_without_need"] if "typed_in" in row and not (row["typed_in"] == NOT_ASKED and row.get("quote") and str(row.get("url")).startswith(NEVER_ASKED)) else []
    out += ["words_typed_in"] if "quote" in row and "typed_in" not in row else []   # only where the program asks nothing (issue #1121)
    out += [] if looked_up or "typed_in" in row else proof_faults(row)
    out += [f"lacks_{part}" for part in (*(("data_url",) if "table" in row else ()), "publisher", "title", "read_on") if not row.get(part)]
    if not str(row.get("url", "")).startswith("https://"):
        out.append("lacks_address")
    if "value" in row and "table" not in row and (not row.get("unit") or not looked_up and not _told_in(row["value"], row.get("quote") or "")):
        out.append("figure_not_in_quote")
    if "cells" in row and ("table" not in row or not row["cells"] or sum(c["value"] for c in row["cells"]) != row.get("value")):
        out.append("cells_do_not_add_up")
    return out


def _told_in(value: float, words: str) -> bool:
    return re.sub(r"\D", "", f"{value:.10g}") in re.sub(r"[\s.,]", "", words) or _stands(value, words)


def proof_faults(row: Mapping[str, Any]) -> list[str]:
    """What stops a row from being shown: it neither says where its words stand, nor is a figure with an exact address at SSB or a sum of cells there, nor is worked out here, nor says why it has no proof, or why the words are typed in."""
    if "reckon" in row or "find" in row or "no_proof" in row or row.get("typed_in") == NOT_ASKED:
        return []
    return [] if _exact(row) or _cells(row) else ["fact_without_proof"]


def _cells(row: Mapping[str, Any]) -> bool:
    """A sum of cells of one table at SSB, each named with its figure, and the address they are read at: the build adds them up."""
    return "table" in row and bool(row.get("cells")) and str(row.get("data_url", "")).startswith("https://data.ssb.no/")


def _exact(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The address of exactly the figure at SSB, when the row is one cell there."""
    year = re.search(r"valueCodes(?:%5B|\[)Tid(?:%5D|\])=([^&]+)", str(row.get("data_url", "")))
    part = ssbexact.as_asked(row["data_url"], row["what"], year[1].split(","), row["value"]) if "table" in row and "cells" not in row and year and row["data_url"].startswith("https://data.ssb.no/") else None
    return [part] if part else []


def _stands(number: float, quote: str) -> bool:
    return re.search(rf"(?<![\d,]){number}(?![\d,])", quote) is not None or (number in NUMBER_WORDS and re.search(rf"\b(?:{NUMBER_WORDS[number]})\b", quote.lower()) is not None)


def _in(id_: str, value: float, unit: str, wanted: str) -> float:
    """The value told in another unit of the same kind."""
    if unit == wanted:
        return value
    if unit not in SCALE or wanted not in SCALE:
        raise ValueError(f"{id_}: {unit} cannot be told in {wanted}")
    return value * SCALE[unit] / SCALE[wanted]


class Facts:
    """The rows by id. ``words`` finds the source's words for the rows that say where they stand; without it they are shown with no proof."""

    def __init__(self, rows: Iterable[Mapping[str, Any]], words: factwords.Words | None = None) -> None:
        self.rows, self.words = {r["id"]: r for r in rows}, words or factwords.Words()
        self._seen: dict[str, dict[str, Any]] = {}

    def seen(self, id_: str) -> dict[str, Any]:
        """What the reader can check a row with: ``proof``, ``passages``, ``no_proof``, ``also``, ``exact`` and ``read_on``, as in the facts of a summary."""
        if id_ not in self._seen:
            row = self.rows[id_]
            found = {"passages": [row["quote"]] if row.get("quote") else [], "no_proof": row.get("no_proof"), "also": []}
            if "find" in row:
                found = self.words.of(row, factwords.asked_at(row), "")
                found["also"] = [p for p in found["also"] if p["url"] != row["url"]]   # a section is its own source here
                del found["places"]   # a row here has one source, which it names itself
            exact = _exact(row)
            proof = "worked_out" if "reckon" in row or "cells" in row else "words" if found["passages"] else "ssb" if exact else None
            self._seen[id_] = {"proof": proof, "exact": exact, "read_on": row.get("read_on") if row.get("quote") else None, **found}
        return self._seen[id_]

    def value(self, id_: str) -> tuple[float, str]:
        """A figure and its unit, worked out where the row says how."""
        row = self.rows[id_]
        if "reckon" not in row:
            return row["value"], row["unit"]
        how = row["reckon"]
        parts = [self.value(i) for i in how["of"]]
        (result, unit), units = parts[0], [u for _, u in parts]
        if how["op"] == "each":
            result = result / how["by"]
        elif how["op"] == "exchanged":
            result, unit = result * parts[1][0], f"{units[0].rpartition(' ')[0]} {units[1]}".strip()   # milliarder pund become milliarder kroner
        elif how["op"] == "rate":
            return result / parts[1][0], row["unit"]
        elif how["op"] == "how_many":
            many = _in(id_, result, units[0], units[1]) / parts[1][0]
            return round(many / how["round_to"]) * how["round_to"] if "round_to" in how else many, row["unit"]
        elif how["op"] == "per":
            if units[0] not in SCALE or units[1] not in COUNTED or row["unit"] != "kroner per årsverk":
                raise ValueError(f"{id_}: {units[0]} cannot be shared out over {units[1]}")
            return result * SCALE[units[0]] / (parts[1][0] * COUNTED[units[1]]), row["unit"]
        elif units[-1] != units[-2]:
            raise ValueError(f"{id_}: {units[-2]} and {units[-1]} cannot be reckoned together")
        elif how["op"] == "minus":
            result -= parts[1][0]
        else:
            result *= parts[1][0] / parts[2][0]
        return _in(id_, result, unit, row["unit"]), row["unit"]

    def faults(self, ids: Iterable[str]) -> list[str]:
        """Why these rows cannot be shown together (none when they can). What a sum rests on must be shown with it."""
        ids, out = list(ids), []
        for i in ids:
            row = self.rows.get(i)
            if row is None:
                out.append(f"unknown_fact: {i}")
                continue
            out += [f"{fault}: {i}" for fault in row_faults(row)]
            if "find" in row and not factwords.faults(row):
                seen = self.seen(i)
                if self.words.moved_law(row):
                    out.append(f"law_in_another_state: {i}")
                elif seen["no_proof"] == factwords.NOT_FOUND and any("section_id" in p for p in row["find"]):
                    out.append(f"words_not_in_law: {i}")
                if "value" in row and seen["passages"] and not _told_in(row["value"], " ".join(seen["passages"])):
                    out.append(f"figure_not_in_words: {i}")
            if how := row.get("reckon"):
                rests_on = [*how["of"], *([how["by_in"]] if "by" in how else [])]
                out += [f"sum_without_what_it_rests_on: {i}" for part in rests_on if part not in ids]
                if "by" in how and how["by_in"] in self.rows and (said := self.seen(how["by_in"])["passages"]) and not _stands(how["by"], " ".join(said)):
                    out.append(f"number_not_in_source: {i}")
        return out

    def shown(self, id_: str) -> dict[str, Any]:
        """One row as the page gets it. ``figure`` is in words, and ``how`` says how a sum was made (null when the figure is the source's own)."""
        row, how = self.rows[id_], self.rows[id_].get("reckon")

        def figure(i: str) -> str:
            value, unit = self.value(i)
            return ("rundt " if self.rows[i].get("reckon", {}).get("round_to") else "") + f"{told(value, self.rows[i].get('decimals', 0 if self.rows[i].get('reckon', {}).get('op') == 'how_many' else 1))} {unit}"
        def told_how() -> str | None:
            if not how:
                return None
            of = [figure(i) for i in how["of"]]
            return {"minus": "{0} minus {1}", "each": "{0} delt på " + str(how.get("by")), "indexed": "{0} ganget med prisveksten, {1} delt på {2}", "how_many": "{0} delt på {1}", "exchanged": "{0} ganget med {1}", "per": "{0} delt på {1}", "rate": "{0} delt på {1}"}[how["op"]].format(*of) + (f", rundet av til nærmeste {how['round_to']}" if "round_to" in how else "")
        said = {part: row.get(part) for part in ("typed_in", "note", "publisher", "title", "url", "page")}
        if cells := sorted(row.get("cells", ()), key=lambda c: -c["value"]):
            named, rest = cells[:NAMED], sum(c["value"] for c in cells[NAMED:])
            said["note"] = " ".join(filter(None, ["Vi har lagt sammen " + ", ".join(f"{c['name']} ({told(c['value'])})" for c in named) + (f" og andre grupper ({told(rest)})" if rest else "") + ".", said["note"]]))
        return {"id": id_, "what": row["what"], "figure": figure(id_) if how or "value" in row else None, "how": told_how(), "retold": {"text": row["retold"], **{k: row.get(k) for k in ("generated_by", "written_on", "review_status")}} if row.get("retold") else None, **said, **self.seen(id_)}
