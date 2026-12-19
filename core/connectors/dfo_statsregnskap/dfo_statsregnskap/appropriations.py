"""Read DFØ's appropriations file and build one budget line per year and post."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from typing import Any, Iterable

SOURCE_URL = "https://statsregnskapet.dfo.no/nedlasting/bevilgninger_full_historikk.zip"
RECORD_TYPE = "state_budget_line"
ENCODING = "iso-8859-1"
COLUMNS = [
    "År", "Periode", "Tildelings_periode", "Programområde_id", "Programområde", "Programkategori_id",
    "Programkategori", "Fagdepartement_id", "Fagdepartement", "Kapittel_id", "Kapittel", "Post_id", "Post",
    "Post_type", "Bevilgning_beløp", "Bevilgning_overføres_beløp", "Bevilgning_overført_beløp", "Bevilgning",
]
# The state budget's own post ranges, as DFØ's column description gives them, and DFØ's name for each.
# DFØ puts 50-59 and 70-89 under one name; the two ranges are kept apart here because the first is
# money moved between the state's own accounts. The second is transfers to others, which also
# holds grants to bodies the state owns (the regional health enterprises, chapter 0732).
POST_GROUPS = [
    (1, 29, "operations", "Utgifter til drift"),
    (30, 49, "investment", "Utgifter til investeringer"),
    (50, 59, "transfers_within_state", "Overføringer til andre"),
    (60, 69, "transfers_to_kommuner", "Overføringer til kommuner og fylkeskommuner"),
    (70, 89, "transfers_to_others", "Overføringer til andre"),
    (90, 99, "loans_and_capital", "Utlån, kapitaltilskudd, aksjer"),
]
INCOME_FROM_KAPITTEL = 3000  # chapters below are expenditure, from here on income

_DECISION_RE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2}) (.*)$")


class FormatError(ValueError):
    """The file is not the appropriations file this connector knows."""


def read_rows(zip_bytes: bytes) -> list[dict[str, str]]:
    """Rows of the one CSV in DFØ's zip file, as text."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as error:
        raise FormatError(f"not a zip file: {error}") from error
    with archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise FormatError(f"expected one CSV file in the zip, found {len(names)}")
        text = archive.read(names[0]).decode(ENCODING)
    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    if reader.fieldnames != COLUMNS:
        raise FormatError(f"unexpected columns: {reader.fieldnames}")
    return list(reader)


def amount(text: str) -> int:
    """``'1234567,000'`` to 1234567 kroner. The file writes whole kroner with three decimals."""
    cleaned = text.replace(" ", "").replace(" ", "")
    match = re.fullmatch(r"(-?\d*),(\d+)", cleaned)
    if not match or set(match.group(2)) != {"0"}:
        raise FormatError(f"not a whole amount in kroner: {text!r}")
    return int(match.group(1) or "0") if match.group(1) not in ("", "-") else 0


def post_group(post: int) -> tuple[str, str]:
    for low, high, group, dfo_name in POST_GROUPS:
        if low <= post <= high:
            return group, dfo_name
    raise FormatError(f"post {post:02d} is outside the state budget's post ranges")


def decision(label: str) -> dict[str, Any]:
    """Split DFØ's ``Bevilgning`` text into a date and a kind."""
    match = _DECISION_RE.match(label)
    date, rest = (f"{match.group(1)}-{match.group(2)}-{match.group(3)}", match.group(4)) if match else (None, label)
    if rest.startswith("Saldert budsjett"):
        kind = "adopted"
    elif rest.startswith("Prp:"):
        kind = "change"
    elif rest.startswith("Overført fra") or rest.startswith("Overfort fra"):
        kind = "carried_in"
    elif rest.startswith("Overføres til") or rest.startswith("Overfores til"):
        kind = "carried_out"
    else:
        kind = "other"
    return {"date": date, "kind": kind, "label": label}


def budget_line_id(year: str, post_id: str) -> str:
    """``budget:state:{year}:{kapittel}:{post}``, the form ``ogl_ontology.ids.budget_id`` builds."""
    return f"budget:state:{year}:{post_id[:4]}:{post_id[4:]}"


def build(rows: Iterable[dict[str, str]], provenance: dict[str, Any] | None = None) -> tuple[list[dict], dict]:
    """One record per year and post, and facts about the file."""
    lines: dict[tuple[str, str], dict[str, Any]] = {}
    facts: dict[str, Any] = {"rows": 0, "type_mismatches": [], "post_id_mismatches": [], "other_decisions": 0}
    for row in rows:
        facts["rows"] += 1
        year, post_id, kapittel = row["År"], row["Post_id"], row["Kapittel_id"]
        if not re.fullmatch(r"\d{6}", post_id) or post_id[:4] != kapittel:
            facts["post_id_mismatches"].append(f"{year}:{post_id}")
            continue
        group, dfo_name = post_group(int(post_id[4:]))
        if row["Post_type"] != dfo_name:
            facts["type_mismatches"].append(f"{year}:{post_id}")
        line = lines.setdefault((year, post_id), {
            "type": RECORD_TYPE,
            "id": budget_line_id(year, post_id),
            "year": int(year),
            "kapittel": kapittel,
            "kapittel_name": row["Kapittel"],
            "post": post_id[4:],
            "post_name": row["Post"],
            "side": "income" if int(kapittel) >= INCOME_FROM_KAPITTEL else "expenditure",
            "post_type": row["Post_type"],
            "post_group": group,
            "programomraade": {"id": row["Programområde_id"], "name": row["Programområde"]},
            "programkategori": {"id": row["Programkategori_id"], "name": row["Programkategori"]},
            "fagdepartement": {"id": row["Fagdepartement_id"], "name": row["Fagdepartement"]},
            "adopted": 0, "adopted_rows": 0, "changes": 0, "change_rows": 0, "carried_in": 0, "carried_out": 0,
            "decisions": [],
            "provenance": provenance,
        })
        what = decision(row["Bevilgning"])
        granted = amount(row["Bevilgning_beløp"])
        if what["kind"] == "adopted":
            line["adopted"] += granted
            line["adopted_rows"] += 1
        elif what["kind"] == "change":
            line["changes"] += granted
            line["change_rows"] += 1
        elif what["kind"] == "other":
            facts["other_decisions"] += 1
        line["carried_in"] += amount(row["Bevilgning_overført_beløp"])
        line["carried_out"] += amount(row["Bevilgning_overføres_beløp"])
        line["decisions"].append({**what, "amount": granted})
    records = []
    for key in sorted(lines):
        line = lines[key]
        line["appropriation"] = line["adopted"] + line["changes"]
        records.append(line)

    per_year: dict[str, Any] = {}
    for line in records:
        slot = per_year.setdefault(str(line["year"]), {
            "lines": 0, "lines_with_several_adopted_rows": 0, "adopted_expenditure": 0,
            "adopted_expenditure_by_post_group": {}, "adopted_income": 0})
        slot["lines"] += 1
        slot["lines_with_several_adopted_rows"] += 1 if line["adopted_rows"] > 1 else 0
        if line["side"] == "expenditure":
            slot["adopted_expenditure"] += line["adopted"]
            by = slot["adopted_expenditure_by_post_group"]
            by[line["post_group"]] = by.get(line["post_group"], 0) + line["adopted"]
        else:
            slot["adopted_income"] += line["adopted"]
    facts["years"] = per_year
    facts["lines"] = len(records)
    return records, facts
