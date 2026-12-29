"""One question to SSB for each table, where the connector has many (issue #951).

SSB lets one address ask 30 questions a minute (https://www.ssb.no/en/api/pxwebapiv2), and wants large ones asked one after another. The
six commands of a build had about 250 questions to about 100 tables, many of them alike but for one code, so most of the time went to waiting.

``Together`` stands where ``pxweb.ask`` stood. ``wanted`` lists what every command asks for. The first question about a table is put to SSB
together with the others that have the same variables, and each gets its own part of the answer: the same codes in the same order, with
the same marks, as SSB gives it alone. A question that is not in the list is asked as it stands, and so is each question by itself when
SSB does not take the joined one, so that a code SSB has taken away spoils nothing but its own figure.

With a folder, the commands of one build share the answers, and the count of questions in the last minute. An answer there is never used
when it is more than ``LONGEST_SHARED`` seconds old: it is not a store from one build to the next.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from itertools import product
from math import prod
from pathlib import Path
from typing import Any

from public_services.http import Refused, SourceError

from . import accounts, breakdown, counts, country_figures, indicators, life_events, map_game, production, pxweb, reference, service_use, simulation, state_services, topics, users

A_MINUTE, QUESTIONS_A_MINUTE = 61.0, 30   # what SSB's guide states, and a second more
LONGEST_SHARED = 3600.0
MOST_CELLS = pxweb.MAX_CELLS // 2         # of one joined question, by the guess in ``_cells``
LONGEST_ADDRESS = 2000                    # SSB: about 2,100 characters

Codes = Sequence[str] | str
Question = tuple[str, Mapping[str, Codes]]


def wanted() -> list[Question]:
    """What the six commands of the build ask SSB for, but for ``population``: its questions are as large as SSB allows already."""
    return [question for module in (users, accounts, topics, production, counts, life_events, breakdown, state_services, country_figures, simulation, service_use, reference, map_game) for question in module.questions()] + users.questions(indicators.TABLES)


class Pace:
    """Waits so that SSB gets no more than 30 questions in any minute, counted over all the commands that share ``folder``."""

    def __init__(self, folder: Path | None = None, clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep) -> None:
        self.file, self.clock, self.sleep, self.asked = folder and folder / "asked.json", clock, sleep, []
        if self.file and self.file.exists():
            self.asked = json.loads(self.file.read_text("utf-8"))

    def __call__(self) -> None:
        now = self.clock()
        self.asked = [at for at in self.asked if 0 <= now - at < A_MINUTE]
        if len(self.asked) >= QUESTIONS_A_MINUTE:
            self.sleep(self.asked[-QUESTIONS_A_MINUTE] + A_MINUTE - now)
        self.asked.append(self.clock())
        if self.file:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps(self.asked), "utf-8")


def _expression(codes: Codes) -> str | None:
    """``*``, ``top(5)`` or ``from(2010)``; None for codes that are named."""
    text = codes if isinstance(codes, str) else codes[0] if len(codes) == 1 else ""
    return text if re.fullmatch(r"\*|top\(\d+\)|from\(\w+\)", text) else None


def _named(codes: Codes) -> list[str]:
    return codes.split(",") if isinstance(codes, str) else list(codes)


def _joined(of: Sequence[Codes]) -> Codes:
    """What to ask for so that every one of ``of`` is in the answer."""
    expressions = [_expression(codes) for codes in of]
    if None not in expressions and "*" not in expressions:
        for kind, most in (("top", max), ("from", min)):
            values = [e[len(kind) + 1:-1] for e in expressions if e.startswith(kind)]
            if len(values) == len(expressions):
                return f"{kind}({most(values, key=int if kind == 'top' else str)})"
    if any(expressions):
        return "*"
    return list(dict.fromkeys(code for codes in of for code in _named(codes)))


def _cells(selection: Mapping[str, Codes]) -> int:
    """How many cells a question gives at the most. SSB does not say how many codes ``*`` stands for, so that is a guess on the high side."""
    def codes(variable: str, asked: Codes) -> int:
        expression = _expression(asked)
        if expression is None:
            return len(_named(asked))
        return int(expression[4:-1]) if expression.startswith("top") else 100 if variable == "Tid" else 1000 if "region" in variable.lower() else 250
    return prod(codes(variable, asked) for variable, asked in selection.items())


def join(questions: Iterable[Question]) -> dict[str, Question]:
    """The address of each question -> the question it is asked together with. Only questions about the same table with the same variables are
    joined: SSB adds up over a variable that is left out."""
    groups: dict[tuple[str, frozenset[str]], list[tuple[dict[str, Codes], list[str]]]] = {}
    for table, selection in questions:
        address = pxweb.data_url(table, selection)
        alike = groups.setdefault((table, frozenset(selection)), [])
        if any(address in addresses for _, addresses in alike):
            continue
        for group in alike:
            both = {variable: _joined([asked, selection[variable]]) for variable, asked in group[0].items()}
            if _cells(both) <= MOST_CELLS and len(pxweb.data_url(table, both)) <= LONGEST_ADDRESS:
                group[0].update(both)
                group[1].append(address)
                break
        else:
            alike.append((dict(selection), [address]))
    return {address: (table, selection) for (table, _), alike in groups.items() for selection, addresses in alike for address in addresses}


def _picked(asked: Codes, there: list[str]) -> list[str]:
    """The codes SSB would answer with, in its order: as they are named, or as the table has them."""
    expression = _expression(asked)
    if expression is None:
        return _named(asked)
    if expression.startswith("top"):
        return there[-int(expression[4:-1]):]
    return there[there.index(expression[5:-1]):] if expression.startswith("from") else there


def part(dataset: Mapping[str, Any], selection: Mapping[str, Codes]) -> dict[str, Any]:
    """The answer to ``selection`` alone, cut out of the answer to a question that holds it. ValueError when a code is not there."""
    axes, strides, picked = [pxweb.codes(dataset, name) for name in dataset["id"]], [], []
    for n, name in enumerate(dataset["id"]):
        codes = _picked(selection[name], axes[n])
        strides.append([axes[n].index(code) * prod(dataset["size"][n + 1:]) for code in codes])
        picked.append(codes)
    places, marks = [sum(at) for at in product(*strides)], pxweb.statuses(dataset)
    return {
        **dataset, "size": [len(codes) for codes in picked], "value": [dataset["value"][at] for at in places],
        "status": {str(n): marks[at] for n, at in enumerate(places) if at in marks},
        "dimension": {name: {**dataset["dimension"][name], "category": {
            "index": {code: n for n, code in enumerate(codes)}, "label": {code: names[code] for code in codes if code in names},
            **({"unit": {code: units[code] for code in codes if code in units}} if (units := dataset["dimension"][name]["category"].get("unit")) else {})}}
                      for name, codes in zip(dataset["id"], picked) for names in [pxweb.labels(dataset, name)]},
    }


class Together:
    def __init__(self, folder: Path | None = None, questions: Iterable[Question] | None = None, ask: Callable[[str], Any] | None = None, clock: Callable[[], float] = time.time) -> None:
        questions = wanted() if questions is None else list(questions)
        self.folder, self.clock = folder, clock
        self.own = {pxweb.data_url(table, selection): selection for table, selection in questions}
        self.joined = join(questions)
        pace = Pace(folder)
        self.ask = ask or (lambda url: pxweb.ask(url, pace))
        self.answers: dict[str, Any] = {}
        self.not_taken: set[str] = set()

    def __call__(self, url: str) -> Any:
        if url not in self.joined:
            # Klass answers every command with the same list; what ``population`` asks for is large, and nobody else needs it.
            return self.ask(url) if url.startswith(pxweb.BASE) else self._shared(url)
        table, selection = self.joined[url]
        address = pxweb.data_url(table, selection)
        if address != url and address not in self.not_taken:
            try:
                dataset = self._shared(address)
                pxweb.check(dataset, table)
                return part(dataset, self.own[url])
            except Refused:
                raise
            except (SourceError, ValueError) as error:
                self.not_taken.add(address)
                print(f"[ssb] table {table}: the joined question was not answered, so each is asked by itself: {error}")
        return self._shared(url)

    def _shared(self, url: str) -> Any:
        if url in self.answers:
            return self.answers[url]
        file = self.folder and self.folder / (hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")
        if file and file.exists():
            kept = json.loads(file.read_text("utf-8"))
            if kept["url"] == url and 0 <= self.clock() - kept["asked_at"] <= LONGEST_SHARED:
                self.answers[url] = kept["answer"]
                return kept["answer"]
        asked_at, answer = self.clock(), self.ask(url)
        self.answers[url] = answer
        if file:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps({"url": url, "asked_at": asked_at, "answer": answer}, ensure_ascii=False), "utf-8")
        return answer
