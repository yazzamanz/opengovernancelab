"""How people say they are doing: SSB's survey of the quality of life, for the whole country and by group, every year since 2020 (issue #1276).

One record of type ``quality_of_life`` for each measure, group and year: the share with a low score, the mean on SSB's scale and the
number who answered, each as SSB gives it, with SSB's own mark where a cell has no figure. Nothing is worked out here.

The survey asks people of 18 and over who do not live in an institution. SSB has no table per kommune, and this module asks for none:
no question names a region. Which ministry a measure goes with, and what a change from year to year means, is decided in the build.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from public_services.http import SourceError

from . import pxweb
from .state_services import _asked, _provenance

RECORD = "quality_of_life"
FIRST_YEAR = "2020"
STATBANK = "https://www.ssb.no/statbank/table/"
# SSB's marks for a cell without a figure; the page says what each means.
MARKS = {".": "not_possible", "..": "not_available", ":": "withheld", "-": "nil"}

# Three topics. Each: the variable of the measures in its tables (None: one measure), the measures by SSB's code with our id, and the contents asked.
TOPICS: dict[str, dict[str, Any]] = {
    "tilfredshet": {"variable": "Tilfredshet", "measures": {"01": "livet", "02": "fysisk-helse", "03": "psykisk-helse", "04": "stedet", "05": "fritid", "06": "okonomi", "07": "venner"},
                    "low": "AndelLavTilf", "mean": "Gjsn"},
    "mening": {"variable": "Mening", "measures": {"01": "optimisme", "02": "mening"}, "low": "AndelLavSkar", "mean": "Gjsn"},
    "ensomhet": {"variable": None, "measures": {None: "ensomhet"}, "low": "Ensomhet01", "mean": None},
}
ORDER = ("tilfredshet", "mening", "ensomhet")

# The ways SSB splits the people who answered. Each: the tables of the three topics, the variable of each table (SSB spells some
# differently in the tables of loneliness), the codes with our id of the group, and what stands still. ``hele`` is the whole country.
_AGE_AND_SEX = {"Kjonn": ["0", "2", "1"], "Alder": ["18+", "18-24", "25-44", "45-66", "67-79", "80+"]}
DIVISIONS: dict[str, dict[str, Any]] = {
    "kjonn-alder": {"tables": ("13762", "13790", "14597"), "variables": None, "codes": None, "select": _AGE_AND_SEX},
    "utdanning": {"tables": ("13763", "13791", "14614"), "variables": ("UtdanNivaa", "UtdanNivaa", "UtdNivaa"), "codes": {"1": "grunnskole", "2": "videregaende", "3": "hoyere-kort", "4": "hoyere-lang"}},
    "inntekt": {"tables": ("13764", "13792", "14615"), "variables": ("Inntektsgruppe", "Inntektsgruppe", "Inntekstgruppe"), "codes": {"01": "kvartil-1", "02": "kvartil-2", "03": "kvartil-3", "04": "kvartil-4"}},
    "okonomisk-status": {"tables": ("13765", "13793", "14616"), "variables": ("OkonomiskStatus",) * 3, "codes": {"11": "yrkesaktiv", "20": "arbeidsledig", "42": "pensjonist", "52": "arbeidsufor", "31": "student"}},
    "helse": {"tables": ("13768", "13796", "14619"), "variables": ("HelseSituasjon",) * 3, "codes": {"01": "langvarig-syk", "02": "psykiske-plager"}},
    "landbakgrunn": {"tables": ("13767", "13795", "14618"), "variables": ("LandBakgr",) * 3, "codes": {"10": "innvandrer-eu", "20": "innvandrer-andre", "90": "ovrige"}},
    "sentralitet": {"tables": ("13771", "13799", "14622"), "variables": ("SentralitetKomm",) * 3, "codes": {f"Se0{n}": f"sentralitet-{n}" for n in range(1, 7)}},
}
# In the tables by sex and age: which pair of codes is which group, and the division it is shown under.
SEX_AND_AGE = {("0", "18+"): ("hele", "hele"), ("2", "18+"): ("kjonn", "kvinner"), ("1", "18+"): ("kjonn", "menn"),
               **{("0", age): ("alder", "alder-" + age.replace("+", "-pluss")) for age in ("18-24", "25-44", "45-66", "67-79", "80+")}}


def _variable(division: Mapping[str, Any], at: int) -> str | None:
    return division["variables"][at] if division["variables"] else None


def _selection(topic: str, division: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    at, t = ORDER.index(topic), TOPICS[topic]
    table, by = division["tables"][at], _variable(division, at)
    select: dict[str, Any] = dict(division.get("select") or {})
    if by:
        select[by] = list(division["codes"])
    if t["variable"]:
        select[t["variable"]] = list(t["measures"])
    select["ContentsCode"] = [c for c in (t["low"], t["mean"], "AntallSvar") if c]
    select["Tid"] = "*"
    return table, select


def questions() -> list[tuple[str, dict[str, Any]]]:
    """One question to each table, so there is nothing to join: they are not in ``together.wanted``, and ``Together`` asks them as they stand, in the same pace."""
    return [_selection(topic, division) for division in DIVISIONS.values() for topic in ORDER]


def read(retrieved_at: str, get=pxweb.ask, divisions: Mapping[str, Mapping[str, Any]] = DIVISIONS) -> list[dict[str, Any]]:
    """Every figure of every measure, group and year SSB has. A cell SSB leaves empty is ``None`` with SSB's mark beside it; never zero, never filled in."""
    records: dict[tuple[str, str, str], dict[str, Any]] = {}
    for name, division in divisions.items():
        for topic in ORDER:
            t = TOPICS[topic]
            table, select = _selection(topic, division)
            url, dataset = _asked(get, table, select)
            ids, marks = dataset["id"], pxweb.statuses(dataset)
            contents = pxweb.labels(dataset, "ContentsCode")
            measure_labels = pxweb.labels(dataset, t["variable"]) if t["variable"] else {}
            by = _variable(division, ORDER.index(topic))
            group_labels = pxweb.labels(dataset, by) if by else {**pxweb.labels(dataset, "Kjonn"), **pxweb.labels(dataset, "Alder")}
            for position, (codes, value) in enumerate(pxweb.cells(dataset)):
                cell = dict(zip(ids, codes))
                if by:
                    shown_under, group, group_label = name, division["codes"][cell[by]], group_labels.get(cell[by], cell[by])
                else:
                    pair = (cell["Kjonn"], cell["Alder"])
                    if pair not in SEX_AND_AGE:
                        continue
                    (shown_under, group), group_label = SEX_AND_AGE[pair], (group_labels.get(pair[0]) if pair[1] == "18+" and pair[0] != "0" else group_labels.get(pair[1], pair[1]))
                measure = t["measures"][cell[t["variable"]] if t["variable"] else None]
                year, content = cell["Tid"], cell["ContentsCode"]
                field = "low" if content == t["low"] else "mean" if content == t["mean"] else "answered"
                record = records.setdefault((measure, group, year), {
                    "type": RECORD, "id": f"ssb:quality:{measure}:{group}:{year}", "topic": topic, "measure": measure,
                    "measure_label": measure_labels.get(cell[t["variable"]]) if t["variable"] else contents.get(t["low"]), "division": shown_under, "group": group, "group_label": group_label,
                    "year": year, "low": None, "mean": None, "answered": None, "marks": {}, "table": table, "low_label": contents.get(t["low"]), "mean_label": contents.get(t["mean"]) if t["mean"] else None,
                    "page": STATBANK + table, "provenance": _provenance(url, dataset, retrieved_at)})
                if value is None:
                    record["marks"][field] = MARKS.get(marks.get(position, ""), "no_figure")
                else:
                    record[field] = round(value) if field == "answered" else value
    found = sorted(records.values(), key=lambda r: r["id"])
    years = sorted({r["year"] for r in found})
    if not years or years[0] != FIRST_YEAR:
        raise SourceError(f"SSB's tables of the quality of life do not start in {FIRST_YEAR}")
    whole = [r for r in found if r["group"] == "hele" and r["year"] == years[-1] and (r["low"] is None or r["answered"] is None)]
    if whole:
        raise SourceError(f"SSB's tables of the quality of life have no figure for the whole country in {years[-1]}: {', '.join(r['measure'] for r in whole)}")
    return found
