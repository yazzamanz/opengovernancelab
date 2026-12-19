"""Stortinget's decisions set against the law graph and the state budget (a new value example).

Three things are read out of the cases and decisions of one session:

* **Law mentions.** Where a request to the government, or the title of a law
  case, writes the name of a law that is in the law graph. A mention is a
  name found in text. It is not a statement that the decision changes the
  law, and it is not a link class of the contract. A name two laws share
  (an old law and the one replacing it) is reported as ambiguous and is not
  resolved.
* **Chapters named in running text**, such as "kap. 2440 post 70".
* **The budget check.** The amount per chapter and post in Stortinget's
  budget decisions, next to the adopted amount in DFØ's file.

A fourth is added when the government's yearly report on requests is given:

* **Follow-up status.** A request is found in the report by its session and
  number. The status is the ministry's own: whether it ends its reporting on
  the request or keeps reporting. Stortinget's control committee decides
  afterwards whether it agrees, and that is not read. The wording of the
  request in the report is compared with Stortinget's. Where it differs,
  the report may have another request under that number, so the request
  gets the status ``wording_differs`` and neither of the ministry's two.

Stortinget's own data does not say whether a request has been followed up.
Laws without a name ending in "lov", "loven" or "lova" are found by their
full title only. Regulations are not matched.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from collections.abc import Callable, Iterable, Mapping
from typing import Any

MENTION_TYPE = "storting_law_mention"
FOLLOW_UP_NOTE = ("Stortinget's data service does not say whether the government has followed up a request. "
                  "The government reports that once a year in a white paper, which was not given to this run.")
FOLLOW_UP_NOTE_WITH_REPORT = (
    "The status is the ministry's own view in the government's yearly report: it either ends its reporting on the "
    "request or keeps reporting. Stortinget's control committee decides afterwards whether it agrees; that is not "
    "read. A request made after the report was written has no status. A request the report does not list is one "
    "the ministries no longer report on, or one the report left out. Where the report words a request differently "
    "from Stortinget, it may have another request under that number: the entries are kept and no status is given.")
CLOSE_WORDING = 0.9  # share of the two texts that is the same; bokmål against nynorsk of one request is above this
_NAME_RE = re.compile(r"^[a-zæøåéèóò0-9 ,./-]*(?:lov|loven|lova)$")
_TITLE_RE = re.compile(r"^lov (?:om|um|for|til) .{6,}$")
_TRAILING_RE = re.compile(r"(?:\s*(?:\([^()]*\)|\[[^\[\]]*\]))+\s*$")  # "(straffeloven)", "[Nav-loven]", or both
_LANGUAGE_NOTE_RE = re.compile(r"\s*\((?:bokmål|nynorsk)\)$")
_BRACKETED_RE = re.compile(r"[(\[]([^()\[\]]+)[)\]]")
_SECTION_RE = re.compile(r"\s*§§?\s*(\d+(?:-\d+)?(?: ?[a-z]\b)?)")
_CHAPTER_RE = re.compile(r"\bkap(?:ittel|\.)\s*(\d{1,4})(?:/(\d{4}))?(?:,?\s*post(?:ene)?\s*(\d{1,2}))?", re.IGNORECASE)
_BUDGET_YEAR_RE = re.compile(r"statsbudsjettet (?:for )?(\d{4})", re.IGNORECASE)
_WORD = r"\wæøåÆØÅ"


def _variants(name: str) -> set[str]:
    """Bokmål and nynorsk endings, and the genitive, of a law name."""
    if name.endswith("loven"):
        return {name, name[:-5] + "lova", name + "s"}
    if name.endswith("lova"):
        return {name, name[:-4] + "loven", name[:-4] + "lovens"}
    return {name}


class LawNames:
    """The names laws go by, from the law graph's ``short_title`` and ``title``.

    ``short_title`` is used up to " – " (what follows is an abbreviation) when it ends in "lov", "loven"
    or "lova". ``title`` is used when it starts with "Lov om" (or um, for, til), without the names Lovdata
    puts after it in parentheses or square brackets; those names are used too. Amendment acts
    ("Endringslov til …") give no name, so that a mention of a law goes to the law itself.
    """

    def __init__(self, laws: Iterable[Mapping[str, Any]]):
        self.by_name: dict[str, list[str]] = defaultdict(list)
        self.titles: dict[str, str] = {}
        for law in laws:
            if law.get("type") != "law":
                continue
            short = re.split(r"\s[–-]\s", law.get("short_title") or "")[0].strip().lower()
            short = _LANGUAGE_NOTE_RE.sub("", short)  # "Grunnloven (bokmål) – Grl." is the law "Grunnloven"
            self.titles[law["id"]] = law.get("short_title") or law.get("title") or law["id"]
            if short.startswith("endringslov"):
                continue
            names = set()
            title = (law.get("title") or "").strip().lower()
            trailing = _TRAILING_RE.search(title)
            for candidate in [short, *(_BRACKETED_RE.findall(trailing.group(0)) if trailing else [])]:
                candidate = candidate.strip()
                if len(candidate) > 5 and _NAME_RE.match(candidate) and not candidate.startswith("lov "):
                    names |= _variants(candidate)
            for full in (short, _TRAILING_RE.sub("", title)):
                if _TITLE_RE.match(full):
                    names.add(full)
            for name in names:
                if law["id"] not in self.by_name[name]:
                    self.by_name[name].append(law["id"])
        ordered = sorted(self.by_name, key=lambda n: (-len(n), n))
        pattern = "|".join(re.escape(n).replace(r"\ ", r"\s+") for n in ordered)
        self._pattern = re.compile(rf"(?<![{_WORD}-])(?:{pattern})(?![{_WORD}])", re.IGNORECASE) if ordered else None

    def find(self, text: str, sections: Callable[[str, str], list[str]] | None = None) -> list[dict[str, Any]]:
        """One entry per law name written in the text, in order of first appearance."""
        found: dict[str, dict[str, Any]] = {}
        for match in (self._pattern.finditer(text) if self._pattern else ()):
            name = re.sub(r"\s+", " ", match.group(0).lower())
            laws = self.by_name[name]
            entry = found.setdefault(name, {
                "type": MENTION_TYPE, "name_in_text": match.group(0), "match": "unique" if len(laws) == 1 else "ambiguous",
                "law": laws[0] if len(laws) == 1 else None, "law_title": self.titles[laws[0]] if len(laws) == 1 else None,
                "candidates": [{"law": law, "title": self.titles[law]} for law in laws] if len(laws) > 1 else [],
                "times": 0, "sections": []})
            entry["times"] += 1
            number = _SECTION_RE.match(text, match.end())
            if number and len(laws) == 1:
                written = number.group(1)
                ids = []
                for form in dict.fromkeys((written, written.replace(" ", ""))):
                    ids = sections(laws[0], form) if sections else []
                    if ids:
                        break
                section = {"number": written, "section": ids[0] if len(ids) == 1 else None, "in_graph": len(ids) == 1}
                if section not in entry["sections"]:
                    entry["sections"].append(section)
        return list(found.values())


def chapters_in_text(text: str) -> list[dict[str, Any]]:
    """Chapters written as "kap. 2440" in running text, with the first post named after them, if any."""
    found: dict[tuple[str, str | None], dict[str, Any]] = {}
    for match in _CHAPTER_RE.finditer(text):
        for chapter in filter(None, match.group(1, 2)):
            post = match.group(3).zfill(2) if match.group(3) else None
            found.setdefault((chapter.zfill(4), post), {"kapittel": chapter.zfill(4), "post": post})
    return list(found.values())


def budget_year(decision: Mapping[str, Any]) -> str | None:
    """The year a budget decision is for, when its title or text names exactly one."""
    years = set(_BUDGET_YEAR_RE.findall(decision.get("title") or "")) or set(
        _BUDGET_YEAR_RE.findall(decision.get("text") or ""))
    return years.pop() if len(years) == 1 else None


def budget_check(decisions: Iterable[Mapping[str, Any]], lines: Iterable[Mapping[str, Any]], year: str) -> dict[str, Any]:
    """Amounts in Stortinget's budget decisions for one year against ``adopted`` in DFØ's file.

    DFØ writes income as a negative amount and Stortinget as a positive one, so income is compared
    without its sign. A chapter and post that several decisions give is added up before comparing.
    A post DFØ has no adopted row for came into the budget during the year; it is counted apart and
    not expected in the decisions.
    """
    of_year = {(line["kapittel"], line["post"]): line for line in lines if str(line["year"]) == str(year)}
    adopted = {key: line for key, line in of_year.items() if line.get("adopted_rows", 1)}
    no_amount = 0
    voted: dict[tuple[str, str], dict[str, Any]] = {}
    other_years = Counter()
    for decision in decisions:
        if not decision.get("appropriations"):
            continue
        own = budget_year(decision)
        if own == str(year):
            no_amount += decision.get("post_rows_without_amount") or 0
        if own != str(year):
            other_years[own or "unknown"] += len(decision["appropriations"])
            continue
        for row in decision["appropriations"]:
            slot = voted.setdefault((row["kapittel"], row["post"]), {"amount": 0, "decisions": []})
            slot["amount"] += row["amount"]
            slot["decisions"].append(decision["id"])
    equal, differs, missing = 0, [], []
    for (chapter, post), slot in sorted(voted.items()):
        line = of_year.get((chapter, post))
        if line is None:
            missing.append({"kapittel": chapter, "post": post, "stortinget": slot["amount"], "decisions": slot["decisions"]})
            continue
        figure = -line["adopted"] if line.get("side") == "income" else line["adopted"]
        if figure == slot["amount"]:
            equal += 1
        else:
            differs.append({"kapittel": chapter, "post": post, "budget_line": line["id"], "stortinget": slot["amount"],
                            "dfo_adopted": figure, "decisions": slot["decisions"]})
    return {"year": str(year), "posts_in_decisions": len(voted), "equal": equal, "differs": differs,
            "not_in_dfo": missing, "dfo_posts_not_in_decisions": len(set(adopted) - set(voted)),
            "dfo_posts_with_an_adopted_amount": len(adopted),
            "dfo_posts_added_during_the_year": len(of_year) - len(adopted),
            "post_rows_without_amount_in_decisions": no_amount, "rows_for_other_years": dict(sorted(other_years.items())),
            "income_compared_without_sign": True}


def wording(request_text: str, text_in_report: str | None) -> dict[str, Any]:
    """How the request reads in the report against how it reads at Stortinget, letters and digits only."""
    if not text_in_report:
        return {"wording": "no_text_in_report", "share_the_same": None}
    ours, theirs = (re.sub(r"[\W_]+", "", text.lower()) for text in (request_text, text_in_report))
    if ours == theirs:
        return {"wording": "same", "share_the_same": 1.0}
    share = round(SequenceMatcher(None, ours, theirs, autojunk=False).ratio(), 3)
    short, long = sorted((ours, theirs), key=len)
    if len(short) >= 40 and long.startswith(short):
        return {"wording": "same_start", "share_the_same": share}  # the report stops before a list, or quotes more
    return {"wording": "close" if share >= CLOSE_WORDING else "differs", "share_the_same": share}


def reviewed_wording() -> dict[str, dict[str, Any]]:
    """Entries of the report read by a reviewer and found to be the same request in other words, by record id."""
    import json
    from pathlib import Path

    listed = json.loads((Path(__file__).parent / "data" / "reviewed_wording.json").read_text(encoding="utf-8"))["reviewed"]
    return {item["follow_up"]: item for item in listed if item["finding"] == "same_request_reworded"}


def _follow_up(requests: list[dict[str, Any]], records: Iterable[Mapping[str, Any]],
               reviewed: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Put the report's records on the requests, by session and number, and count what that gives.

    ``reviewed`` names entries whose wording differs but which a reviewer has read as the same request. Such an
    entry keeps ``wording: differs`` and says who reviewed it, and the request gets the ministry's status.
    """
    reviewed = reviewed_wording() if reviewed is None else reviewed
    records = list(records)
    sessions_read = {r["session"] for r in requests}
    by_key: dict[tuple[str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for record in records:
        if record.get("in_table"):
            by_key[(record["session"], record["number"])].append(record)
    reports = sorted({r["report_session"] for r in records})
    newest = reports[-1] if reports else None
    by_status: Counter[str] = Counter()
    by_session: dict[str, Counter[str]] = defaultdict(Counter)
    by_ministry: dict[str, Counter[str]] = defaultdict(Counter)
    checks: Counter[str] = Counter()
    differs, joined, reviewed_used = [], set(), []
    for request in requests:
        found = by_key.get((request["session"], request["number"]), [])
        last = max((r["report_session"] for r in found), default=None)
        found = [r for r in found if r["report_session"] == last]  # an older report's view is replaced by the newest
        entries = []
        for record in sorted(found, key=lambda r: (r["chapter"], r["point"] or 0)):
            joined.add(record["id"])
            check = wording(request["text"], record["request_text_in_report"]) if record["point"] is None else \
                {"wording": "one_point_of_the_request", "share_the_same": None}
            checks[check["wording"]] += 1
            review = reviewed.get(record["id"]) if check["wording"] == "differs" else None
            if review:
                check = {**check, "wording_reviewed": {k: review[k] for k in ("finding", "reviewed_on", "reviewed_by")}}
                reviewed_used.append(record["id"])
            elif check["wording"] == "differs":
                differs.append({"request": request["id"], "number": request["number"], "session": request["session"],
                                "follow_up": record["id"], "share_the_same": check["share_the_same"]})
            entries.append({"id": record["id"], "report": record["report"], "ministry": record["ministry"],
                            "point": record["point"], "keyword": record["keyword"],
                            "reporting_ends": record["reporting_ends"], "status_as_written": record["status_as_written"],
                            **check, "follow_up_text": record["follow_up_text"],
                            "source_url": (record.get("provenance") or {}).get("source_url")})
        if any(e["wording"] == "differs" and "wording_reviewed" not in e for e in entries):
            status = "wording_differs"  # the report may have another request under this number: no status is given
        elif any(e["reporting_ends"] is False for e in entries):
            status = "reporting_continues"
        elif entries and all(e["reporting_ends"] is True for e in entries):
            status = "ministry_ends_reporting"
        elif entries:
            status = "in_report_without_status"
        elif newest is not None and request["session"] >= newest:
            status = "after_the_report"
        else:
            status = "not_in_report"
        request["follow_up"], request["follow_up_status"] = entries, status
        by_status[status] += 1
        by_session[request["session"]][status] += 1
        for ministry in {e["ministry"] for e in entries}:
            own = [e["reporting_ends"] for e in entries if e["ministry"] == ministry]
            by_ministry[ministry]["wording_differs" if status == "wording_differs" else
                                  "reporting_continues" if False in own else
                                  "ministry_ends_reporting" if all(o is True for o in own) else "no_status"] += 1
    in_table = [r for r in records if r.get("in_table")]
    return {
        "reports": sorted({r["report"] for r in records}), "newest_report_session": newest,
        "by_status": dict(sorted(by_status.items())),
        "by_session": {k: dict(sorted(v.items())) for k, v in sorted(by_session.items())},
        "by_ministry": [{"ministry": k, "requests": sum(v.values()), **dict(sorted(v.items()))}
                        for k, v in sorted(by_ministry.items(), key=lambda kv: (-kv[1]["reporting_continues"], kv[0]))],
        "wording": dict(sorted(checks.items())), "wording_differs": differs,
        "wording_differs_but_reviewed_as_the_same_request": sorted(reviewed_used),
        "report_rows": len(in_table),
        "report_rows_for_sessions_not_read": sum(r["session"] not in sessions_read for r in in_table),
        "report_rows_without_a_request": sorted(r["id"] for r in in_table
                                                if r["session"] in sessions_read and r["id"] not in joined
                                                and r["report_session"] == newest),
    }


def tracker(cases: Iterable[Mapping[str, Any]], decisions: Iterable[Mapping[str, Any]], names: LawNames, *,
            sections: Callable[[str, str], list[str]] | None = None,
            budget_lines: Iterable[Mapping[str, Any]] | None = None, year: str | None = None,
            follow_up: Iterable[Mapping[str, Any]] | None = None,
            reviewed: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Requests to the government and law cases with the laws they name, grouped by law, and the budget check.

    ``follow_up`` is the records of the ``regjeringen`` connector. Without it every request has ``follow_up`` null.
    ``reviewed`` replaces the list in ``data/reviewed_wording.json``; ``{}`` turns it off.
    """
    decisions = list(decisions)
    case_by_id: dict[str, dict[str, Any]] = {}
    case_rows = 0
    for case in cases:  # a case carried over is listed under both sessions; the last one given is kept
        case_rows += 1
        seen = case_by_id.get(case["id"], {}).get("sessions", [])
        case_by_id[case["id"]] = {**case, "sessions": sorted({*seen, case["session"]})}
    cases = list(case_by_id.values())
    by_law: dict[str, dict[str, Any]] = {}

    def note(mentions: list[dict[str, Any]], key: str, item_id: str) -> None:
        for mention in mentions:
            if mention["law"]:
                slot = by_law.setdefault(mention["law"], {"law": mention["law"], "law_title": mention["law_title"],
                                                          "requests": [], "law_cases": []})
                if item_id not in slot[key]:
                    slot[key].append(item_id)

    requests = []
    for decision in decisions:
        if decision["kind"] != "request_to_government":
            continue
        mentions = names.find(decision["text"], sections)
        case = case_by_id.get(decision["case_id"], {})
        requests.append({"id": decision["id"], "number": decision["number"], "session": decision["session"],
                         "decided": decision["decided"], "text": decision["text"], "case_id": decision["case_id"],
                         "case_title": case.get("short_title") or decision["title"], "law_mentions": mentions,
                         "chapters_in_text": chapters_in_text(decision["text"]), "follow_up": None, "follow_up_status": None,
                         "source_page": (decision.get("provenance") or {}).get("source_page")})
        note(mentions, "requests", decision["id"])
    law_cases = []
    for case in cases:
        if case["case_type"] != "lovsak":
            continue
        mentions = names.find(case["title"])
        law_cases.append({"id": case["id"], "title": case["title"], "status": case["status"], "reference": case["reference"],
                          "sessions": case["sessions"],
                          "document_group": case["document_group"], "law_mentions": mentions,
                          "source_page": (case.get("provenance") or {}).get("source_page")})
        note(mentions, "law_cases", case["id"])
    report = _follow_up(requests, follow_up, reviewed) if follow_up is not None else None
    view = {"type": "storting_tracker", "case_rows": case_rows, "cases": len(cases),
            "cases_in_more_than_one_session": sum(len(c["sessions"]) > 1 for c in cases), "sessions": sorted({d["session"] for d in decisions} | {s for c in cases for s in c["sessions"]}),
            "requests": requests, "law_cases": law_cases,
            "by_law": sorted(by_law.values(), key=lambda s: (-len(s["requests"]) - len(s["law_cases"]), s["law"])),
            "follow_up_note": FOLLOW_UP_NOTE if report is None else FOLLOW_UP_NOTE_WITH_REPORT,
            "follow_up_report": report,
            "budget_check": budget_check(decisions, budget_lines, year) if budget_lines is not None and year else None}
    view["summary"] = summarise(view)
    return view


def summarise(view: Mapping[str, Any]) -> dict[str, Any]:
    def named(items: list[dict[str, Any]], match: str) -> int:
        return sum(any(m["match"] == match for m in item["law_mentions"]) for item in items)

    requests, law_cases, check = view["requests"], view["law_cases"], view.get("budget_check")
    sections = [s for r in requests for m in r["law_mentions"] for s in m["sections"]]
    return {
        "requests": len(requests), "requests_naming_a_law": sum(bool(r["law_mentions"]) for r in requests),
        "requests_naming_one_law_by_a_unique_name": named(requests, "unique"),
        "requests_with_an_ambiguous_name": named(requests, "ambiguous"),
        "sections_after_a_unique_name": len(sections), "sections_found_in_graph": sum(s["in_graph"] for s in sections),
        "requests_naming_a_chapter": sum(bool(r["chapters_in_text"]) for r in requests),
        "requests_with_follow_up_status": sum(
            r["follow_up_status"] in ("reporting_continues", "ministry_ends_reporting") for r in requests),
        "follow_up": None if view.get("follow_up_report") is None else {
            key: view["follow_up_report"][key] for key in ("reports", "by_status", "by_session", "wording")},
        "cases": view["cases"], "cases_in_more_than_one_session": view["cases_in_more_than_one_session"],
        "law_cases": len(law_cases), "law_cases_naming_a_law": sum(bool(c["law_mentions"]) for c in law_cases),
        "law_cases_by_status": dict(sorted(Counter(str(c["status"]) for c in law_cases).items())),
        "laws_named": len(view["by_law"]),
        "budget_check": None if check is None else {
            "year": check["year"], "posts_in_decisions": check["posts_in_decisions"], "equal": check["equal"],
            "differs": len(check["differs"]), "not_in_dfo": len(check["not_in_dfo"]),
            "dfo_posts_not_in_decisions": check["dfo_posts_not_in_decisions"],
            "dfo_posts_added_during_the_year": check["dfo_posts_added_during_the_year"],
            "post_rows_without_amount_in_decisions": check["post_rows_without_amount_in_decisions"]},
    }
