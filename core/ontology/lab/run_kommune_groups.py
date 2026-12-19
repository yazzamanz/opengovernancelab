"""Build GJELDER_GRUPPE links and kommune profiles from real data, and print the metrics.

    python core/ontology/lab/run_kommune_groups.py --population DIR/ssb_population_by_age.jsonl \
        --laws-pack gjeldende-lover.tar.bz2 --out DIR [--show 0301]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ogl_ontology import groups
from ogl_ontology.links import PackSectionIndex


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--population", type=Path, required=True)
    parser.add_argument("--laws-pack", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--show", help="kommune code to print the profile for")
    args = parser.parse_args()

    population = [json.loads(line) for line in args.population.open(encoding="utf-8")]
    index = PackSectionIndex(args.laws_pack) if args.laws_pack else None
    links = groups.group_links(index=index)
    profiles = groups.kommune_profiles(population, links)

    args.out.mkdir(parents=True, exist_ok=True)
    for name, records in (("group_links.jsonl", links), ("kommune_user_groups.jsonl", profiles)):
        with (args.out / name).open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    metrics = groups.summarise(profiles, links)
    metrics["base_year_registered_vs_projected"] = groups.base_year_difference(population)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    if args.show:
        print(json.dumps(next(p for p in profiles if p["region_code"] == args.show), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
