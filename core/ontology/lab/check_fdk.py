"""Data check for issue #4: run the resolver on what FDK publishes today.

    python core/ontology/lab/check_fdk.py > metrics.json

Reads Digdir's Felles datakatalog over SPARQL (network needed) and prints a
metrics JSON for the pull-request description. Nothing is written to the repo.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone

from ogl_ontology.ids.resolve_legal_ref import current_laws, resolve_legal_ref
from public_services.sources import fdk

PREFIXES = (
    "PREFIX cpsv: <http://purl.org/vocab/cpsv#>\n"
    "PREFIX eli: <http://data.europa.eu/eli/ontology#>\n"
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
)
LEGAL_RESOURCES = PREFIXES + (
    "SELECT DISTINCT ?s ?see WHERE { ?s a eli:LegalResource OPTIONAL { ?s rdfs:seeAlso ?see } } ORDER BY ?s ?see"
)
BRREG_FOLLOWS = PREFIXES + (
    "SELECT DISTINCT ?svc ?t WHERE { ?svc a cpsv:PublicService ; cpsv:follows ?t . "
    'FILTER(STRSTARTS(STR(?svc), "https://data.brreg.no/")) '
    "FILTER NOT EXISTS { ?t a cpsv:Rule } } ORDER BY ?svc ?t"
)


def _summary(results: list[dict]) -> dict:
    return {
        "count": len(results),
        "status": dict(sorted(Counter(r["status"] for r in results).items())),
        "granularity": dict(sorted(Counter(r["granularity"] for r in results).items())),
        "with_eli": sum(1 for r in results if r["eli"]),
        "eli_source": dict(sorted(Counter(r["eli_source"] or "none" for r in results).items())),
        "section_sign_without_number": sorted({r["input"] for r in results if r["section_raw"] is not None and not r["section_number"]}),
    }


def main() -> int:
    fetch = fdk.http_fetcher()
    rows = fetch(LEGAL_RESOURCES)["results"]["bindings"]
    by_resource: dict[str, list[str]] = {}
    for row in rows:
        targets = by_resource.setdefault(row["s"]["value"], [])
        if "see" in row:
            targets.append(row["see"]["value"])
    # Same choice as the connector: rdfs:seeAlso when stated, otherwise the resource URI.
    best = []
    for resource, see_also in by_resource.items():
        candidates = [resolve_legal_ref(t) for t in (see_also or [resource])]
        candidates.sort(key=lambda r: ("resolved", "not_in_current_laws", "regulation_unverified", "unparsed").index(r["status"]))
        best.append(dict(candidates[0], legal_resource=resource))

    follows = fetch(BRREG_FOLLOWS)["results"]["bindings"]
    brreg = [resolve_legal_ref(row["t"]["value"]) for row in follows]

    metrics = {
        "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_url": fdk.ENDPOINT,
        "law_pack_sha256": fdk.current_laws()["pack_sha256"],
        "laws_in_pack": len(current_laws()),
        "fdk_legal_resources": dict(_summary(best), unparsed=sorted(r["legal_resource"] for r in best if r["status"] == "unparsed")),
        "brreg_direct_follows": dict(
            _summary(brreg),
            services=len({row["svc"]["value"] for row in follows}),
            resolved_to_a_law=sum(1 for r in brreg if r["kind"] == "lov"),
            not_in_current_laws=sorted({r["lov_id"] for r in brreg if r["status"] == "not_in_current_laws"}),
        ),
    }
    json.dump(metrics, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
