"""Each version held against what Norsk Lovtidend announced, before the portal shows it (the steps of docs/lab/2026-12-26-lexifina-older-versions.md).

1. The new wording is held against the announcement of the act (``wording.found_in``): it stands there ``whole``, or the act's ``parts`` put into the
   wording before give it. Or it is ``read``: the program cannot settle it, and the change is in ``read_by_ai.json``, which means that an AI has read it
   against the act and found it right. The line has the checksum of the wording that was read, so another wording is not taken for it.
   Anything else is not found, and the section is held back. So is a section in ``not_shown``: an AI has read it and found a fault.
2. Lovdata's note under the section is held against the versions: an act in force that the note names and no version comes from is a
   change that is missing. ``read_by_ai.json`` says of each one either why it gave no new wording (``no_new_wording``), or that the version is missing
   (``gap``): the time from that day is then said to be a gap. An act that is not in the file holds the section back.
   The day a version begins must be one the note gives for that act, where it gives any (or the day of the act, when it says it is in force from a day
   before it was made, or the first day of the law).
3. An act can take effect before the day it is dated (issue #1142). Lexifina gives such a version the day of the act. Where the note gives an earlier
   day, and the act says so itself (``back_in_time``), the version begins on that day and ``dated`` keeps the day of the act. Where the act does not
   say so, the version keeps the day of the act, and nothing is said of an earlier one.

Whether the newest version is what the law says today is asked when the site is written (ogl_publish.earlierlaw), for only then is today's text there.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from lxml import html

from .history import number_key
from .wording import about, found_in, named_as, renumbered, rules, run, sentences, wording, words

READ = Path(__file__).parent / "read_by_ai.json"
REWRITTEN = 0.5  # less than half the words are the same: the number may have been given to another rule, and no difference between the two is shown
_BLOCKS = {"article", "li", "ul", "ol", "h2", "h3", "h4", "p", "section", "br", "tr"}
_MONTH_NAMES = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
_TAKES_EFFECT = re.compile(r"i kraft|til å gjelde", re.IGNORECASE)
_MONTHS = ("jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des")
_DATE = r"\d{1,2}\.? [a-z]+\.? \d{4}"
_ACT_IN_NOTE = re.compile(rf"({_DATE}) nr\. (\d+)\b\s*(\((?:[^()]|\([^()]*\))*\))?")


def checksum(text: str | None) -> str:
    return hashlib.sha256(run(text or "").encode("utf-8")).hexdigest()[:16]


def day_of(text: str) -> str:
    day, month, year = text.replace(".", " ").split()
    return f"{year}-{_MONTHS.index(month[:3]) + 1:02d}-{int(day):02d}"


def back_in_time(act: str, day: str, in_force: str | None, lines: list[str] | None) -> bool:
    """Whether the act says itself that it took effect on ``day``, which is before the day it is dated: Lovdata's field for the act gives that day
    and no other, and a sentence of the act says it comes into force then («Loven trer i kraft 1. januar 2024.»)."""
    if not day < act[:10] or (in_force or "").strip() != day:
        return False
    year, month, date = day.split("-")
    said = f"{int(date)}. {_MONTH_NAMES[int(month) - 1]} {year}"
    return any(_TAKES_EFFECT.search(line) and said in line for line in lines or ())


# --- the announcements --------------------------------------------------------------------------------------------------------

def _lines(markup: bytes) -> list[str]:
    root = html.document_fromstring(markup, parser=html.HTMLParser(encoding="utf-8"))
    main = root.find(".//main")

    def text(element: Any) -> str:
        out = element.text or ""
        for child in element:
            if not isinstance(child.tag, str):
                out += child.tail or ""
                continue
            line = "\n" if child.tag in _BLOCKS or (child.get("class") or "").startswith(("future", "legalArticleHeader")) else ""
            mark = (child.get("data-name") or "") + " " if child.tag == "li" else ""  # Lovdata keeps the letter of a point in an attribute
            out += line + mark + text(child) + line + (child.tail or "")
        return out

    return [" ".join(line.split()) for line in text(root if main is None else main).split("\n") if line.strip()]


def file_name(act: str) -> str:
    year, month, day, number = act.split("-")
    return f"nl-{year}{month}{day}-{int(number):03d}.xml"


# --- Lovdata's note under each section -----------------------------------------------------------------------------------------

def notes_of(root: Any) -> dict[str, list[tuple[str, str | None, str]]]:
    """For each section of one law: the acts the note names as changing it, with the day it took effect (None when the note gives none) and the words in brackets."""
    found: dict[str, list[tuple[str, str | None, str]]] = {}
    for article in root.iter("article"):
        if "legalArticle" not in (article.get("class") or "").split():
            continue
        note = " ".join(" ".join(c.text_content().split()) for c in article if "changesToParent" in (c.get("class") or ""))
        acts = []
        for m in _ACT_IN_NOTE.finditer(note):
            if note[:m.start()].count("(") > note[:m.start()].count(")"):
                continue  # the decree that set the act in force
            said = m[3] or ""
            day = re.search(rf"(?:i kraft|ikr\.) ({_DATE})", said)
            acts.append((f"{day_of(m[1])}-{m[2]}", day_of(day[1]) if day else None, said))
        found.setdefault(number_key(article.get("data-name") or ""), []).extend(acts)
    return found


def notes(pack: Path, laws: Iterable[str]) -> dict[str, dict[str, list[tuple[str, str | None, str]]]]:
    """``notes_of`` for each of these laws."""
    wanted, found = {file_name(law.split(":")[1]): law for law in laws}, {}
    with tarfile.open(pack, "r|*") as archive:
        for member in archive:
            law = wanted.get(member.name.rsplit("/", 1)[-1])
            if not law or not member.isfile():
                continue
            root = html.document_fromstring(archive.extractfile(member).read(), parser=html.HTMLParser(encoding="utf-8"))  # type: ignore[union-attr]
            found[law] = notes_of(root)
    missing = set(laws) - set(found)
    if missing:
        raise ValueError(f"the pack of laws in force does not have {sorted(missing)}")
    return found


# --- the whole check --------------------------------------------------------------------------------------------------------------

def read_lines(path: Path = READ) -> dict[str, Any]:
    return json.loads(path.read_text("utf-8"))


def check(rows: list[dict[str, Any]], acts: Mapping[str, list[str]], named: Mapping[str, Mapping[str, list[tuple[str, str | None, str]]]],
          by_ai: Mapping[str, Any], as_of: str, in_force: Mapping[str, str] | None = None) -> dict[str, Any]:
    """``laws``: for each law ``since`` and ``sections``; ``held_back`` with the reason; and the counts. ``in_force`` is Lovdata's field «I kraft fra» of each act."""
    read = {(r["law"], number_key(r["number"]), r["day"], r["act"]): r for r in by_ai["versions"]}
    silent = {(r["law"], number_key(r["number"]), r["act"]): r for r in by_ai["no_new_wording"]}
    gaps = {(r["law"], number_key(r["number"]), r["act"]): r for r in by_ai["gaps"]}
    of: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    before: dict[tuple[str, str], dict[str, Any]] = {}
    had: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    held: list[dict[str, Any]] = [{"law": r["law"], "number": r["number"], "why": "ai_found_a_fault"} for r in by_ai["not_shown"]]
    first: dict[str, str] = {}
    for row in rows:
        first[row["law"]] = min(first.get(row["law"], row["day"]), row["day"])
    tally: Counter[str] = Counter()
    for row in rows:
        place = (row["law"], row["file"])
        key = number_key(row["number"])
        found = found_in(row, before.get(place), acts.get(row["act"]), had[row["law"]])
        before[place] = row
        had[row["law"]][key].add(wording(row))
        if found is None:
            line = read.get((row["law"], key, row["day"], row["act"]))
            found = "read" if line and line["checksum"] == checksum(row["text"]) else "not_found"
        tally[found] += 1
        if found == "not_found":
            held.append({"law": row["law"], "number": row["number"], "why": "wording_not_found", "act": row["act"], "day": row["day"]})
        of[row["law"]][key].append({**row, "found": found})
    laws: dict[str, Any] = {}
    for law, sections in of.items():
        out = {}
        for key, versions in sections.items():
            have, missing, formerly, same_wording = {v["act"] for v in versions}, [], [], []
            for v, earlier in zip(versions, [None, *versions[:-1]]):
                days = {day for act, day, _ in named[law].get(key, []) if act == v["act"]}
                day = next(iter(days)) if len(days) == 1 else None
                if v["day"] == v["act"][:10] and day and (not earlier or earlier["day"] < day) and back_in_time(v["act"], day, (in_force or {}).get(v["act"]), acts.get(v["act"])):
                    v["day"], v["dated"] = day, v["day"]
            ruled = {}  # the day and the number the section had before, for each time an act gave it this one
            for v in versions:
                for old in renumbered(about(acts.get(v["act"]) or [], law), v["number"]):
                    ruled[old] = v["day"]
            for v in versions:
                days = [day for act, day, _ in named[law].get(key, []) if act == v["act"]]
                if days and None not in days and v["day"] not in (*days, v["act"][:10], first[law]) and v["found"] != "read":
                    held.append({"law": law, "number": v["number"], "why": "another_day_in_the_note", "act": v["act"], "day": v["day"]})
            for act, day, said in named[law].get(key, []):
                if (day or "") <= as_of:
                    formerly += [{"number": n, "day": day} for n in re.findall(r"tidligere § ([\d-]+(?: ?[a-zæøå](?![a-zæøå]))?)", said)]
                if act in have or "Kongen bestemmer" in said or (day or act[:10]) > as_of:
                    continue
                if (day or act[:10]) < first[law]:
                    continue  # it changed the law before any of it was in force
                if any(v["day"] == day and v["act"] > act and named_as(f"law:{act}").search("\n".join(acts.get(v["act"]) or [])) for v in versions):
                    continue  # a later act changed it before it took effect, and that wording is here
                later = re.search(rf"endret ved lov ({_DATE}) nr\. (\d+)", said)
                if later and f"{day_of(later[1])}-{later[2]}" in have:
                    continue  # the change was itself changed before it took effect, and that wording is here
                if any((day or act[:10]) < moved and act in {v["act"] for v in sections.get(old, ())} for old, moved in ruled.items()):
                    continue  # it changed the section while it had its former number, and the version stands there
                same_day = [v for v in versions if v["day"] <= (day or act[:10])] or versions[:1]
                orders = rules(about(acts.get(act) or [], law), versions[-1]["number"])
                new = [x for rule in orders for x in sentences("\n".join(rule.gives))]
                if new and all(rule.gives for rule in orders) and all(x in run(f"§ {same_day[-1]['number']} {same_day[-1]['title']}\n{same_day[-1]['text']}") for x in new):
                    continue  # the words it gives were there already
                gap = gaps.get((law, key, act))
                if gap and run(gap["quote"]) in run("\n".join(acts.get(act) or [])):  # the page quotes the act, so the words must be the act's own
                    missing.append({k: gap[k] for k in ("day", "act", "quote")})
                elif (law, key, act) in silent:
                    same_wording.append(act)
                else:
                    held.append({"law": law, "number": versions[-1]["number"], "why": "act_without_a_version", "act": act, "day": day})
            by_day: dict[str, dict[str, Any]] = {}
            for v in versions:  # two acts on one day: only the last wording was the law, and both made it
                same = by_day.get(v["day"])
                if same and same["text"] is None:
                    same = None  # taken out and put in again the same day: the act that put it in made the wording
                by_day[v["day"]] = {"from": v["day"], "acts": [*(same["acts"] if same else []), v["act"]], "title": v["title"], "text": v["text"],
                                    "found": "read" if same and "read" in (same["found"], v["found"]) else v["found"]}
                if "dated" in v:
                    by_day[v["day"]]["dated"] = v["dated"]
            ordered = [by_day[d] for d in sorted(by_day)]
            for v, after in zip(ordered, [*ordered[1:], None]):
                v["to"] = after["from"] if after else None
                if after and v["text"] and after["text"]:
                    after["rewritten"] = difflib.SequenceMatcher(None, words(v["text"]), words(after["text"]), autojunk=False).ratio() < REWRITTEN
            last = [v for v in versions if v["text"] is not None][-1]  # the file as it was when the wording was written: it is there also when the section is gone today
            out[key] = {"number": versions[-1]["number"], "source": f"{last['commit']}/{last['path']}", "versions": ordered, "gaps": missing, "formerly": formerly, "no_new_wording": list(dict.fromkeys(same_wording))}
        for h in held:
            if h["law"] == law:
                out.pop(number_key(h["number"]), None)
        laws[law] = {"since": min(r["day"] for s in sections.values() for r in s), "sections": out}
    return {"laws": laws, "held_back": held, "changes": dict(sorted(tally.items()))}
