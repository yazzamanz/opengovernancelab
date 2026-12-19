"""The state budget seen from services and user groups (issue #10 and #12, first part).

Two things, kept apart:

* **The split.** Every budget line has a ``post_group`` that the connector
  read off the post number: operations and investment on the state's own
  posts, money moved inside the state, transfers to kommuner, transfers to
  others, and loans and capital. That split is the state budget's own rule,
  not a judgement made here. It says how the money is appropriated, not who
  produces the service: "transfers to others" (posts 70-89) holds benefits to
  households and grants to organisations and companies, and also grants to
  bodies the state owns, such as the regional health enterprises (chapter
  0732). So operations and investment are not all the state produces, and
  transfers to others are not all paid out of the state.
* **Curated links** from budget lines to what the project knows
  (``data/state_budget_links.csv``): the general grant, earmarked grants and
  the state's own spending for a service area, and benefits paid to
  households. They are written by the builder and not reviewed.

Three rules the figures must be read with:

* A transfer to kommuner shows up again as kommune spending in the kommune
  accounts. It is the same money seen twice and is never added to it.
* The state can charge kommuner for a service it runs. State child welfare
  (chapter 0855) is partly paid by kommuner (income chapter 3855, post 60),
  and that payment is inside the kommune cost of barnevern. A link's gross
  amount is therefore not added to the kommune cost of the same service.
* The general grant is not earmarked. It is linked to the level that
  receives it and to no service.
* A benefit per resident is the appropriation divided by all residents in
  the group. It is not what a recipient gets.

Amounts are in kroner, as DFØ publishes them. ``adopted`` is the budget
Stortinget adopted for the year; ``appropriation`` adds the changes made
during the year.
"""

from __future__ import annotations

import csv
import hashlib
from importlib import resources
from typing import Any, Iterable, Mapping, Sequence

from ..groups import _legal, load_groups, load_service_areas
from ..links.asserted import SectionIndex

VIEW_TYPE = "state_budget_view"
LINK_CLASS = "curated"
METHOD = "curated_budget_line"
KINDS = {  # kind -> link type
    "general_grant": "OVERFOERES_TIL",
    "earmarked_grant": "FINANSIERES_AV",
    "state_operations": "FINANSIERES_AV",
    "household_benefit": "FINANSIERES_AV",
}
LEVELS = ("stat", "fylkeskommune", "kommune")
BASES = ("", "age_in_law", "approximate", "no_matching_group")
POST_GROUPS = ("operations", "investment", "transfers_within_state", "transfers_to_kommuner",
               "transfers_to_others", "loans_and_capital")
OWN_POSTS = ("operations", "investment")
TRANSFERS_OUT = ("transfers_to_kommuner", "transfers_to_others")


def _rows() -> list[dict[str, Any]]:
    with resources.files(__package__).joinpath("data", "state_budget_links.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_links() -> list[dict[str, Any]]:
    rows = _rows()
    areas = {a["id"] for a in load_service_areas()}
    groups = {g.id for g in load_groups()}
    for row in rows:
        row["posts"] = row["posts"].split("|") if row["posts"] else []
        if row["kind"] not in KINDS:
            raise ValueError(f"{row['id']}: unknown kind {row['kind']}")
        if row["level"] not in LEVELS:
            raise ValueError(f"{row['id']}: unknown level {row['level']}")
        if bool(row["posts"]) == bool(row["post_group"]):
            raise ValueError(f"{row['id']}: give either posts or post_group")
        if row["post_group"] and row["post_group"] not in POST_GROUPS:
            raise ValueError(f"{row['id']}: unknown post group {row['post_group']}")
        if row["basis"] not in BASES:
            raise ValueError(f"{row['id']}: unknown basis {row['basis']}")
        if bool(row["group_id"]) != (row["basis"] in ("age_in_law", "approximate")):
            raise ValueError(f"{row['id']}: a group is given exactly when the basis is an age")
        if row["group_id"] and row["group_id"] not in groups:
            raise ValueError(f"{row['id']}: unknown group {row['group_id']}")
        target = row["target"]
        if row["kind"] == "general_grant":
            if target:
                raise ValueError(f"{row['id']}: the general grant belongs to no service")
        elif row["kind"] == "household_benefit":
            if not target.startswith("benefit:"):
                raise ValueError(f"{row['id']}: a household benefit needs a benefit: target")
        elif target not in areas:
            raise ValueError(f"{row['id']}: unknown service area {target}")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("state_budget_links.csv has a link id twice")
    return rows


def link_id(row_id: str) -> str:
    return "link:" + hashlib.sha256(f"state_budget\n{row_id}".encode()).hexdigest()[:20]


def _pct(part: float | None, whole: float | None) -> float | None:
    return round(100 * part / whole, 1) if part is not None and whole else None


def split(lines: Iterable[Mapping[str, Any]], year: int) -> dict[str, Any]:
    """Adopted expenditure for one year by post group."""
    by = {group: 0 for group in POST_GROUPS}
    count = 0
    for line in lines:
        if line["year"] == year and line["side"] == "expenditure":
            by[line["post_group"]] += line["adopted"]
            count += 1
    total = sum(by.values())
    return {
        "expenditure_lines": count,
        "adopted_expenditure": total,
        "by_post_group": {g: {"adopted": v, "share_pct": _pct(v, total)} for g, v in by.items()},
        "operations_and_investment": sum(by[g] for g in OWN_POSTS),
        "transfers_to_kommuner_and_others": sum(by[g] for g in TRANSFERS_OUT),
        "transfers_to_others_includes_state_owned_bodies": True,
        "moved_inside_the_state_or_lent": by["transfers_within_state"] + by["loans_and_capital"],
    }


def view(
    lines: Sequence[Mapping[str, Any]],
    year: int,
    profiles: Sequence[Mapping[str, Any]] = (),
    kommune_costs: Sequence[Mapping[str, Any]] = (),
    links: Sequence[Mapping[str, Any]] | None = None,
    index: SectionIndex | None = None,
    laws: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """The budget of one year: the split, and every curated link with its amounts."""
    rows = list(links if links is not None else load_links())
    wanted = [l for l in lines if l["year"] == year and l["side"] == "expenditure"]
    residents: dict[str, int] = {}
    for profile in profiles:
        for group in profile["groups"]:
            residents[group["group_id"]] = residents.get(group["group_id"], 0) + (group["registered"] or 0)
    residents_year = profiles[0]["registered_year"] if profiles else None

    out_links = []
    for row in rows:
        hits = [l for l in wanted if l["kapittel"] == row["kapittel"]
                and (l["post"] in row["posts"] if row["posts"] else l["post_group"] == row["post_group"])]
        missing = sorted(set(row["posts"]) - {l["post"] for l in hits})
        adopted = sum(l["adopted"] for l in hits)
        count = residents.get(row["group_id"]) if row["group_id"] else None
        target = row["target"] or f"level:{row['level']}"
        from_, to = (("budget", target) if row["kind"] == "general_grant" else (target, "budget"))
        out_links.append({
            "id": link_id(row["id"]),
            "type": KINDS[row["kind"]],
            "link_class": LINK_CLASS,
            "method": METHOD,
            "confidence": None,
            "review_status": "unreviewed",
            "source_row": row["id"],
            "kind": row["kind"],
            "label": row["label_nb"],
            "from": [l["id"] for l in hits] if from_ == "budget" else target,
            "to": target if from_ == "budget" else [l["id"] for l in hits],
            "level": row["level"],
            "kapittel": row["kapittel"],
            "kapittel_names": sorted({l["kapittel_name"] for l in hits}),
            "posts": [{"id": l["id"], "post": l["post"], "name": l["post_name"], "post_group": l["post_group"],
                       "adopted": l["adopted"], "appropriation": l["appropriation"]} for l in hits],
            "posts_not_in_budget": missing,
            "adopted": adopted if hits else None,
            "appropriation": sum(l["appropriation"] for l in hits) if hits else None,
            "group_id": row["group_id"] or None,
            "basis": row["basis"] or None,
            "per_resident_in_group": None if not count or not hits else {
                "residents": count, "residents_year": residents_year, "adopted_kroner": round(adopted / count),
                "is_what_a_recipient_gets": False},
            "legal_basis": _legal(row["legal_basis"], index, laws) if row["legal_basis"] else None,
            "evidence": row["evidence"],
        })

    to_kommuner = [l for l in out_links if l["kind"] == "general_grant" and l["level"] == "kommune"]
    grant = sum(l["adopted"] or 0 for l in to_kommuner)
    accounts_grant = sum((c["financing"].get("general_grant") or 0) for c in kommune_costs) * 1000
    seen_twice = None
    if kommune_costs:
        seen_twice = {
            "state_budget_adopted_general_grant_to_kommuner": grant,
            "state_budget_appropriation_general_grant_to_kommuner": sum(l["appropriation"] or 0 for l in to_kommuner),
            "state_budget_year": year,
            "kommune_accounts_general_grant": accounts_grant,
            "kommune_accounts_year": kommune_costs[0]["year"],
            "note": "The same money seen from the state and from the kommuner, possibly for different years. Never add the two.",
        }
    return {
        "type": VIEW_TYPE,
        "id": f"budget:state:{year}",
        "year": year,
        "unit": "NOK",
        "stage": "adopted budget; appropriation adds changes during the year",
        "split": split(lines, year),
        "links": out_links,
        "general_grant_seen_twice": seen_twice,
        "not_covered": ["tax deductions (skatteutgifter)", "state accounts (what was actually spent)",
                        "budget lines without a curated link"],
    }


def summarise(record: Mapping[str, Any]) -> dict[str, Any]:
    linked = sum(l["adopted"] or 0 for l in record["links"])
    by_kind: dict[str, int] = {}
    for link in record["links"]:
        by_kind[link["kind"]] = by_kind.get(link["kind"], 0) + (link["adopted"] or 0)
    return {
        "year": record["year"],
        "split": record["split"],
        "links": len(record["links"]),
        "links_without_a_budget_line": [l["source_row"] for l in record["links"] if l["adopted"] is None],
        "links_with_posts_not_in_budget": [l["source_row"] for l in record["links"] if l["posts_not_in_budget"]],
        "adopted_by_kind": by_kind,
        "linked_share_of_adopted_expenditure_pct": _pct(linked, record["split"]["adopted_expenditure"]),
        "legal_basis_resolved": sum(1 for l in record["links"] if l["legal_basis"] and
                                    (l["legal_basis"]["section"] or l["legal_basis"]["status"].startswith("current"))),
        "general_grant_seen_twice": record["general_grant_seen_twice"],
        "per_link": {l["source_row"]: {"adopted": l["adopted"], "posts": len(l["posts"]),
                                       "kroner_per_resident_in_group": (l["per_resident_in_group"] or {}).get("adopted_kroner")}
                     for l in record["links"]},
    }
