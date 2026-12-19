"""Build ``site/data/impact.json``: the real figures the page in ``site/`` shows.

    python site/build_data.py --regulations REG_DIR --service-links OUT/service_law_links_asserted.jsonl \
        --group-links SSB/group_links.jsonl --profiles SSB/kommune_user_groups.jsonl \
        --laws-pack gjeldende-lover.tar.bz2 --services OUT/fdk_services.jsonl \
        [--users-manifest SSB/ssb_service_users.manifest.json]

``--users-manifest`` gives the page SSB's own figure for the whole country. SSB withholds small counts for
single kommuner, so a sum of kommuner is lower than that figure.

Nothing is typed in by hand: every number comes from the files named on the
command line, and the file records which inputs it was built from.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

from law_graph_agent.packs import pack_date
from law_graph_agent.parser import parse_law_html
from ogl_ontology.groups import MAIN_ALTERNATIVE
from ogl_ontology.groups.users import load_measures
from ogl_ontology.ids import document_url, lov_id_from_any
from ogl_ontology.impact import impact
from ogl_ontology.lawgraph import COLLECTIONS, collection_of
from ogl_ontology.links import BasedOnIndex, PackSectionIndex


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def law_titles(pack: Path, law_ids: set[str]) -> dict[str, dict[str, str | None]]:
    """Title and short title of each law, read from the law's own header in the pack."""
    index = PackSectionIndex(pack)
    out = {}
    with tarfile.open(pack) as archive:
        for law_id in sorted(law_ids):
            member = index.member(lov_id_from_any(law_id))
            graph = parse_law_html(archive.extractfile(member).read().decode("utf-8", "replace"), source=member)
            node = next(n for n in graph["nodes"] if n["type"] == "law")
            out[law_id] = {"title": node.get("title"), "short_title": node.get("short_title"), "dokid": node.get("dokid")}
    return out


def national_users(manifest: dict, measures: list[dict] | None = None) -> dict[str, dict]:
    """SSB's figure for the whole country per measure, from what the users connector recorded for each table."""
    out = {}
    for measure in measures if measures is not None else load_measures():
        table = manifest["tables"].get(measure["table"])
        if table is None:
            continue
        cells = [table["national"].get(f"{measure['contents_code']}:{cell}") for cell in measure["cells"]]
        out[measure["id"]] = {"users": None if any(c is None for c in cells) else sum(cells), "year": table["year"],
                              "table": f"ssb:table:{measure['table']}"}
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("regulations", "service-links", "group-links", "profiles", "laws-pack", "services"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--users-manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "data" / "impact.json")
    args = parser.parse_args()
    export_manifest = json.loads((args.regulations / "manifest.json").read_text("utf-8"))
    if not export_manifest.get("regulations_pack_date"):
        print("warning: the regulations export has no regulations_pack_date; rerun export_regulations. "
              "The page will say the date of the regulations is unknown.", file=sys.stderr)
    if not args.users_manifest:
        print("warning: no --users-manifest. The page will show sums of kommuner for the whole country, which are "
              "too low where SSB withholds a kommune's figure.", file=sys.stderr)

    group_links = _jsonl(args.group_links)
    profiles = _jsonl(args.profiles)
    regulations = _jsonl(args.regulations / "regulations.jsonl")
    services = _jsonl(args.services)
    service_links = _jsonl(args.service_links)
    shared = dict(
        based_on=BasedOnIndex(_jsonl(args.regulations / "based_on.jsonl")),
        regulations={r["id"]: r for r in regulations},
        service_links=service_links,
        group_links=group_links,
        profiles=profiles,
        section_index=PackSectionIndex(args.laws_pack),
    )
    titles = law_titles(args.laws_pack, {l["legal_basis"]["document"] for l in group_links})

    queries = []
    for ref in sorted({l["legal_basis"]["ref"] for l in group_links}):
        record = impact(ref, **shared)
        record.pop("kommuner")
        # The ELI stays as the identifier. The address for reading is the document page on lovdata.no.
        query = record["query"]
        # It is Lovdata's own document path (dokid) from the pack; a document without one gets no link.
        query["read_url"] = document_url(titles[query["document"]]["dokid"], query.get("section_number"))
        for regulation in record["regulations"]:
            regulation["read_url"] = document_url(regulation.get("dokid"))
            regulation["collection"] = collection_of(regulation)  # sf, del, ins or stv: Lovdata's folder
        record["law"] = titles[record["query"]["document"]]
        queries.append(record)

    wanted = {g for q in queries for g in q["groups"]}
    labels: dict[str, dict[str, str]] = {"groups": {}, "measures": {}}
    kommuner = []
    for profile in profiles:
        groups = {}
        for group in profile["groups"]:
            if group["group_id"] not in wanted:
                continue
            labels["groups"][group["group_id"]] = group["label"]
            measures = {}
            for area in group["service_areas"]:
                for m in area.get("measures", []):
                    labels["measures"][m["measure_id"]] = m["label"]
                    measures[m["measure_id"]] = {
                        "area": area["service_area"], "year": m["year"], "users": m["users"], "marks": m["marks"],
                        "per_100": m["per_100_residents"], "estimate": (m["estimate"] or {}).get("users"),
                        "more_users_than_residents": m.get("more_users_than_residents"),
                    }
            groups[group["group_id"]] = {
                "registered": group["registered"],
                "projected": group["projected"].get(MAIN_ALTERNATIVE, {}),
                "measures": measures,
            }
        kommuner.append({"code": profile["region_code"], "name": profile["region_name"],
                         "region_id": profile["region_id"], "groups": groups})

    manifest = json.loads((args.regulations / "manifest.json").read_text("utf-8"))
    data = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "registered_year": profiles[0]["registered_year"],
        "counts": {
            # The pack called "sentrale forskrifter" also holds delegations, instructions and Storting resolutions.
            "regulations_pack_documents": len(regulations),
            **{COLLECTIONS[c] + "s": sum(1 for r in regulations if collection_of(r) == c) for c in ("sf", "del", "ins", "stv")},
            "catalogue_services": len(services),
            "catalogue_services_with_stated_legal_basis": len({l["from"] for l in service_links}),
            "kommuner": len(profiles),
            "service_areas": len({l["from"] for l in group_links}),
            "group_links": len(group_links),
        },
        "inputs": {
            "laws_pack_sha256": _sha(args.laws_pack),
            # When Lovdata last changed each pack. The regulations pack's date comes from the export's manifest;
            # an export made before the manifest had it gives null, and the page then says the date is unknown.
            "laws_pack_date": pack_date(args.laws_pack),
            "regulations_pack_date": manifest.get("regulations_pack_date"),
            "regulations_pack_sha256": manifest.get("regulations_pack_sha256"),
            "regulations_licence": manifest.get("license"),
            "profiles_sha256": _sha(args.profiles),
            "group_links_sha256": _sha(args.group_links),
            "service_links_sha256": _sha(args.service_links),
            "users_manifest_sha256": _sha(args.users_manifest) if args.users_manifest else None,
            "ssb_sources": sorted({d["table"]: d for p in profiles for d in p.get("source_details", [])}.values(),
                                  key=lambda d: d["table"]),
            "ssb_tables": sorted({t for p in profiles for t in p["sources"]}
                                 | {m["table"] for p in profiles for g in p["groups"] for a in g["service_areas"]
                                    for m in a.get("measures", [])}),
        },
        "labels": labels,
        "national_users": national_users(json.loads(args.users_manifest.read_text("utf-8"))) if args.users_manifest else {},
        "queries": queries,
        "kommuner": kommuner,
    }
    args.out.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", "utf-8")
    print(json.dumps({"out": str(args.out), "bytes": args.out.stat().st_size, "queries": len(queries),
                      "kommuner": len(kommuner), **data["counts"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
