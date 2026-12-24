"""What the Publications Office's own data say of an act: title, date, force, EEA relevance, ELI, newest consolidated version.

Pure functions: the queries, and from the answers to one ``Metadata`` for each act. ``__main__.Fetcher.ask`` sends the query.
The endpoint takes about 60 numbers in one question; 250 are refused. A field the data do not have is ``None``, never a guess.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

ENDPOINT = "https://publications.europa.eu/webapi/rdf/sparql"
BATCH = 60
NO_END = "9999-12-31"  # what the data say of an act with no last day
PREFIXES = (
    "PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>\n"
    "PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"
    "PREFIX lang: <http://publications.europa.eu/resource/authority/language/>\n"
)
KINDS = {"R": "regulation", "L": "directive", "D": "decision", "H": "recommendation"}
CELEX = re.compile(r"[0-9CE][0-9A-Z]{3,}[0-9A-Z/]*(?:\(\d+\))*")
EEA_IN_TITLE = re.compile(r"\bTexts? with EEA[ -]relevance\b", re.I)


MONTHS = {name: i for i, name in enumerate("January February March April May June July August September October November December".split(), 1)}
DAY_IN_TITLE = re.compile(rf"\bof (\d{{1,2}}) ({'|'.join(MONTHS)}) (\d{{4}})\b")


def celex_of(act: str) -> str:
    """The number an act is known by here: upper case, without a mark at the end ("*") and without a corrigendum's "R(01)"."""
    return re.sub(r"(?<=\d|\))R\(\d+\)$", "", act.strip().rstrip("*").upper())


def is_celex(text: str) -> bool:
    return bool(CELEX.fullmatch(text))


def batches(numbers: Iterable[str], size: int = BATCH) -> list[list[str]]:
    listed = sorted(set(numbers))
    return [listed[i:i + size] for i in range(0, len(listed), size)]


def _values(numbers: Iterable[str]) -> str:
    numbers = list(numbers)
    if bad := [n for n in numbers if not is_celex(n)]:
        raise ValueError(f"not a CELEX number: {bad[0]!r}")
    return " ".join(f'"{n}"^^xsd:string' for n in numbers)


def about_query(numbers: Iterable[str]) -> str:
    return PREFIXES + f"""SELECT ?celex ?title ?adopted ?in_force ?end ?eea ?eli WHERE {{ VALUES ?celex {{ {_values(numbers)} }} ?w cdm:resource_legal_id_celex ?celex .
OPTIONAL {{ ?w cdm:work_date_document ?adopted }} OPTIONAL {{ ?w cdm:resource_legal_in-force ?in_force }}
OPTIONAL {{ ?w cdm:resource_legal_date_end-of-validity ?end }} OPTIONAL {{ ?w cdm:resource_legal_eea ?eea }} OPTIONAL {{ ?w cdm:resource_legal_eli ?eli }}
OPTIONAL {{ ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language lang:ENG ; cdm:expression_title ?title }} }}"""


def consolidated_query(numbers: Iterable[str]) -> str:
    return PREFIXES + f"""SELECT DISTINCT ?celex ?version WHERE {{ VALUES ?celex {{ {_values(numbers)} }} ?w cdm:resource_legal_id_celex ?celex .
?x cdm:act_consolidated_based_on_resource_legal ?w ; cdm:resource_legal_id_celex ?version }}"""


def _truth(values: set[str]) -> bool | None:
    found = {{"1": True, "true": True, "0": False, "false": False}.get(v.lower()) for v in values} - {None}
    return found.pop() if len(found) == 1 else None  # the data say both: then neither


def _title(values: set[str]) -> str | None:
    """The data join a title's parts with "#"."""
    if not values:
        return None
    parts = [re.sub(r"\s+", " ", p).strip() for p in max(values, key=lambda v: (len(v), v)).split("#")]
    return " ".join(p for p in parts if p) or None


def _adopted(title: str | None, dates: set[str]) -> str | None:
    """The day in the act's own title; the data's field where the title has none. They differ for about 1 act in 400, where the field has the day of publication or a slip."""
    if title and (m := DAY_IN_TITLE.search(title)):
        return f"{m[3]}-{MONTHS[m[2]]:02d}-{int(m[1]):02d}"
    return min(dates, default=None)


def metadata(rows: Iterable[Mapping[str, str]]) -> dict[str, dict[str, Any]]:
    """``celex`` to what the answer to ``about_query`` says of it. A number the data do not know has no entry."""
    held: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for row in rows:
        for key, value in row.items():
            held[row["celex"]][key].add(value)
    out = {}
    for celex, fields in held.items():
        title = _title(fields["title"])
        ends = sorted(fields["end"])
        eea = _truth(fields["eea"])
        out[celex] = {
            "document_title": title, "adopted": _adopted(title, fields["adopted"]), "in_force_in_eu": _truth(fields["in_force"]),
            "end_of_validity": ends[-1] if ends and ends[-1] != NO_END else None,
            "eea_relevance": True if title and EEA_IN_TITLE.search(title) else eea,
            "eli": min(fields["eli"], key=lambda e: (not e.endswith("/oj"), len(e), e), default=None),
        }
    return out


def newest(rows: Iterable[Mapping[str, str]], today: str) -> dict[str, str]:
    """``celex`` to the newest consolidated version that has begun to apply. The data also list versions with a day still to come."""
    out: dict[str, str] = {}
    for row in rows:
        m = re.search(r"-(\d{4})(\d{2})(\d{2})$", row["version"])
        if m and "-".join(m.groups()) <= today and row["version"][-8:] > out.get(row["celex"], "")[-8:]:
            out[row["celex"]] = row["version"]
    return out


def kind_of(celex: str) -> str:
    m = re.match(r"[0-9E]\d{4}([A-Z])", celex)
    return KINDS.get(m[1], "other") if m and celex[0] == "3" else "other"
