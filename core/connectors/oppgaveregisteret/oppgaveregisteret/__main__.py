"""Command line entry.

    python -m oppgaveregisteret forms --out data/derived/services

Reads every published form in Brønnøysund's Oppgaveregisteret from its open API. Writes
``oppgaveregisteret_forms.jsonl``, ``oppgaveregisteret_legal_links.jsonl`` and
``oppgaveregisteret.manifest.json``. The links file has the shape ``core/ontology/lab/run_asserted.py`` reads.

    python -m oppgaveregisteret check-links oppgaveregisteret_forms.jsonl kor_duties.jsonl

Asks every web address in the files once (KOR's duties have theirs written the same way) and writes those that are not found to ``data/not_found.json`` in this
package. It takes some minutes and is run by hand; a build reads the kept file (see ``links_check``).

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still written, with ``ok: false``);
2 the source could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from . import __version__, forms, links_check

PAGE = 500
LICENCE = {
    "claimed": "NLOD 2.0",
    "evidence": "Brønnøysundregistrene publishes its open data under NLOD; the terms for this API were not read "
                "from a primary page (looked for on 2026-12-19). Confirmation is to be asked for.",
    "attribution": "Brønnøysundregistrene, Oppgaveregisteret",
    "verified": False,
}


class SourceError(RuntimeError):
    pass


def http_json(address: str, timeout: float = 60.0) -> dict:
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-oppgaveregisteret/{__version__}",
                                                       "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8-sig"))
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as error:
        raise SourceError(f"{address} could not be read: {type(error).__name__}: {error}") from error


def fetch(get: Callable[[str], dict] = http_json) -> tuple[list[dict], int, list[str]]:
    """Every form, the total the source states, and the addresses asked for."""
    items, asked, stated = [], [], None
    while stated is None or len(items) < stated:
        address = f"{forms.API}?start={len(items)}&antall={PAGE}"
        asked.append(address)
        page = get(address)
        if not isinstance(page, dict) or not isinstance(page.get("skjema"), list):
            raise SourceError(f"{address} did not answer with a list of forms")
        stated = page.get("maxAntall") if isinstance(page.get("maxAntall"), int) else len(items) + len(page["skjema"])
        if not page["skjema"]:
            break
        items += page["skjema"]
    return items, stated or 0, asked


def run(out: Path, get: Callable[[str], dict] = http_json, retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    items, stated, asked = fetch(get)
    records, links, unreadable = [], [], []
    for item in items:
        if not isinstance(item, dict) or not item.get("guid") or not item.get("navn"):
            unreadable.append(str((item or {}).get("guid")) if isinstance(item, dict) else "?")
            continue
        form, own = forms.build_form(item, retrieved_at, LICENCE["claimed"])
        records.append(form)
        links += own
    records.sort(key=lambda r: r["id"])
    links.sort(key=lambda l: (l["service_id"], l["id"]))
    failures = []
    if len(items) != stated:
        failures.append("count_differs_from_what_the_source_states")
    if unreadable:
        failures.append("forms_without_id_or_name")
    if len({r["id"] for r in records}) != len(records):
        failures.append("duplicate_ids")
    if len({l["id"] for l in links}) != len(links):
        failures.append("duplicate_link_ids")
    if any(not r["owner"]["id"] for r in records):
        failures.append("forms_without_an_owner")
    out.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, rows in (("oppgaveregisteret_forms.jsonl", records), ("oppgaveregisteret_legal_links.jsonl", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    laws = [l for l in links if l["target_kind_as_stated"] == "law"]
    manifest = {
        "connector": "oppgaveregisteret", "connector_version": __version__, "retrieved_at": retrieved_at,
        "source": forms.API, "addresses_requested": asked,
        "forms_stated_by_the_source": stated, "forms": len(records), "forms_not_read": unreadable,
        "owners": len({r["owner"]["id"] for r in records}),
        "forms_by_status": dict(sorted(Counter(r["status_as_written"] for r in records).items())),
        "forms_with_a_legal_link": sum(r["legal_link_count"] > 0 for r in records),
        "legal_links": len(links),
        "legal_links_by_kind": dict(sorted(Counter(l["target_kind_as_stated"] for l in links).items())),
        "legal_links_by_pattern": dict(sorted(Counter(l["pattern"] for l in links).items())),
        "law_links_with_a_section": sum("/§" in (l["target_url"] or "") for l in laws),
        "law_links_without_a_section": sum("/§" not in (l["target_url"] or "") for l in laws),
        "forms_with_hours": sum(r["content"]["hours_per_year"] is not None for r in records),
        "hours_per_year": round(sum(r["content"]["hours_per_year"] or 0 for r in records)),
        "links_whose_reference_may_be_a_span": sum(l["reference_may_be_a_span"] for l in links),
        "links_whose_reference_has_a_span": sum(bool(l["spans_as_written"]) for l in links),
        "links_to_a_section_between_the_ends_of_a_span": sum(l["section_between_the_ends_of_a_span"] for l in links),
        "links_with_a_letter_after_a_space": sum(l["section_with_the_letter_after_a_space"] is not None for l in links),
        "links_whose_reference_has_no_section_sign": sum(l["reference_without_a_section_sign"] for l in links),
        "links_without_a_readable_target": sum(l["target_url"] is None for l in links),
        "what_a_link_is": "What the form states in the register. The Lovdata address is built from the register's date "
                          "code, in the short form lovdata.no/lov/… or lovdata.no/forskrift/…, with the section numbers "
                          "read from its free-text reference; an address the source wrote out is used as "
                          "it is, one link per address. A span of sections gives one link per section from the first to the last. Nothing is checked against the law here; "
                          "ogl_ontology.links.asserted does that.",
        "scope": "Forms that state bodies use to collect information from businesses. Not the services people receive.",
        "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / "oppgaveregisteret.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oppgaveregisteret", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("forms", help="every published form and its stated legal basis")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    links = commands.add_parser("check-links", help="ask every web address in the files once, and keep those that are not found")
    links.add_argument("files", type=Path, nargs="+", help="oppgaveregisteret_forms.jsonl, and kor_duties.jsonl from the kor connector")
    links.add_argument("--out", type=Path, default=links_check.KEPT)
    args = parser.parse_args(argv)
    if args.command == "check-links":
        rows = [json.loads(line) for file in args.files for line in file.read_text("utf-8").splitlines() if line.strip()]
        found = links_check.check((a for r in rows for a in r["web_addresses"]), datetime.now(timezone.utc).strftime("%Y-%m-%d"))
        args.out.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(f"{len(found['not_found'])} of {found['addresses_asked']} addresses are not found")
        return 0
    try:
        manifest = run(args.out, retrieved_at=args.retrieved_at)
    except (SourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("licence", "addresses_requested")}, ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
