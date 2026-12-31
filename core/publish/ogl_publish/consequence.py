"""If this provision is changed: which services, whose duties, which rules and which forms rest on it, and what each kommune spends on them.

The question the law graph is made to answer (the owner, 26 December 2026): "If we change this provision, which kommuner are
affected, how many residents are touched, what does it cost, and which services must be updated?" The build cannot say what a
change will do. It holds what rests on the section today, and this module puts that together for one section, for several, or for
a whole law, so that every page that shows a provision gives the same answer.

- ``Parts.of``: for each section of a document, what rests on it, and for the document itself the regulations and forms that name it as a whole. The export writes it in the document's file.
- ``answer_of``: the same for the sections asked for together, or for the whole document, each service, regulation, form and place counted once.

A service is **direct** when it is read from the section, from its chapter or document (``section_service_tie``) or from the duty
in it (``duty_service``). It is **further** when it is only reached through one link: a regulation issued under the section
(``under``), a regulation issued under the whole document and none of its sections (``whole``, in the answer for a whole document
alone, issue #1168), the section a regulation is issued under (``basis``), or a section that refers to it (``refers``). A link says that
two provisions hang together. It does not say that a change reaches the service. All of it is unreviewed.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

HOW = ("under", "whole", "basis", "refers")   # the closest first
LEVELS = ("kommune", "fylkeskommune")
WHOLE = "group:age:all"


def _has(db: sqlite3.Connection, table: str) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone() is not None


def tables(db: sqlite3.Connection) -> tuple[str, ...]:
    return ("service_type", "service_type_source", "service_type_basis", "section", "document", "reference",
            *(t for t in ("section_service_tie", "duty_service", "duty_candidate", "more_duty", "form_link", "service_type_catalogue_service", "catalogue_service",
                          "kostra_function", "kostra_function_fylkeskommune", "service_area_cost", "service_count") if _has(db, t)))


Tie = tuple[str, str, str, str]   # by, and the model, its version and the day of the reading that made it


def direct_of(db: sqlite3.Connection) -> dict[str, dict[str, Tie]]:
    """For each section the services tied to it, with who tied them: ``section`` (read from it), ``place`` (from its chapter or document) or ``duty``. A model made every tie, and each says which."""
    found: dict[str, dict[str, Tie]] = defaultdict(dict)

    def tie(section: str, service: str, by: str, maker: str, on: str) -> None:
        made = json.loads(maker)
        found[section].setdefault(service, (by, made["model"], made["version"], on))

    # The source that ties the section to the service made the tie: it may be another than the one that wrote the service (issue #866).
    for r in db.execute('SELECT DISTINCT b.section_id, b.service_type_id, s.generated_by, s.written_on FROM "service_type_basis" AS b JOIN "service_type_source" AS s ON s.service_type_id = b.service_type_id '
                        'AND s.source = b.source WHERE b.section_id IS NOT NULL ORDER BY b.section_id, b.service_type_id'):
        tie(r[0], r[1], "section", r[2], r[3])
    if _has(db, "duty_service"):
        for section, services, maker, on in db.execute('SELECT section_id, service_types, generated_by, written_on FROM "duty_service" ORDER BY section_id'):
            for service in json.loads(services):
                tie(section, service, "duty", maker, on)
    if _has(db, "section_service_tie"):
        for r in db.execute('SELECT section_id, service_type_id, generated_by, drafted FROM "section_service_tie" ORDER BY section_id, service_type_id'):
            tie(r[0], r[1], "place", r[2], r[3])
    return dict(found)


def _of_documents(db: sqlite3.Connection, direct: Mapping[str, Mapping[str, Tie]]) -> dict[str, dict[str, Tie]]:
    """Each document's services, with the tie of the first of its sections that has the service."""
    held: dict[str, dict[str, Tie]] = defaultdict(dict)
    for section, document in db.execute('SELECT id, document_id FROM "section" ORDER BY document_id, ordinal'):
        for service, tie in direct.get(section, {}).items():
            held[document].setdefault(service, tie)
    return held


class Parts:
    """What rests on the sections of any document. Made once, asked for each document in turn."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db, self.direct = db, direct_of(db)
        self.by_document = _of_documents(db, self.direct)
        self.levels: dict[str, set[str]] = defaultdict(set)
        for table in ("duty_candidate", "more_duty"):
            if _has(db, table):
                for section, levels in db.execute(f'SELECT section_id, levels FROM "{table}"'):   # noqa: S608  (the two names above)
                    self.levels[section].update(part for part in (levels or "").split("+") if part)

    def _further(self, document: str) -> dict[str, dict[tuple[str, str], list[Any]]]:
        """section -> {(service, how): [links, the first place that leads there]}. A link inside the same document counts like any other."""
        found: dict[str, dict[tuple[str, str], list[Any]]] = defaultdict(dict)

        def put(section: str, how: str, services: Mapping[str, Tie], place: tuple[str, str | None]) -> None:
            for service, tie in sorted(services.items()):
                if service not in self.direct.get(section, ()):
                    found[section].setdefault((service, how), [0, *place, *tie[1:]])[0] += 1

        seen = set()
        for kind, other, other_section, to in self.db.execute(
                "SELECT type, from_document_id, from_section_id, to_id FROM \"reference\" WHERE to_document_id = ? AND to_kind = 'section' "
                "AND type IN ('HJEMLER', 'HENVISER_TIL') ORDER BY id", (document,)):
            how, place = ("under" if kind == "HJEMLER" else "refers"), (other, None if kind == "HJEMLER" else other_section)
            if (to, how, place) in seen or (how == "refers" and other_section is None):
                continue
            seen.add((to, how, place))
            put(to, how, self.by_document.get(other, {}) if how == "under" else self.direct.get(other_section, {}), place)
        # A regulation's header names the sections it is issued under. It stands for the whole regulation, so each of its sections has it.
        bases = [r for r in self.db.execute("SELECT DISTINCT to_id, to_document_id FROM \"reference\" WHERE from_document_id = ? AND type = 'HJEMLER' AND to_kind = 'section' ORDER BY to_id", (document,))]
        led = [(section, in_document) for section, in_document in bases if self.direct.get(section)]
        if led:
            for (section,) in self.db.execute('SELECT id FROM "section" WHERE document_id = ?', (document,)).fetchall():
                for basis, in_document in led:
                    put(section, "basis", self.direct[basis], (in_document, basis))
        return found

    def of(self, document: str) -> dict[str, dict[str, Any]]:
        """Only the sections that something rests on. ``services``: [id, by, model, version, day];
        ``further``: [id, how, links, document, section, model, version, day].

        The document's own id has the regulations and forms that name it as a whole and no section (issue #1016), and the services of those regulations
        as ``further`` with ``how`` ``whole`` (issue #1168). A regulation that names a section too leads there already, as ``under``, and is not counted twice.
        A regulation that names itself is not issued under itself, and is left out here as in the count on the document's page (``steps/screening.py``)."""
        further, under, forms = self._further(document), defaultdict(list), defaultdict(list)
        for regulation, to in self.db.execute("SELECT DISTINCT from_document_id, to_id FROM \"reference\" WHERE to_document_id = ? AND from_document_id <> to_document_id AND (to_kind = 'section' OR to_id = to_document_id) "
                                                "AND type = 'HJEMLER' ORDER BY from_document_id", (document,)):
            under[to].append(regulation)
        if _has(self.db, "form_link"):
            for form, to in self.db.execute("SELECT DISTINCT form_id, to_id FROM \"form_link\" WHERE to_document_id = ? AND (to_kind = 'section' OR to_id = to_document_id) ORDER BY form_id", (document,)):
                forms[to].append(form)
        out = {}
        for (section,) in self.db.execute('SELECT id FROM "section" WHERE document_id = ? ORDER BY ordinal', (document,)).fetchall():
            held = {"levels": [level for level in LEVELS if level in self.levels.get(section, ())],
                    "services": [[service, *tie] for service, tie in sorted(self.direct.get(section, {}).items())],
                    "further": [[service, how, *rest] for (service, how), rest in sorted(further.get(section, {}).items(), key=lambda e: (e[0][0], HOW.index(e[0][1])))],
                    "regulations": under.get(section, []), "forms": forms.get(section, [])}
            if held := {k: v for k, v in held.items() if v}:
                out[section] = held
        on_sections = {regulation for to, regulations in under.items() if to != document for regulation in regulations}
        through_whole: dict[str, list[Any]] = {}
        for regulation in under.get(document, ()):
            if regulation not in on_sections:
                for service, tie in sorted(self.by_document.get(regulation, {}).items()):
                    through_whole.setdefault(service, [0, regulation, None, *tie[1:]])[0] += 1
        if whole := {k: v for k, v in {"regulations": under.get(document), "forms": forms.get(document),
                                       "further": [[service, "whole", *rest] for service, rest in sorted(through_whole.items())]}.items() if v}:
            out[document] = whole
        return out


def answer_of(parts: Mapping[str, Mapping[str, Any]], sections: list[str], places: set[str], services: Mapping[str, Any],
              documents: Iterable[str] = (), whole: bool = False) -> dict[str, Any]:
    """What rests on these sections together. ``places``: every place in the data that refers to one of them. ``services``: what is known of each service, by id.

    ``documents``: the documents the sections stand in. With ``whole`` the question is about the document itself, and what names it as a whole is counted
    with the rest, the services of the regulations issued under it as a whole too (``how`` ``whole``). Without, those that are not counted already are told apart in ``naming_the_whole``: they name the document and not these sections.

    site/portal/reader.js has the same rule for the static export; tests/test_portal_reader.py holds the two together."""
    asked, direct, further, regulations, forms = set(sections), {}, {}, set(), set()
    levels = dict.fromkeys(LEVELS, 0)
    for section in sections:
        held = parts.get(section, {})
        for level in held.get("levels", ()):
            levels[level] += 1
        for service, by, model, version, on in held.get("services", ()):
            direct.setdefault(service, []).append({"section_id": section, "by": by, "generated_by": {"model": model, "version": version}, "written_on": on, "review_status": "unreviewed"})
        regulations.update(held.get("regulations", ()))
        forms.update(held.get("forms", ()))
    named: dict[str, set[str]] = {"regulations": set(), "forms": set()}
    for document in documents:
        for kind, found in named.items():
            found.update(parts.get(document, {}).get(kind, ()))
    if whole:
        regulations |= named["regulations"]
        forms |= named["forms"]
    for section in [*sections, *(documents if whole else ())]:
        for service, how, links, document, through, model, version, on in parts.get(section, {}).get("further", ()):
            if service in direct:
                continue
            nearest = {"how": how, "through_document_id": document, "through_section_id": through, "generated_by": {"model": model, "version": version}, "written_on": on, "review_status": "unreviewed"}
            row = further.setdefault(service, {"links": 0, **nearest})
            row["links"] += links
            if HOW.index(how) < HOW.index(row["how"]):
                row.update(nearest)
    return {"sections": len(sections), "duties": levels,
            "services": [{**services[s], "sections": direct[s]} for s in sorted(direct, key=lambda s: (-len(direct[s]), s))],
            "further": [{**services[s], **further[s]} for s in sorted(further, key=lambda s: (HOW.index(further[s]["how"]), -further[s]["links"], s))],
            "regulations": sorted(regulations), "forms": sorted(forms), "places": len(places - asked),
            "naming_the_whole": {"documents": [] if whole else sorted(documents), "regulations": sorted(named["regulations"] - regulations), "forms": sorted(named["forms"] - forms)}}


def places_in(db: sqlite3.Connection, document: str) -> set[str]:
    """Every place in another document that refers to this one: to a section, to a chapter or to the whole."""
    return {r[0] for r in db.execute("SELECT DISTINCT COALESCE(from_section_id, from_document_id) FROM \"reference\" WHERE type = 'HENVISER_TIL' AND to_document_id = ? "
                                     "AND from_document_id <> to_document_id", (document,))}


def places_of(db: sqlite3.Connection, sections: list[str]) -> set[str]:
    """Every section, or document where the link stands outside its sections, that refers to one of these."""
    found: set[str] = set()
    for start in range(0, len(sections), 500):
        some = sections[start:start + 500]
        found.update(r[0] for r in db.execute("SELECT DISTINCT COALESCE(from_section_id, from_document_id) FROM \"reference\" WHERE type = 'HENVISER_TIL' AND to_id IN "
                                              f"({', '.join('?' * len(some))})", some))   # noqa: S608  (question marks alone)
    return found


# Functions no service names, that a page still tells for one kommune: administration, under the table of spending for elected members (issue #1507).
# They are kept apart from ``functions``, so that whoever adds up the functions a service names gets the same sums as before.
BESIDE = ("120",)


def spending_of(db: sqlite3.Connection) -> dict[str, Any] | None:
    """What each kommune spent on each KOSTRA function a service names, in one table of numbers: the kommuner once, and for each function the net figures in their order.

    ``beside`` has the same for the functions in ``BESIDE``, when SSB's figures for them are of the same year. A kommune SSB has no figure for has null, never 0.
    """
    if not (_has(db, "kommune_function_spending") and _has(db, "kommune_population") and _has(db, "service_type")):
        return None
    wanted = {str(code) for (codes,) in db.execute('SELECT kostra_functions FROM "service_type"') for code in json.loads(codes)}
    newest = db.execute("SELECT MAX(year) FROM \"kommune_population\" WHERE series = 'registered' AND group_id = ?", (WHOLE,)).fetchone()[0]
    kommuner = [tuple(r) for r in db.execute("SELECT region_code, region_name, residents FROM \"kommune_population\" WHERE series = 'registered' AND group_id = ? AND year = ? ORDER BY region_code", (WHOLE, newest))]
    place = {code: i for i, (code, _, _) in enumerate(kommuner)}
    functions: dict[str, list[int | None]] = {}
    beside: dict[str, list[int | None]] = {}
    years, beside_years = set(), set()
    for code, function, year, net in db.execute('SELECT region_code, function, year, net FROM "kommune_function_spending" ORDER BY function, region_code'):
        if function in wanted and code in place:
            functions.setdefault(function, [None] * len(kommuner))[place[code]] = net
            years.add(year)
        elif function in BESIDE and code in place:
            beside.setdefault(function, [None] * len(kommuner))[place[code]] = net
            beside_years.add(year)
    if not functions or len(years) != 1:   # figures of two years are never put side by side
        return None
    return {"year": (year := years.pop()), "residents_year": newest, "unit": "1000 kr", "kommuner": [list(k) for k in kommuner], "functions": functions,
            "beside": beside if beside_years == {year} else {}}


def held(spending: Mapping[str, Any]) -> dict[str, list[int | None]]:
    """Every function the table has figures on: those a service names, and those beside them."""
    return {**spending["functions"], **spending.get("beside", {})}


def kommuner_of(spending: Mapping[str, Any], functions: list[str]) -> list[dict[str, Any]]:
    """Each kommune with its net expenditure on these functions together. Null where SSB gives no figure for any of them; ``without`` counts those it lacks."""
    rows, has = [], held(spending)
    for i, (code, name, residents) in enumerate(spending["kommuner"]):
        figures = [has[f][i] for f in functions if f in has]
        given = [f for f in figures if f is not None]
        rows.append({"region_code": code, "region_name": name, "residents": residents, "net": sum(given) if given else None, "without": len(figures) - len(given)})
    return rows
