"""Records for cases and decisions, and the reading of decision markup."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from html.parser import HTMLParser
from typing import Any

from .api import CASE_STATUSES, CASE_TYPES, DOCUMENT_GROUPS, parse_date

CASE_TYPE = "storting_case"
DECISION_TYPE = "storting_decision"
# Stortinget's own type codes for a decision.
# "RO" is what Stortinget names "Henstillinger". It is in every session from 2013-2014 to 2024-2025 and in neither of
# the two after (issue #102). The Norwegian word is kept: it is not the same as a request to the government.
DECISION_KINDS = {"ANMOD": "request_to_government", "BUDSJETT": "budget", "ANNET": "general", "GRUNNLOV": "constitution", "RO": "henstilling"}
_BLOCKS = {"p", "div", "tr", "td", "th", "li", "table", "br"}
_APPROPRIATION_RE = re.compile(r"\bbevilges\s+under\b", re.IGNORECASE)
_AMOUNT_RE = re.compile(r"^-?\d{1,3}(?: \d{3})*$|^-?\d+$")
_SPACE_RE = re.compile(r"\s+")
_BREAK = "\x00"  # between blocks; a line break inside a paragraph is only how the source wraps its text


def case_id(number: int | str) -> str:
    return f"storting:case:{number}"


def decision_id(number: int | str) -> str:
    return f"storting:decision:{number}"


def _squash(text: str) -> str:
    return _SPACE_RE.sub(" ", text.replace("\xa0", " ")).strip()


class _Reader(HTMLParser):
    """Plain text, and every table as rows of cell texts with the text that came before it in its section."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.tables: list[dict[str, Any]] = []
        self._lead: list[str] = []
        self._table: dict[str, Any] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCKS:
            self.parts.append(_BREAK)
        classes = dict(attrs).get("class") or ""
        if tag == "div" and "strtngt_romertallseksjon" in classes:
            self._lead = []
        if tag == "table":
            self._table = {"lead": _squash(" ".join(self._lead)), "rows": []}
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag == "td" and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCKS:
            self.parts.append(_BREAK)
        if tag == "td" and self._cell is not None and self._row is not None:
            self._row.append(_squash(" ".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            self._table["rows"].append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None
            self._lead = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)
        if self._cell is not None:
            self._cell.append(data)
        elif self._table is None:
            self._lead.append(data)


def _read(markup: str) -> _Reader:
    reader = _Reader()
    reader.feed(markup or "")
    reader.close()
    return reader


def plain_text(markup: str) -> str:
    """The decision as text: one line per paragraph or table row, no markup."""
    lines = (_squash(line) for line in "".join(_read(markup).parts).split(_BREAK))
    return "\n".join(line for line in lines if line)


def _kroner(text: str) -> int:
    return int(text.replace(" ", ""))


def appropriations(markup: str) -> tuple[list[dict[str, Any]], int, int]:
    """Chapter, post and amount from the tables that follow "bevilges under"; the number of other tables; and the
    number of post rows left out because they have no amount.

    A table is read only when its heading has ``Kap.``, ``Post`` and ``Kroner`` and the text before it
    says "bevilges under". The amount is the first ``Kroner`` column; the second holds the chapter's sum.
    A state enterprise's result (post 24, "Driftsresultat") has no amount on its own row: the parts stand on
    the rows under it, one column to the left, and the post's amount on the last of them. It is taken from there
    when the parts add up to it. Any other post row without an amount is left out and nothing is guessed. Income
    is written as a positive amount, as Stortinget writes it.
    """
    rows: list[dict[str, Any]] = []
    other = without_amount = 0
    for table in _read(markup).tables:
        head = table["rows"][0] if table["rows"] else []
        if not (_APPROPRIATION_RE.search(table["lead"]) and len(head) >= 3 and "Kroner" in head
                and head[0].rstrip(".").lower() == "kap" and head[1].lower() == "post"):
            other += 1
            continue
        column = head.index("Kroner")
        chapter: str | None = None
        chapter_name = ""
        waiting: dict[str, Any] | None = None  # a post whose amount stands under it, and the sum of its parts so far
        parts = 0
        for cells in table["rows"][1:]:
            if len(cells) < 3:
                continue
            if waiting and not cells[0] and not cells[1] and len(cells) > column and _AMOUNT_RE.match(cells[column - 1]):
                parts += _kroner(cells[column - 1])
                if _AMOUNT_RE.match(cells[column]):
                    if parts == _kroner(cells[column]):
                        rows.append({**waiting, "amount": parts})
                        without_amount -= 1
                    waiting = None
                continue
            waiting = None
            if cells[0].isdigit():
                chapter, chapter_name = cells[0].zfill(4), cells[2]
            elif cells[1].isdigit() and chapter is not None:
                if len(cells) > column and _AMOUNT_RE.match(cells[column]):
                    rows.append({"kapittel": chapter, "kapittel_name": chapter_name, "post": cells[1].zfill(2),
                                 "post_name": cells[2], "amount": _kroner(cells[column])})
                else:
                    without_amount += 1
                    waiting, parts = {"kapittel": chapter, "kapittel_name": chapter_name, "post": cells[1].zfill(2),
                                      "post_name": cells[2].rstrip(":")}, 0
    return rows, other, without_amount


def _provenance(provenance: Mapping[str, Any] | None, link: str | None) -> dict[str, Any]:
    return {**(provenance or {}), "source_page": f"https:{link}" if link and link.startswith("//") else link}


def build_cases(rows: Iterable[Mapping[str, Any]], session: str,
                provenance: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """One ``storting_case`` per case, in id order. Codes the code lists do not know are kept as numbers."""
    records = []
    for row in rows:
        committee = row.get("komite") or {}
        records.append({
            "id": case_id(row["id"]), "type": CASE_TYPE, "source_id": row["id"], "session": session,
            "handled_in_session": row.get("behandlet_sesjon_id"),
            "title": _squash(row.get("tittel") or ""), "short_title": _squash(row.get("korttittel") or ""),
            "case_type": CASE_TYPES.get(row.get("type")), "case_type_code": row.get("type"),
            "status": CASE_STATUSES.get(row.get("status")), "status_code": row.get("status"),
            "document_group": DOCUMENT_GROUPS.get(row.get("dokumentgruppe")),
            "document_group_code": row.get("dokumentgruppe"),
            "reference": row.get("henvisning"),
            "committee": {"id": committee.get("id"), "name": committee.get("navn")} if committee else None,
            "topics": sorted({t["navn"] for t in row.get("emne_liste") or [] if t.get("navn")}),
            "proposers": [{"id": p.get("id"), "party": (p.get("parti") or {}).get("id")}
                          for p in row.get("forslagstiller_liste") or []],
            "last_updated": parse_date(row.get("sist_oppdatert_dato")),
            "provenance": _provenance(provenance, f"//www.stortinget.no/no/Saker-og-publikasjoner/Saker/Sak/?p={row['id']}"),
        })
    return sorted(records, key=lambda r: r["source_id"])


def build_decisions(rows: Iterable[Mapping[str, Any]], session: str,
                    provenance: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """One ``storting_decision`` per decision, in id order."""
    records = []
    for row in rows:
        kind = row.get("stortingsvedtak_type") or {}
        markup = row.get("stortingsvedtak_tekst") or ""
        lines, other_tables, without_amount = appropriations(markup) if kind.get("id") == "BUDSJETT" else ([], 0, 0)
        records.append({
            "id": decision_id(row["id"]), "type": DECISION_TYPE, "source_id": row["id"], "session": session,
            "number": row.get("stortingsvedtak_nummer"), "case_id": case_id(row["sak_id"]),
            "kind": DECISION_KINDS.get(kind.get("id"), "other"), "kind_code": kind.get("id"),
            "kind_name": kind.get("navn"), "title": _squash(row.get("stortingsvedtak_tittel") or ""),
            "decided": parse_date(row.get("stortingsvedtak_dato_tid")), "text": plain_text(markup),
            "appropriations": lines, "tables_not_read": other_tables, "post_rows_without_amount": without_amount,
            "follow_up": None,
            "provenance": _provenance(provenance, row.get("stortingsvedtak_lenke_url")),
        })
    return sorted(records, key=lambda r: r["source_id"])
