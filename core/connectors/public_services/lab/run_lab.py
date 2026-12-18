"""Lab runs for the public service connector: correctness, conformance, scale.

Each step writes one JSON file with its measurements into ``--results``.
Nothing here is needed to use the connector; it exists to test it against
outside references.

    python lab/run_lab.py norway  --results R --refs REFS --snapshot data/derived/services
    python lab/run_lab.py finland --results R --refs REFS --work W [--limit N]
    python lab/run_lab.py scale   --results R --refs REFS --work W

``REFS`` holds clones of the reference repositories (not committed here):

* ``cpsv-ap-no``   github.com/Informasjonsforvaltning/cpsv-ap-no   (Norwegian rules)
* ``eu-cpsv-ap``   github.com/SEMICeu/CPSV-AP                      (EU rules)
* ``fdk-testdata`` github.com/Informasjonsforvaltning/fdk-testdata (test sets)

Needs ``rdflib`` and ``pyshacl``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from public_services import __main__ as cli  # noqa: E402
from public_services import conformance, model  # noqa: E402
from public_services import vocab as v  # noqa: E402
from public_services.sources import fdk, ptv  # noqa: E402

NO_SHAPES = "cpsv-ap-no/shacl/CPSV-AP-NO_shacl_shapes_v1.ttl"
EU_SHAPES = "eu-cpsv-ap/releases/3.2.0/shacl/cpsv-ap-SHACL.ttl"
SCALE_SETS = ("50", "500", "5000", "20000")


def _save(results: Path, name: str, payload: dict) -> None:
    results.mkdir(parents=True, exist_ok=True)
    (results / f"{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {results / (name + '.json')}")


def _digest(directory: Path, prefix: str) -> dict[str, str]:
    return {
        name: hashlib.sha256((directory / f"{prefix}_{name}").read_bytes()).hexdigest()
        for name in ("services.jsonl", "legal_links.jsonl", "services.ttl")
    }


def _cross_check(directory: Path, prefix: str, report: dict) -> dict:
    """Count services again with an independent RDF parser."""
    import rdflib

    graph = rdflib.Graph().parse(str(directory / f"{prefix}_services.ttl"), format="turtle")
    services = set(graph.subjects(rdflib.RDF.type, rdflib.URIRef(v.CPSV_PUBLIC_SERVICE)))
    return {
        "rdflib_triples": len(graph),
        "rdflib_public_services": len(services),
        "matches_connector": len(graph) == report["triple_count"] and len(services) == report["service_count"],
    }


def _git_head(repo: Path) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


def norway(args: argparse.Namespace) -> None:
    stamp = cli._now()
    started = time.perf_counter()
    report = cli.run_fdk(args.snapshot, stamp)
    seconds = round(time.perf_counter() - started, 2)
    # Second live fetch into a scratch folder: same source, same bytes?
    again = args.snapshot.parent / "_lab_refetch"
    cli.run_fdk(again, stamp)
    identical = _digest(args.snapshot, "fdk") == _digest(again, "fdk")
    for path in again.iterdir():
        path.unlink()
    again.rmdir()
    ttl = args.snapshot / "fdk_services.ttl"
    _save(
        args.results,
        "norway",
        {
            "report": {k: val for k, val in report.items() if not isinstance(val, list) or len(val) <= 20},
            "seconds_fetch_and_build": seconds,
            "two_live_fetches_byte_identical": identical,
            "cross_check": _cross_check(args.snapshot, "fdk", report),
            "conformance_no": conformance.check(ttl, args.refs / NO_SHAPES, "CPSV-AP-NO v1 SHACL"),
            "conformance_eu": conformance.check(ttl, args.refs / EU_SHAPES, "CPSV-AP 3.2.0 SHACL"),
            "reference_commits": {
                "cpsv-ap-no": _git_head(args.refs / "cpsv-ap-no"),
                "eu-cpsv-ap": _git_head(args.refs / "eu-cpsv-ap"),
            },
        },
    )


def finland(args: argparse.Namespace) -> None:
    out = args.work / "ptv"
    fetch = ptv.http_json()
    started = time.perf_counter()
    ids, page_count = ptv.list_ids(fetch, args.limit)
    services, unavailable = ptv.fetch_services(fetch, ids)
    fetched = time.perf_counter()
    rows = ptv.rows_for(services)
    report = model.run(
        rows, ptv.PROFILE, out, "ptv", cli._now(), ptv.QUERY_SHA256, expected_count=len(ids) - len(unavailable)
    )
    built = time.perf_counter()
    # SHACL is slow on large graphs: check a fixed-size sample of the same export.
    sample_dir = args.work / "ptv_sample"
    sample = model.run(
        ptv.rows_for(services[: args.shacl_sample]), ptv.PROFILE, sample_dir, "ptv", cli._now(), ptv.QUERY_SHA256
    )
    records = [json.loads(line) for line in (out / "ptv_services.jsonl").read_text().splitlines()]
    audiences = Counter(a["label"].get("en", a["uri"]) for r in records for a in r["audiences"])
    events = Counter(e["label"].get("en", e["uri"]) for r in records for e in r["events"])
    _save(
        args.results,
        args.name,
        {
            "listed_ids": len(ids),
            "listed_but_not_served": unavailable,
            "mapping_version": ptv.MAPPING_VERSION,
            "report": {k: val for k, val in report.items() if not isinstance(val, list) or len(val) <= 20},
            "api_page_count": page_count,
            "limit": args.limit,
            "source_records_returned": len(services),
            "seconds_fetch": round(fetched - started, 2),
            "seconds_build_and_write": round(built - fetched, 2),
            "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
            "services_from_general_description": sum(
                1 for r in records if ptv.DCT_IS_VERSION_OF in r["other_predicates"]
            ),
            "top_audiences": audiences.most_common(12),
            "top_life_events": events.most_common(12),
            "shacl_sample_services": sample["service_count"],
            "conformance_eu_sample": conformance.check(
                sample_dir / "ptv_services.ttl", args.refs / EU_SHAPES, "CPSV-AP 3.2.0 SHACL"
            ),
            "reference_commits": {"eu-cpsv-ap": _git_head(args.refs / "eu-cpsv-ap")},
        },
    )


def scale(args: argparse.Namespace) -> None:
    """Each test set runs in its own process so that peak memory is measured per run."""
    runs = []
    for size in SCALE_SETS:
        source = args.refs / "fdk-testdata" / "testdata" / f"tjeneste_hendelse-cpsv-testdata-{size}.ttl"
        out = args.work / f"scale_{size}"
        code = (
            "import json,resource,sys,time;"
            f"sys.path.insert(0,{str(HERE.parent)!r});"
            "from pathlib import Path;from public_services import __main__ as cli;"
            "t=time.perf_counter();"
            f"r=cli.run_rdf(Path({str(source)!r}),'fdktest','NO',Path({str(out)!r}),'2026-12-18T00:00:00Z');"
            "r['seconds_total']=round(time.perf_counter()-t,3);"
            "r['peak_rss_mb']=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1);"
            "print(json.dumps({k:x for k,x in r.items() if not isinstance(x,list) or len(x)<=5}))"
        )
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        if done.returncode != 0:
            runs.append({"set": size, "error": done.stderr[-800:]})
            continue
        r = json.loads(done.stdout.strip().splitlines()[-1])
        runs.append(
            {
                "set": size,
                "file_mb": round(source.stat().st_size / 1e6, 1),
                "ok": r["ok"],
                "services": r["service_count"],
                "triples": r["triple_count"],
                "legal_links": r["legal_link_count"],
                "services_with_event": r["services_with_event"],
                "duplicate_ids": len(r.get("duplicate_ids", [])),
                "seconds_parse_rdflib": r["seconds_parse"],
                "seconds_pipeline": r["seconds_pipeline"],
                "ms_pipeline_per_service": round(1000 * r["seconds_pipeline"] / max(r["service_count"], 1), 3),
                "peak_rss_mb": r["peak_rss_mb"],
            }
        )
        print(runs[-1])
    small = args.work / "scale_500" / "fdktest_services.ttl"
    _save(
        args.results,
        "scale",
        {
            "runs": runs,
            "conformance_no_on_500_set": conformance.check(small, args.refs / NO_SHAPES, "CPSV-AP-NO v1 SHACL"),
            "reference_commits": {"fdk-testdata": _git_head(args.refs / "fdk-testdata")},
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("norway", "finland", "scale"))
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--refs", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("/tmp/ogl-lab"))
    parser.add_argument("--snapshot", type=Path, default=Path("data/derived/services"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--shacl-sample", type=int, default=1000)
    parser.add_argument("--name", default="finland", help="Name of the Finnish result file.")
    args = parser.parse_args()
    {"norway": norway, "finland": finland, "scale": scale}[args.step](args)


if __name__ == "__main__":
    main()
