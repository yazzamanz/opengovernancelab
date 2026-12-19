"""Command line entry.

    python -m altinn_resources resources --out data/derived/services [--fdk FDK/fdk_services.jsonl]

Reads Altinn's resource registry in one request, and Enhetsregisteret once per owner. Writes
``altinn_resources.jsonl`` and ``altinn_resources.manifest.json``. With ``--fdk`` the manifest also sets the
registry against the services Felles datakatalog has harvested from it.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``);
2 a source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__, resources

PAUSE_SECONDS = 0.2
MAX_UNITS_ABOVE = 6
LICENCE = {
    "claimed": None,
    "evidence": "No licence for the resource registry's content was found on a primary page (looked for on 2026-12-19). "
                "Enhetsregisteret is published by Brønnøysundregistrene under NLOD; that claim is not verified here either.",
    "attribution": "Digitaliseringsdirektoratet, Altinn ressursregister; Brønnøysundregistrene, Enhetsregisteret",
    "verified": False,
}


class SourceError(RuntimeError):
    pass


class NotFound(SourceError):
    pass


def http_json(address: str, timeout: float = 90.0) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-altinn-resources/{__version__}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8-sig"))
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            raise NotFound(f"{address}: HTTP {error.code}") from error
        raise SourceError(f"{address} could not be read: HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
        raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error


def owner_levels(orgnrs: list[str], get: Callable[[str], Any], pause: float = PAUSE_SECONDS) -> dict[str, dict[str, Any]]:
    """The level of each owner, from Enhetsregisteret. An owner the register does not have is said to be missing."""
    out: dict[str, dict[str, Any]] = {}
    units: dict[str, Any] = {}
    for orgnr in orgnrs:
        try:
            unit = get(f"{resources.ENHET_API}/{orgnr}")
        except NotFound:
            out[orgnr] = resources.level_of(None)
            continue
        # The units above it, nearest first. A unit Enhetsregisteret does not have ends the chain.
        parents, above = [], unit.get("overordnetEnhet")
        while above and len(parents) < MAX_UNITS_ABOVE:
            if above not in units:
                try:
                    units[above] = get(f"{resources.ENHET_API}/{above}")
                except NotFound:
                    units[above] = None
                if pause:
                    time.sleep(pause)
            if not units[above]:
                break
            parents.append(units[above])
            above = units[above].get("overordnetEnhet")
        out[orgnr] = resources.level_of(unit, parents)
        if pause:
            time.sleep(pause)
    return out


def run(out: Path, get: Callable[[str], Any] = http_json, retrieved_at: str | None = None, fdk: Path | None = None, pause: float = PAUSE_SECONDS) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = get(resources.API)
    if not isinstance(items, list):
        raise SourceError(f"{resources.API} did not answer with a list of resources")
    readable = [i for i in items if isinstance(i, dict) and i.get("identifier")]
    orgnrs = sorted({str((i.get("hasCompetentAuthority") or {}).get("organization") or "").strip() for i in readable} - {""})
    not_orgnr = [o for o in orgnrs if not (o.isdigit() and len(o) == 9)]
    levels = owner_levels([o for o in orgnrs if o not in not_orgnr], get, pause)
    records = sorted((resources.build_resource(i, levels, retrieved_at, LICENCE["claimed"]) for i in readable), key=lambda r: r["id"])
    failures = []
    if not records:
        failures.append("no_resources")
    if len(readable) != len(items):
        failures.append("resources_without_an_identifier")
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    without_level = [r for r in records if r["level"] is None]
    local = [r for r in records if r["level"] in ("kommune", "fylkeskommune", "interkommunalt", "kommunal_sektor", "kommunalt_eid_virksomhet")]
    manifest = {
        "connector": "altinn_resources", "connector_version": __version__, "retrieved_at": retrieved_at,
        "source": resources.API, "level_source": resources.ENHET_API,
        "resources_in_the_answer": len(items), "resources": len(records),
        # An owner is an organisation number. The registry also gives each a short code, and writes some in two ways ("hb", "HB").
        "owners": len(orgnrs) - len(not_orgnr), "owner_codes": len({str(r["owner"]["orgcode"]) for r in records}),
        "owner_codes_without_an_organisation_number": sorted({str(r["owner"]["orgcode"]) for r in records if not r["owner"]["id"]}),
        "owners_looked_up": len(levels),
        "resources_whose_owner_name_says_test": sum(r["owner_name_says_test"] for r in records),
        "owners_whose_name_says_test": sorted({json.dumps([r["owner"]["id"], r["owner"]["orgcode"]]) for r in records if r["owner_name_says_test"]}),
        "owners_not_found_in_enhetsregisteret": sorted(o for o, level in levels.items() if level["basis"] == "not_found_in_enhetsregisteret"),
        "owners_the_rule_cannot_place": sorted(o for o, level in levels.items() if level["basis"] == "form_and_sector_do_not_say"),
        "by_resource_type": dict(sorted(Counter(str(r["resource_type"]) for r in records).items())),
        "by_status": dict(sorted(Counter(str(r["status_as_written"]) for r in records).items())),
        "by_level": dict(sorted(Counter(str(r["level"]) for r in records).items())),
        "by_level_basis": dict(sorted(Counter(r["level_basis"] for r in records).items())),
        "owners_by_level": dict(sorted(Counter(str(level["level"]) for level in levels.values()).items())),
        "resources_without_a_level": len(without_level),
        "owners_of_resources_without_a_level": sorted({json.dumps([r["owner"]["id"], r["owner"]["orgcode"]]) for r in without_level}),
        "resources_of_local_government": len(local),
        "resources_of_local_government_by_type": dict(sorted(Counter(str(r["resource_type"]) for r in local).items())),
        "what_a_resource_is": "What access in Altinn is given to: an app or form, a message box, a data interface, a consent. Most are not services people receive.",
        "what_level_is": "Read from Enhetsregisteret for the owner's organisation number: its own organisation form or administration sector, then the same for the units above it, "
                         "then a sector that says who owns an undertaking. Null when none of these says: a private company or an association is not placed. "
                         "kommunal_sektor is the local sector without a form that tells kommune from fylkeskommune. Nothing is read from names.",
        "licence": LICENCE, "outputs": {"altinn_resources.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    if fdk is not None:
        uris = {json.loads(line)["uri"] for line in fdk.open(encoding="utf-8")}
        from_registry = {u for u in uris if u.startswith(resources.FDK_URI)}
        ours = {r["uri_in_felles_datakatalog"] for r in records}
        manifest["against_felles_datakatalog"] = {
            "file": fdk.name, "services_in_the_catalogue": len(uris), "of_them_from_this_registry": len(from_registry),
            "in_both": len(from_registry & ours), "in_the_catalogue_and_not_in_the_registry": len(from_registry - ours),
            "in_the_registry_and_not_in_the_catalogue": len(ours - from_registry),
            "in_the_registry_and_not_in_the_catalogue_by_type": dict(sorted(Counter(str(r["resource_type"]) for r in records if r["uri_in_felles_datakatalog"] not in from_registry).items())),
            "note": "The two were not fetched at the same time, so a resource registered or removed in between shows as a difference.",
        }
    out.mkdir(parents=True, exist_ok=True)
    (out / "altinn_resources.jsonl").write_bytes(body)
    (out / "altinn_resources.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="altinn_resources", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("resources", help="every resource in the registry, with the level of its owner")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--fdk", type=Path, help="fdk_services.jsonl, to set the registry against the catalogue")
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, retrieved_at=args.retrieved_at, fdk=args.fdk)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k != "licence"}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
