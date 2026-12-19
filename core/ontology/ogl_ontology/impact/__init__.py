"""What a change to one law or section touches (issue #18, without cost).

``impact(ref, …)`` starts from a law or a section of it and follows the links
that already exist, in this order:

1. **Regulations** issued under it (``basedOn`` edges from the regulations' own headers).
2. **Catalogue services** that state it as their legal basis (asserted ``HAR_LOVHJEMMEL``).
3. **Service areas** whose curated ``GJELDER_GRUPPE`` link rests on it.
4. **User groups** of those service areas, and for every kommune the
   residents in the group (registered and projected) and the users SSB counts.

Every hit says whether it matched on the very section asked about
(``match: section``) or only on the same law (``match: law``). A law-level
match is weak: a large law has regulations and services that have nothing to
do with the section in question.

A national law applies in every kommune, so the answer to "which kommuner"
is all of them; what differs is how many people. Cost is not answered: no
accounts or budget data are in the project yet.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ..groups import MAIN_ALTERNATIVE
from ..ids.resolve_legal_ref import resolve_legal_ref
from ..links.asserted import SectionIndex
from ..links.chain import BasedOnIndex

RECORD_TYPE = "impact_query"
NOT_ANSWERED = ["cost: no accounts or budget data are in the project (issues #10, #13, #14)"]


def _match(number: str | None, other: str | None) -> str:
    return "section" if number and other and number.lower() == other.lower() else "law"


def _strongest(matches: Iterable[str]) -> str:
    return "section" if "section" in matches else "law"


def impact(
    ref: str,
    *,
    based_on: BasedOnIndex,
    regulations: Mapping[str, Mapping[str, Any]],
    service_links: Iterable[Mapping[str, Any]],
    group_links: Sequence[Mapping[str, Any]],
    profiles: Sequence[Mapping[str, Any]],
    section_index: SectionIndex | None = None,
    laws: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """The impact record for one law or section. See the module text for what each part means."""
    resolved = resolve_legal_ref(ref, laws)
    query: dict[str, Any] = {
        "input": ref,
        "document": resolved["law_graph_id"],
        "eli": resolved["eli"],
        "section_number": resolved["section_number"],
        "section": None,
        "in_current_laws": resolved["in_current_laws"],
        "status": "ok",
    }
    out: dict[str, Any] = {
        "type": RECORD_TYPE,
        "query": query,
        "regulations": [],
        "services": [],
        "service_areas": [],
        "groups": [],
        "kommuner": [],
        "totals": {},
        "not_answered": list(NOT_ANSWERED),
    }
    if resolved["kind"] != "lov" or not resolved["lov_id"]:
        query["status"] = "not_a_law_reference"
        return out
    lov_id, number = resolved["lov_id"], resolved["section_number"]
    if not resolved["in_current_laws"]:
        query["status"] = "law_not_in_current_pack"
    elif number and section_index is not None:
        found = (section_index.sections(lov_id) or {}).get(number.lower(), [])
        if len(found) == 1:
            query["section"] = found[0]
        else:
            query["status"] = "section_not_found_in_law_graph"

    for regulation_id, edges in sorted(based_on.regulations_under(lov_id).items()):
        regulation = regulations.get(regulation_id, {})
        out["regulations"].append({
            "id": regulation_id,
            "title": regulation.get("short_title") or regulation.get("title"),
            "eli": regulation.get("eli"),
            "match": _strongest(_match(number, e["section_number"]) for e in edges),
            "based_on_sections": sorted({e["section_number"] for e in edges if e["section_number"]}),
        })

    services: dict[str, dict[str, Any]] = {}
    for link in service_links:
        target = resolve_legal_ref(str(link.get("target_url") or ""), laws)
        if target["kind"] != "lov" or target["lov_id"] != lov_id:
            continue
        slot = services.setdefault(link["from"], {"id": link["from"], "uri": link.get("service_uri"),
                                                  "link_class": link.get("link_class"), "matches": [], "links": []})
        slot["matches"].append(_match(number, target["section_number"]))
        slot["links"].append(link["id"])
    for slot in sorted(services.values(), key=lambda s: s["id"]):
        slot["match"] = _strongest(slot.pop("matches"))
        out["services"].append(slot)

    areas: dict[str, dict[str, Any]] = {}
    for link in group_links:
        hits = []
        for part in ("legal_basis", "age_rule_source"):
            source = link.get(part)
            if source and source.get("document") == resolved["law_graph_id"]:
                hits.append(_match(number, source.get("section_number")))
        if not hits:
            continue
        slot = areas.setdefault(link["from"], {"id": link["from"], "label": link["service_area_label"],
                                               "level": link["level"], "link_class": link["link_class"],
                                               "review_status": link["review_status"], "matches": [], "groups": []})
        slot["matches"].extend(hits)
        slot["groups"].append({"group_id": link["to"], "basis": link["basis"], "link_id": link["id"]})
    for slot in sorted(areas.values(), key=lambda s: s["id"]):
        slot["match"] = _strongest(slot.pop("matches"))
        out["service_areas"].append(slot)

    wanted = {(area["id"], g["group_id"]) for area in out["service_areas"] for g in area["groups"]}
    group_ids = sorted({group for _, group in wanted})
    totals: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        row = {"region_id": profile["region_id"], "region_code": profile["region_code"],
               "region_name": profile["region_name"], "groups": []}
        for group in profile["groups"]:
            if group["group_id"] not in group_ids:
                continue
            main = group["projected"].get(MAIN_ALTERNATIVE, {})
            measures = [
                {"measure_id": m["measure_id"], "label": m["label"], "service_area": area["service_area"],
                 "year": m["year"], "users": m["users"], "per_100_residents": m["per_100_residents"],
                 "estimate": (m["estimate"] or {}).get("users")}
                for area in group["service_areas"] if (area["service_area"], group["group_id"]) in wanted
                for m in area.get("measures", [])
            ]
            row["groups"].append({"group_id": group["group_id"], "label": group["label"],
                                  "registered": group["registered"], "projected": main,
                                  "change_pct": group["change_pct"], "measures": measures})
            total = totals.setdefault(group["group_id"], {
                "label": group["label"], "registered": 0, "projected": {}, "kommuner": 0, "measures": {}})
            total["kommuner"] += 1
            total["registered"] += group["registered"] or 0
            for year, persons in main.items():
                total["projected"][year] = total["projected"].get(year, 0) + (persons or 0)
            for m in measures:
                slot = total["measures"].setdefault(m["measure_id"], {
                    "label": m["label"], "year": m["year"], "users": 0, "kommuner_with_figure": 0, "estimate": {}})
                if m["users"] is None:
                    continue
                slot["users"] += m["users"]
                slot["kommuner_with_figure"] += 1
                for year, users in (m["estimate"] or {}).items():
                    slot["estimate"][year] = slot["estimate"].get(year, 0) + (users or 0)
        if row["groups"]:
            out["kommuner"].append(row)
    out["groups"] = group_ids
    out["totals"] = {
        "kommuner": len(out["kommuner"]),
        "regulations": len(out["regulations"]),
        "regulations_on_the_section": sum(1 for r in out["regulations"] if r["match"] == "section"),
        "catalogue_services": len(out["services"]),
        "service_areas": len(out["service_areas"]),
        "counts_are": "residents_in_age_band; users are SSB's counts; estimates are not SSB figures",
        "groups": totals,
    }
    return out
