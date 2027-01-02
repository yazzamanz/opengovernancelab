"""What a change to one law or section touches (issue #18, without cost).

``impact(ref, …)`` starts from a law or a section of it and follows the links
that already exist, in this order:

1. **Regulations** issued under it (``basedOn`` edges from the regulations' own headers).
2. **Catalogue services** that state it as their legal basis (asserted ``HAR_LOVHJEMMEL``).
3. **Service areas** whose curated ``GJELDER_GRUPPE`` link rests on it.
4. **User groups** of those service areas, and for every kommune the
   residents in the group (registered and projected) and the users SSB counts.

``match`` on every hit says how it relates to what was asked:

* ``section``: a section was asked about and the hit names that section;
* ``law``: the whole law was asked about and the hit names the law or any part of it;
* ``same_law``: a section was asked about and the hit names another part of
  the same law, or the law as a whole. This is weak: a large law has
  regulations and services that have nothing to do with the section.

**People figures come only from service areas that match what was asked**
(``section`` or ``law``), never from ``same_law`` hits. Each group row names
the service areas it comes from.

A national law applies in every kommune. A kommune row is written when the
project has people figures for the provision; ``people.status`` says why the
list is empty when it is. An empty list never means that no kommune is
affected. Cost is not answered: no accounts or budget data are in the
project yet.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ..groups import MAIN_ALTERNATIVE
from ..ids.resolve_legal_ref import resolve_legal_ref
from ..links.asserted import PackSectionIndex, SectionIndex
from ..links.chain import BasedOnIndex

RECORD_TYPE = "impact_query"
NOT_ANSWERED = ["cost: no accounts or budget data are in the project (issues #10, #13, #14)"]


EXACT = ("section", "law")  # the hit names what was asked about


def _match(number: str | None, other: str | None) -> str:
    """How a hit on the same law relates to the query: see the module text."""
    if not number:
        return "law"
    return "section" if other and number.lower() == other.lower() else "same_law"


def _strongest(matches: Iterable[str]) -> str:
    found = set(matches)
    return next(m for m in ("section", "law", "same_law") if m in found)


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
    names = None
    if laws is None and isinstance(section_index, PackSectionIndex):  # an index of the whole pack says which laws are in force (issue #1589)
        laws, names = section_index.laws(), section_index.names()
    resolved = resolve_legal_ref(ref, laws, names)
    query: dict[str, Any] = {
        "input": ref,
        "document": resolved["law_graph_id"],
        "eli": resolved["eli"],
        "section_number": resolved["section_number"],
        "section": None,
        "in_current_laws": resolved["in_current_laws"],
        "scope": "section" if resolved["section_number"] else "law",
        "status": "ok",
    }
    out: dict[str, Any] = {
        "type": RECORD_TYPE,
        "query": query,
        "regulations": [],
        "services": [],
        "service_areas": [],
        "groups": [],
        "people": {"status": "not_looked_up", "explanation": None},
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
            "dokid": regulation.get("dokid"),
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

    wanted = {(area["id"], g["group_id"]) for area in out["service_areas"] if area["match"] in EXACT
              for g in area["groups"]}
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
                 "estimate": m["estimate"]}
                for area in group["service_areas"] if (area["service_area"], group["group_id"]) in wanted
                for m in area.get("measures", [])
            ]
            from_areas = sorted(area for area, g in wanted if g == group["group_id"])
            row["groups"].append({"group_id": group["group_id"], "label": group["label"], "service_areas": from_areas,
                                  "registered": group["registered"], "projected": main,
                                  "change_pct": group["change_pct"], "measures": measures})
            total = totals.setdefault(group["group_id"], {
                "label": group["label"], "service_areas": from_areas, "registered": 0, "projected": {},
                "kommuner": 0, "measures": {}})
            total["kommuner"] += 1
            total["registered"] += group["registered"] or 0
            for year, persons in main.items():
                total["projected"][year] = total["projected"].get(year, 0) + (persons or 0)
            for m in measures:
                slot = total["measures"].setdefault(m["measure_id"], {
                    "label": m["label"], "service_area": m["service_area"], "year": m["year"], "users": 0,
                    "kommuner_with_figure": 0, "estimate": None})
                if m["users"] is None:
                    continue
                slot["users"] += m["users"]
                slot["kommuner_with_figure"] += 1
                if m["estimate"]:
                    total_estimate = slot["estimate"] or {**m["estimate"], "users": {}}
                    for year, users in m["estimate"]["users"].items():
                        total_estimate["users"][year] = total_estimate["users"].get(year, 0) + (users or 0)
                    slot["estimate"] = total_estimate
        if row["groups"]:
            out["kommuner"].append(row)
    out["groups"] = group_ids
    if out["kommuner"]:
        out["people"] = {"status": "ok", "explanation": "Residents and users in the groups of the service areas "
                         "that rest on what was asked. Every kommune with figures is listed; the law applies in all."}
    elif not wanted:
        out["people"] = {"status": "no_service_area_rests_on_this", "explanation": "The project has no service area "
                         "linked to this provision, so it has no people figures for it. This does not mean that no "
                         "kommune or resident is affected."}
    else:
        out["people"] = {"status": "no_profiles", "explanation": "No kommune profile was given for the groups."}
    out["totals"] = {
        "kommuner_with_people_figures": len(out["kommuner"]),
        "regulations": len(out["regulations"]),
        "regulations_matching_the_query": sum(1 for r in out["regulations"] if r["match"] in EXACT),
        "catalogue_services": len(out["services"]),
        "catalogue_services_matching_the_query": sum(1 for x in out["services"] if x["match"] in EXACT),
        "service_areas": len(out["service_areas"]),
        "service_areas_matching_the_query": sum(1 for a in out["service_areas"] if a["match"] in EXACT),
        "counts_are": "residents_in_age_band; users are SSB's counts; estimates are not SSB figures",
        "groups": totals,
    }
    return out
