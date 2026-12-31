"""How people say they are doing, from SSB's survey of the quality of life (issue #1276): what the build keeps and what a page is given.

- **A figure** is SSB's own, read when the build runs (``ssb_pxweb.quality_of_life``): the share with a low score, the mean and the
  number who answered, for one measure, group and year. A cell SSB leaves empty stays empty, with SSB's mark.
- **A margin** is worked out here from the share and the number who answered, as if the people asked were drawn at random. SSB weights
  the answers, so the true margin is somewhat wider. A change, or a difference from the whole country, is called larger than chance
  only when it is larger than the margin of both together. Each such figure carries ``RECKONED``.
- **A tie** says that a measure lies near a ministry's field. A language model proposed it before the build, as lines of kind ``TIE``,
  and nobody has reviewed it.

The survey has no table per kommune. Nothing here is for one kommune, and a difference between groups says nothing of what caused it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from math import sqrt
from typing import Any

from .modeltext import REVIEW_STATUS

TABLE, TIE = "quality_of_life", "quality_tie"
RECORD = "quality_of_life"
TIE_FIELDS = {"id", "kind", "written_on", "generated_by", "review_status", "ministry", "measure", "groups", "why"}
ABOUT = "https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/statistikk/livskvalitet"
Z = 1.96   # SSB's own: an interval of the figure plus and minus 1.96 standard deviations holds the true value with about 95 per cent probability (ABOUT)
RECKONED = {"by": "this project", "method": "1.96 standard errors of a share, as if the people asked were drawn at random; SSB weights the answers, so the true margin is somewhat wider"}

# Our id of a measure -> the words on the page: what it is, and what the share counts.
MEASURES: dict[str, dict[str, str]] = {
    "livet": {"title": "Livet alt i alt", "low": "lite fornøyd med livet (0–5 av 10)"},
    "psykisk-helse": {"title": "Psykisk helse", "low": "lite fornøyd med sin psykiske helse (0–5 av 10)"},
    "fysisk-helse": {"title": "Fysisk helse", "low": "lite fornøyd med sin fysiske helse (0–5 av 10)"},
    "okonomi": {"title": "Økonomi", "low": "lite fornøyd med økonomien sin (0–5 av 10)"},
    "venner": {"title": "Venner", "low": "lite fornøyd med forholdet til venner (0–5 av 10)"},
    "fritid": {"title": "Fritid", "low": "lite fornøyd med hvor mye fritid de har (0–5 av 10)"},
    "stedet": {"title": "Stedet man bor", "low": "lite fornøyd med stedet de bor (0–5 av 10)"},
    "mening": {"title": "Mening", "low": "opplever lite mening i det de gjør (0–5 av 10)"},
    "optimisme": {"title": "Tro på framtiden", "low": "tror de blir lite fornøyd med livet om fem år (0–5 av 10)"},
    "ensomhet": {"title": "Ensomhet", "low": "er ganske eller veldig mye plaget av ensomhet"},
}
# Our id of a group -> its name on the page, under the division SSB splits by. ``hele`` is everyone the survey asks.
DIVISIONS: dict[str, tuple[str, dict[str, str]]] = {
    "hele": ("Hele landet", {"hele": "Alle"}),
    "kjonn": ("Kjønn", {"kvinner": "Kvinner", "menn": "Menn"}),
    "alder": ("Alder", {"alder-18-24": "18–24 år", "alder-25-44": "25–44 år", "alder-45-66": "45–66 år", "alder-67-79": "67–79 år", "alder-80-pluss": "80 år og eldre"}),
    "utdanning": ("Utdanning", {"grunnskole": "Grunnskole", "videregaende": "Videregående skole", "hoyere-kort": "Universitet eller høgskole, opptil 4 år", "hoyere-lang": "Universitet eller høgskole, mer enn 4 år"}),
    "inntekt": ("Inntekt", {"kvartil-1": "Den fjerdedelen med lavest inntekt", "kvartil-2": "Nest lavest fjerdedel", "kvartil-3": "Nest høyest fjerdedel", "kvartil-4": "Den fjerdedelen med høyest inntekt"}),
    "okonomisk-status": ("Arbeid og trygd", {"yrkesaktiv": "I arbeid", "arbeidsledig": "Arbeidsledig", "pensjonist": "Pensjonist", "arbeidsufor": "Arbeidsufør", "student": "Student eller elev"}),
    "helse": ("Helse", {"langvarig-syk": "Har langvarige helseproblemer", "psykiske-plager": "Har symptomer på psykiske plager"}),
    "landbakgrunn": ("Landbakgrunn", {"innvandrer-eu": "Innvandrere fra EU/EØS, Storbritannia, USA, Canada, Australia og New Zealand", "innvandrer-andre": "Innvandrere fra andre land", "ovrige": "Ikke innvandrere"}),
    "sentralitet": ("Hvor sentralt man bor", {f"sentralitet-{n}": words for n, words in enumerate(("I de mest sentrale kommunene", "I de nest mest sentrale", "Over middels sentralt", "Middels sentralt", "I de nest minst sentrale", "I de minst sentrale kommunene"), start=1)}),
}
GROUPS = {group: division for division, (_, groups) in DIVISIONS.items() for group in groups}
# What a page says beside a group, in SSB's own terms (ABOUT).
GROUP_NOTES = {"alder-80-pluss": "SSB spør ikke folk som bor på institusjon."}
MARKS = {"not_possible": "SSB har ikke tall: spørsmålet ble ikke stilt slik dette året, eller gruppen fantes ikke i tabellen.", "not_available": "SSB har ikke tallet ennå.",
         "withheld": "SSB viser ikke tallet, for eksempel fordi for få svarte.", "nil": "Ingen.", "no_figure": "SSB har ikke tall for dette."}


def rows_of(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The rows of ``TABLE`` from the connector's records: SSB's figures as they are, with the page's words for the measure and the group."""
    out = []
    for r in records:
        if r.get("type") != RECORD:
            continue
        out.append({"measure": r["measure"], "topic": r["topic"], "division": r["division"], "group": r["group"], "year": int(r["year"]), "low": r["low"], "mean": r["mean"], "answered": r["answered"],
                    "marks": r["marks"], "ssb_measure": r["measure_label"], "ssb_group": r["group_label"], "ssb_low": r["low_label"], "ssb_mean": r["mean_label"],
                    "table": r["table"], "url": r["page"], "data_url": r["provenance"]["source_url"], "read_on": r["provenance"]["retrieved_at"][:10]})
    return sorted(out, key=lambda r: (list(MEASURES).index(r["measure"]) if r["measure"] in MEASURES else len(MEASURES), list(GROUPS).index(r["group"]) if r["group"] in GROUPS else len(GROUPS), r["year"]))


def faults(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """Rows a page may not show: a measure or group we have no words for (a kommune among them), or a share without the number who answered."""
    found = []
    for r in rows:
        key = f"{r['measure']} {r['group']} {r['year']}"
        if r["measure"] not in MEASURES or r["group"] not in GROUPS or GROUPS[r["group"]] != r["division"]:
            found.append(key + ": not a measure and group of the survey")
        elif r["low"] is not None and not r["answered"]:
            found.append(key + ": a share without the number who answered")
    return found


def margin(share: float | None, answered: int | None) -> float | None:
    """Plus or minus this many percentage points, as if the people asked were drawn at random (``RECKONED``)."""
    if share is None or not answered:
        return None
    p = share / 100
    return round(Z * sqrt(p * (1 - p) / answered) * 100, 1)


def compared(a: Mapping[str, Any] | None, b: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """``b`` less ``a`` in percentage points, and whether it is larger than chance can explain. None when one of them has no figure."""
    if not a or not b or a["low"] is None or b["low"] is None or not a["answered"] or not b["answered"]:
        return None
    pa, pb = a["low"] / 100, b["low"] / 100
    within = Z * sqrt(pa * (1 - pa) / a["answered"] + pb * (1 - pb) / b["answered"]) * 100
    points = b["low"] - a["low"]
    return {"points": round(points, 1), "margin": round(within, 1), "beyond_chance": abs(points) > within, "reckoned": RECKONED}


def _figure(r: Mapping[str, Any]) -> dict[str, Any]:
    return {"year": r["year"], "low": r["low"], "mean": r["mean"], "answered": r["answered"], "margin": margin(r["low"], r["answered"]), "missing": [MARKS[m] for m in dict.fromkeys(r["marks"].values())] if r["low"] is None else []}


def series(rows: Iterable[Mapping[str, Any]], measure: str, group: str) -> dict[str, Any] | None:
    """One measure for one group: every year SSB has, the newest beside the year before and the first, and the table it is from."""
    held = [r for r in rows if r["measure"] == measure and r["group"] == group]
    if not held:
        return None
    held.sort(key=lambda r: r["year"])
    shown = [r for r in held if r["low"] is not None]
    last = shown[-1] if shown else None
    before = next((r for r in reversed(shown[:-1]) if r["year"] == last["year"] - 1), None) if last else None
    first = shown[0] if len(shown) > 1 else None
    return {"measure": measure, "title": MEASURES[measure]["title"], "low_is": MEASURES[measure]["low"], "group": group, "shown_as": DIVISIONS[GROUPS[group]][1][group], "note": GROUP_NOTES.get(group),
            "years": [_figure(r) for r in held], "newest": last and _figure(last), "since_last_year": compared(before, last), "since_first": first and {"from": first["year"], **(compared(first, last) or {})},
            "has_mean": held[0]["ssb_mean"] is not None, "table": held[0]["table"], "url": held[0]["url"], "data_url": held[0]["data_url"], "ssb_low": held[0]["ssb_low"], "ssb_mean": held[0]["ssb_mean"],
            "ssb_measure": held[0]["ssb_measure"], "ssb_group": held[0]["ssb_group"]}


def differing(rows: Iterable[Mapping[str, Any]], measure: str, most: int = 6) -> list[dict[str, Any]]:
    """The groups whose share differs from the whole country's by more than chance can explain in the newest year, the largest difference first.
    A sort by SSB's own figure: no score. A group is part of the whole, so the difference is if anything larger than reckoned."""
    rows = list(rows)
    whole = series(rows, measure, "hele")
    if not whole or not whole["newest"]:
        return []
    year, out = whole["newest"]["year"], []
    base = next(r for r in rows if r["measure"] == measure and r["group"] == "hele" and r["year"] == year)
    for r in rows:
        if r["measure"] == measure and r["year"] == year and r["group"] != "hele" and (against := compared(base, r)) and against["beyond_chance"]:
            out.append({"group": r["group"], "shown_as": DIVISIONS[r["division"]][1][r["group"]], "division": DIVISIONS[r["division"]][0], "note": GROUP_NOTES.get(r["group"]), "year": year,
                        "low": r["low"], "answered": r["answered"], "margin": margin(r["low"], r["answered"]), "against_whole": against, "table": r["table"], "url": r["url"]})
    return sorted(out, key=lambda g: (-abs(g["against_whole"]["points"]), g["group"]))[:most]


def country(rows: list[Mapping[str, Any]]) -> dict[str, Any] | None:
    """What the page for the whole country shows: every measure for everyone, and the groups that differ most on the first."""
    if not rows:
        return None
    measures = [s for m in MEASURES if (s := series(rows, m, "hele"))]
    return {"measures": measures, "differing": [{"measure": m, "groups": found} for m in ("livet", "okonomi", "ensomhet") if (found := differing(rows, m))], "about": ABOUT, "reckoned": RECKONED,
            "newest_year": max(r["year"] for r in rows), "read_on": rows[0]["read_on"]}


def ministry(rows: list[Mapping[str, Any]], ties: Iterable[Mapping[str, Any]], name: str) -> dict[str, Any] | None:
    """What a ministry's page shows: the measures a model tied to it, each with SSB's figure for everyone and for the groups it named."""
    mine = [t for t in ties if t["ministry"] == name]
    if not rows or not mine:
        return None
    return {"ties": [{**{k: t[k] for k in ("id", "measure", "why", "written_on", "generated_by", "review_status", "mark")}, "whole": series(rows, t["measure"], "hele"),
                      "groups": [s for g in t["groups"] if (s := series(rows, t["measure"], g))]} for t in mine],
            "about": ABOUT, "reckoned": RECKONED}


def check_tie(tie: Mapping[str, Any], ministries: Iterable[str]) -> list[str]:
    """Why a tie may not be shown; nothing when it may."""
    reasons = []
    if set(tie) - TIE_FIELDS:
        reasons.append("fields the gate does not know: " + ", ".join(sorted(set(tie) - TIE_FIELDS)))
    if tie.get("ministry") not in set(ministries):
        reasons.append("not a ministry with a page")
    if tie.get("measure") not in MEASURES:
        reasons.append("not a measure of the survey")
    if not isinstance(tie.get("groups"), list) or any(g not in GROUPS or g == "hele" for g in tie["groups"]):
        reasons.append("groups must be a list of the survey's groups")
    if not isinstance(tie.get("why"), str) or not tie["why"].strip() or any(c.isdigit() for c in tie["why"]):
        reasons.append("why must be words, with no figure in them: the figures come from SSB when the build runs")
    return reasons


def tie_row(tie: Mapping[str, Any]) -> dict[str, Any]:
    made = tie["generated_by"]
    return {k: tie[k] for k in ("id", "ministry", "measure", "groups", "why", "written_on", "generated_by", "review_status")} | {"mark": f"Forslag fra KI ({made['model']} {made['version']}, {tie['written_on']}). Ikke validert."}


def marked(row: Mapping[str, Any]) -> bool:
    made = row.get("generated_by") or {}
    return bool(made.get("model") and made.get("version") and row.get("review_status") == REVIEW_STATUS and row.get("mark", "").endswith("Ikke validert."))
