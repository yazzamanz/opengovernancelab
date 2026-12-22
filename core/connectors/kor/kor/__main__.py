"""Command line entry.

    python -m kor duties --out DIR

Reads every published duty in Kommunalt rapporteringsregister from Brønnøysundregistrene's open API (one request), the name of
each body that owns one from Enhetsregisteret (one request per body, about 14, by its organisation number), and the licence
from Brønnøysundregistrene's own entry for the register in Felles datakatalog (one query). Writes ``kor_duties.jsonl``,
``kor_legal_links.jsonl`` and ``kor.manifest.json``. The links file has the shape ``core/ontology/lab/run_asserted.py`` reads.

``licence.verified`` is true only when that entry, read in this run, has Brønnøysundregistrene as its publisher, is about this
register's address, and states NLOD 2.0. When the entry cannot be read or says something else, it is false and the run goes on.

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``);
2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__, duties

PAUSE_SECONDS = 0.2  # between two bodies asked for in Enhetsregisteret
UNIT = "https://data.brreg.no/enhetsregisteret/api/enheter/"
SPARQL = "https://sparql.fellesdatakatalog.digdir.no/"
REGISTER_PAGE = "https://data.brreg.no/kommunalt-rapporteringsregister/oppslag/rapporteringsplikter"
PUBLISHER = "https://organization-catalog.fellesdatakatalog.digdir.no/organizations/974760673"  # Brønnøysundregistrene
NLOD = "http://publications.europa.eu/resource/authority/licence/NLOD_2_0"
LICENCE_QUERY = f"""PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>
SELECT ?dataset ?publisher ?licence WHERE {{
  ?dataset a dcat:Dataset ; dct:publisher ?publisher ; dcat:distribution ?file .
  ?file dcat:accessURL <{REGISTER_PAGE}> ; dct:license ?licence
}}"""


class SourceError(RuntimeError):
    pass


class NotFound(SourceError):
    """The address answers that there is no such thing, which is not the same as not answering."""


def http_json(address: str, timeout: float = 60.0) -> dict:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-kor/{__version__}", "Accept": "application/json, application/sparql-results+json;q=0.9"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8-sig"))
    except urllib.error.HTTPError as error:
        raise (NotFound if error.code in (404, 410) else SourceError)(f"{address}: HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
        raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error


def name_of(number: str, get: Callable[[str], dict], pause: float = 0.0) -> str | None:
    """A body's name in Enhetsregisteret, or None when that register says it has no such body: one that is gone must not stop every build.

    What is not an organisation number (nine digits) is not asked for: it is text from another register, and it would go into an address.
    """
    if not re.fullmatch(r"[0-9]{9}", number):
        return None
    time.sleep(pause)
    try:
        return get(UNIT + number).get("navn")
    except NotFound:
        return None


def read_licence(get: Callable[[str], dict]) -> dict[str, Any]:
    """What the publisher's own entry in Felles datakatalog says about the register's data."""
    said = {"attribution": duties.ATTRIBUTION, "claimed": "NLOD-2.0", "verified": False}
    try:
        rows = get(SPARQL + "?" + urllib.parse.urlencode({"query": LICENCE_QUERY}))["results"]["bindings"]
    except (SourceError, KeyError, TypeError) as error:
        return {**said, "evidence": f"The entry in Felles datakatalog could not be read in this run: {error}"}
    stated = [{name: value["value"] for name, value in row.items()} for row in rows]
    own = [row for row in stated if row.get("publisher") == PUBLISHER]
    if own and all(row.get("licence") == NLOD for row in own):
        return {**said, "verified": True, "evidence": f"Brønnøysundregistrene's own entry for the register in Felles datakatalog ({own[0]['dataset']}) states {NLOD} for {REGISTER_PAGE}."}
    return {**said, "claimed": None, "evidence": f"No entry by Brønnøysundregistrene that states NLOD 2.0 for the register was found. Found: {stated}"}


def run(out: Path, get: Callable[[str], dict] = http_json, retrieved_at: str | None = None, pause: float = 0.0) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items = (get(duties.API).get("_embedded") or {}).get("rapporteringsplikter")
    if not isinstance(items, list):
        raise SourceError(f"{duties.API} did not answer with a list of duties")
    readable = [i for i in items if isinstance(i, dict) and i.get("uuid") and i.get("navn")]
    names = {number: name_of(number, get, pause) for number in sorted({duties.owner_number(i) for i in readable} - {None})}
    licence = read_licence(get)
    records, links = [], []
    for item in readable:
        duty, own = duties.build_duty(item, names.get(duties.owner_number(item)), retrieved_at, licence)
        records.append(duty)
        links += own
    records.sort(key=lambda r: r["id"])
    links.sort(key=lambda l: (l["service_id"], l["id"]))
    failures = []
    if not items:
        failures.append("the_register_is_empty")
    if len(readable) != len(items):
        failures.append("duties_without_id_or_name")
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    if len({l["id"] for l in links}) != len(links):
        failures.append("duplicate_link_ids")
    if any(not r["owner"]["id"] for r in records):
        failures.append("duties_without_an_owner")
    if names and not any(names.values()):
        failures.append("no_owner_found_in_enhetsregisteret")   # one body can be gone; all of them means that the lookup does not work
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, rows in (("kor_duties.jsonl", records), ("kor_legal_links.jsonl", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "kor", "connector_version": __version__, "retrieved_at": retrieved_at, "source": duties.API,
        "duties": len(records), "owners": dict(Counter(r["owner"]["name"] or r["owner"]["id"] or "not stated" for r in records).most_common()),
        "owners_not_found_in_enhetsregisteret": sorted(number for number, name in names.items() if not name),
        "approved_first": min((r["approved_on"] for r in records if r["approved_on"]), default=None),
        "approved_last": max((r["approved_on"] for r in records if r["approved_on"]), default=None),
        "legal_links": len(links), "legal_links_by_kind": dict(sorted(Counter(l["target_kind_as_stated"] for l in links).items())),
        "links_with_a_section": sum("/§" in (l["target_url"] or "") for l in links),
        "duties_that_state_no_law": sum(r["legal_link_count"] == 0 for r in records),
        "duties_that_state_a_section": len({l["service_id"] for l in links if "/§" in (l["target_url"] or "")}),
        "what_a_link_is": "What the register states. The Lovdata address is built from its date code and the section numbers read from its free text. "
                          "Nothing is checked against the law here; ogl_ontology.links.asserted does that.",
        "licence": licence, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / "kor.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kor", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("duties", help="every published reporting duty and its stated legal basis")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    try:
        manifest = run(args.out, retrieved_at=args.retrieved_at, pause=PAUSE_SECONDS)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
