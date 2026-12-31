"""The parts of ``data.json`` about laws, regulations, services, the EU and Stortinget, each made from the export's own files."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import date
from typing import Any

from .common import DAY_ZERO, GUIDANCE, KINDS, LAW, REGULATION, Source, day, key
from .texts import Documents

FIRST_CHANGE = "2006-12-29"  # changes are shown for twenty years
STACK_FROM = 2013
STACK_DAY_ZERO = date(2001, 1, 1)  # law_stack.json counts days from here
CELEX = re.compile(r"3(\d{4})([a-z*])(\d+)\*?")
LANGUAGE_ONLY = re.compile(r"\bcorrect\w*\b.*\blanguage versions?\b of", re.IGNORECASE)  # an act that only corrects a translation changes no rule
NOTE, ADOPTED = 1, 3  # places in ``api.SINCE_READ``: the day from the act's bracket in a note, or the day the act was adopted
SHELF = {LAW: "NL", REGULATION: "SF"}  # where at Lovdata most laws and regulations stand; another shelf is written on the row


def short_ministries(source: Source) -> list[str]:
    return [name.replace("departementet", "").replace("Statsministerens kontor", "Statsministeren").strip() for name in source.pyramid["ministries"]]


def documents(source: Source, texts: Documents) -> list[list[Any]]:
    """``[name, kind, ministry, day last changed, id, address or shelf]``. The last is there only when there is something to say."""
    out = []
    for node in source.nodes:
        kind = KINDS[node["t"]]
        row = [node["name"], kind, (node["m"] or [-1])[0], day(node["changed"]) if node.get("changed") else None, node["id"].split(":", 1)[1] if kind <= REGULATION else node["id"]]
        if kind <= REGULATION:
            shelf = texts.texts[key(node["id"])]["d"].split("/")[0]
            if shelf != SHELF[kind]:
                row.append(shelf)
        elif node.get("url"):
            row.append(node["url"])
        out.append(row)
    return out


def not_in_force(source: Source) -> list[int]:
    """The laws and regulations that are passed and have not begun to apply, by Lovdata's own field in the pack (``in_force_state``). The page counts them apart
    from those that apply and marks their rows (issue #1308)."""
    return [i for i, node in enumerate(source.nodes) if KINDS[node["t"]] <= REGULATION and node.get("in_force_state") == "not_in_force"]


def acting_on_others(source: Source) -> list[int]:
    """The laws whose names say they only change, repeal or start other laws, by the rule the stack of laws leaves them out by (``steps/lawstack.py``)."""
    from ..steps.lawstack import acts_on_others  # here, since the build's steps import this package through ``privacy``

    return [i for i, node in enumerate(source.nodes) if node["t"] == "law" and acts_on_others(node["name"])]


def changes(source: Source, texts: Documents) -> list[list[Any]]:
    """``[day, document, act, where the act came from, how the day was read]``. From 2014 as the build counts them. Before that only the notes under
    the sections are read, as ``law_change_since_2014`` reads them (issue #1304): an act whose notes say that its day is not decided has changed nothing
    and is left out; the day is the act's own day in force from its bracket in a note (``note``), and only where no note gives one the day it was
    adopted (``adopted``). The last field is a place in ``SINCE_READ``."""
    from ..steps.pastyear import days_of, waits  # here, since the build's steps import this package through ``privacy``

    twin = source.read("twin_time.json")
    later = [[day(on), source.number[twin["documents"][document]], "" if act is None else twin["acts"][act], came_from, read_from]
             for on, document, act, came_from, read_from in twin["changes"] if twin["documents"][document] in source.number]
    first, earlier = day(FIRST_CHANGE), []
    for document_id, number in source.rules.items():
        text = texts.texts[key(document_id)]
        for act in text["h"]:
            if not (act[0] and re.fullmatch(r"\d{4}-\d\d-\d\d", act[0]) and first <= day(act[0]) < 0):
                continue
            act_id = "law:" + act[1][4:] if act[1].startswith("lov/") else act[1].replace("/", ":", 1)  # as the rows from 2014 name it
            notes = [note for place in act[3] for note in text["s"][place][6]]
            if waits(act_id, notes):
                continue
            came_from = 0 if act[1].startswith("lov/") else 1
            if said := days_of(act_id, notes):
                earlier += [[day(on), number, act_id, came_from, NOTE] for on in sorted(said) if first <= day(on) < 0]
            else:
                earlier.append([day(act[0]), number, act_id, came_from, ADOPTED])
    return sorted(earlier) + [row for row in later if row[0] >= 0]


def coming(source: Source) -> list[list[Any]]:
    """``[day, document, act, kinds of change, date, title of the act, parts, timings]``. The title of the amending act is its own title in Lovdata's packs, "" when
    the act is not in this build's packs or no act is named (``act_title`` is null then, ``steps/comingchanges.py``; issue #1365). ``parts`` is ``[part, title of the section, kinds of change]`` for each part the act changes, in the document's order and once each, as Lovdata names
    them ("§ 7-5 a", a chapter's heading, "Tittelen"); the title is null when the part is no section or the section has no title of its own. A header that
    only says when the document begins or ends names no part, and the list is then empty: no part is guessed.
    ``timings`` is what Lovdata says of the day: ``in_force``, or ``effect`` for a change that is in force already and counts for what happens from that day."""
    return [[day(row["date"]) if row["date"] else None, source.number[row["document_id"]], row["act_id"] or "", sorted({part["change"] for part in row["parts"]}), row["date"],
             row.get("act_title") or "", _parts(row["parts"]), sorted({part["timing"] for part in row["parts"] if part.get("timing")})]
            for row in source.read("coming_changes.json")["rows"] if row["document_id"] in source.number]


def _parts(parts: list[dict[str, Any]]) -> list[list[Any]]:
    """``[part, title, kinds]`` once each, in the document's order. ``kinds`` are the part's own kinds of change, sorted, so the page can count what
    changes, what is new and what is repealed (issue #1304)."""
    out: dict[str, list[Any]] = {}
    for part in parts:
        name = (part.get("part") or "").strip()
        if not name:
            continue
        if name not in out:
            title = part.get("section_title") if part.get("stands_under") == "section" else None
            out[name] = [name, title if title and title.strip() != name else None, []]
        if part["change"] not in out[name][2]:
            out[name][2] = sorted([*out[name][2], part["change"]])
    return list(out.values())


def services(source: Source) -> list[list[Any]]:
    out = []
    for service in source.service_types:
        basis = dict.fromkeys(source.number[b["document_id"]] for b in service["legal_basis"] if b["document_id"] in source.number)
        out.append([service["label"], service["field"] or "Uten område", service["level"], list(basis), service["id"].split(":")[1], service["result"] or "", service["recipients"] or ""])
    return out


def stack(source: Source) -> list[list[Any]]:
    """For each law the characters and the sections it had at the end of every year. None: the law was not there. -1: it was, and its text is not in the data."""
    last = source.last_day
    ends = [min(date(year, 12, 31), last) for year in range(STACK_FROM, last.year + 1)]
    out = []
    for law_id, title, begins, stops, sections, *_ in source.read("law_stack.json")["laws"]:
        lengths: list[int | None] = []
        counts: list[int] = []
        for end in ends:
            at = (end - STACK_DAY_ZERO).days
            length: int | None = None
            count = 0
            if begins <= at and (stops is None or stops > at):
                length = 0 if sections else -1
                for _, gone, *steps in sections or ():
                    if gone is None or gone > at:
                        now = next((n for on, n in reversed(list(zip(steps[::2], steps[1::2]))) if on <= at), 0)
                        if now:
                            length, count = length + now, count + 1
            lengths.append(length)
            counts.append(count)
        if any(length is not None for length in lengths):
            out.append([source.number.get(law_id, -1), title, lengths, counts])
    return out


def eu_waiting(source: Source) -> dict[str, Any]:
    """The new EU acts no Norwegian rule names, but for those that only correct the words of one or more languages (issue #1307).
    The sixth field is 1 when a decision of the EEA Joint Committee names the act, and 0 when none we have found does. A seventh, ``[words, mark]``, is there when the act has a
    Norwegian working title an AI model translated (issue #1366): the page shows it beside the official title, with the mark, and finds the act by it."""
    acts = [act for act in (source.read("eu_changes.json")["acts"] if source.has("eu_changes.json") else []) if not LANGUAGE_ONLY.search(act["subject"] or "")]
    return {"eu": [[act["designation"], act["subject"], day(act["adopted"]), act["url"], [source.number[i] for i in act["documents"] if i in source.number], int(bool(act["decisions"]))]
                   + ([[no["text"], no["mark"]]] if (no := act.get("norwegian_title")) else []) for act in acts],
            "euj": sum(1 for act in acts if act["decisions"])}


def _eu_acts(source: Source) -> list[tuple[int, str, str, set[int]]]:
    """``(year, kind, number, documents)`` for the acts that Norwegian rules refer to, by the number the act itself has."""
    ids = [row[0] for row in source.read("documents.json")]
    return [(int(m[1]), m[2], str(int(m[3])), {source.rules[ids[row[0]]] for row in rows if ids[row[0]] in source.rules})
            for name, rows in source.read("eu_acts.json").items() if (m := CELEX.fullmatch(name))]


def eu_by_year(source: Source) -> dict[int, int]:
    """How many EU acts of each year Norwegian rules refer to. A reference does not prove that the act is carried out."""
    seen: dict[tuple[int, str], set[str]] = defaultdict(set)
    for year, kind, number, _ in _eu_acts(source):
        if 1957 < year <= source.last_day.year:
            seen[year, number].add(kind)
    out: Counter[int] = Counter()
    for (year, _), kinds in seen.items():
        out[year] += max(1, len(kinds - {"*"}))  # a star is an act whose kind the reference does not say
    return dict(sorted(out.items()))


def eu_flow(source: Source) -> dict[int, list[tuple[int, int]]]:
    """For each year from 2005, the rules that refer to acts of that year and to how many."""
    out: dict[int, Counter[int]] = defaultdict(Counter)
    for year, _, _, named in _eu_acts(source):
        if 2005 <= year <= source.last_day.year:
            out[year].update(named)
    return {year: sorted(count.items()) for year, count in sorted(out.items())}


def bills(source: Source) -> list[list[Any]]:
    rows = source.read("pending_bills.json")["bills"] if source.has("pending_bills.json") else []
    return [[b["title"], b["documents"][0]["url"] if b["documents"] else None, [source.number[law["document_id"]] for law in b["laws"] or [] if law["document_id"] in source.number]] for b in rows]


def circulars(source: Source) -> list[int]:
    """The guidance that is a circular by its publisher's own type or name."""
    return [i for i, node in enumerate(source.nodes) if KINDS[node["t"]] == GUIDANCE and "undskriv" in (node.get("kind") or "") + node["name"]]


def words(source: Source, texts: Documents) -> list[int]:
    return [texts.words[key(node["id"])] if KINDS[node["t"]] <= REGULATION else 0 for node in source.nodes]


def notes(source: Source, texts: Documents) -> list[tuple[int, int]]:
    """The laws and regulations the authorities have written about, each with about how many characters."""
    return [(i, n) for i, node in enumerate(source.nodes) if KINDS[node["t"]] <= REGULATION and (n := texts.notes.get(key(node["id"])))]


def parts(source: Source, texts: Documents) -> dict[str, Any]:
    assert DAY_ZERO.year == 2014  # the page's own first day
    return {"dep": short_ministries(source), "docs": documents(source, texts), "links": source.pyramid["links"], "changes": changes(source, texts), "coming": coming(source), "nif": not_in_force(source), "chg": acting_on_others(source),
            "services": services(source), "stack": stack(source), **eu_waiting(source), "euin": eu_by_year(source), "bills": bills(source), "rund": circulars(source), "wc": words(source, texts), "nc": notes(source, texts)}
