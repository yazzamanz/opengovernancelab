"""Command line entry.

    python -m lovtidend origin --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 \\
        --out data/derived/lovtidend

The packs are Lovdata's open ones, fetched beforehand from
``https://api.lovdata.no/v1/publicData/get/{file name}``. Writes ``law_origin.jsonl``,
``law_decision_links.jsonl`` and ``law_origin.manifest.json``.

    python -m lovtidend changes --pack … --pack … --out data/derived/lovtidend

reads the markings Lovdata puts in an amending act on each change it makes, and writes ``law_changes.jsonl``
and ``law_changes.manifest.json``. From the same files it writes ``law_lengths.jsonl``: how long each section of a law was
when it was announced, and how long the new wording is where an act changes one.

    python -m lovtidend local --pack lovtidend-avd2-2001-2025.tar.bz2 --pack lovtidend-avd2-2026.tar.bz2 \\
        --out data/derived/lovtidend

reads Norsk Lovtidend avd. II, the local regulations, and writes ``local_regulations.jsonl`` and
``local_regulations.manifest.json``: one record per regulation, with the legal basis its header lists.

    python -m lovtidend in-force --pack … --pack … --out data/derived/lovtidend

reads the regulations that set a law in force, and writes ``in_force_decrees.jsonl`` and ``in_force_decrees.manifest.json``.

    python -m lovtidend repeals --pack … --pack … --out data/derived/lovtidend

reads which laws and regulations each act says it repeals whole, and writes ``repeals.jsonl`` and ``repeals.manifest.json``.
From the same files it writes ``announcements.jsonl``: the day each act was announced, and what it says takes effect at once ("trer i kraft straks").

Exit codes: 0 all hard checks pass; 1 a hard check failed (files are still
written, with ``ok: false``); 2 a pack could not be read (nothing is written).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tarfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, changes, inforce, lengths, local, records, repeals

STAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
LICENCE = {
    "claimed": "NLOD 2.0",
    "evidence": "This project's contract records NLOD 2.0 for Lovdata's open packs. The page that describes the "
                "Lovtidend series, https://api.lovdata.no/publicData, was read on 2026-12-19 and its text names no "
                "licence. The laws themselves are documents from a public authority (åndsverkloven § 14).",
    "attribution": "Kilde: Lovdata, Norsk Lovtidend",
    "verified": False,
}
NOT_COVERED = ("Laws announced before 2001 are not in the packs. The connector does not ask Stortinget whether a "
               "law decision exists; stortinget_publication_id is built the way Stortinget numbers them.")


def run(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    laws, pack_facts = [], []
    for pack in packs:
        try:
            built, facts = records.build(pack, retrieved_at)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        laws += built
        pack_facts.append(facts)
    laws.sort(key=lambda r: r["id"])
    links = records.links(laws)
    ids = Counter(r["id"] for r in laws)
    without_line = [r["id"] for r in laws if not r["origin_text"]]
    without_decision = [r["id"] for r in laws if r["origin_text"] and not r["law_decisions"]]
    without_session = [r["id"] for r in laws if any(d["stortinget_publication_id"] is None for d in r["law_decisions"])]
    failures = []
    if not laws:
        failures.append("no_laws")
    if any(count > 1 for count in ids.values()):
        failures.append("duplicate_ids")
    if without_line:
        failures.append("law_without_origin_line")
    if without_decision:
        failures.append("law_without_law_decision")
    if without_session:
        failures.append("law_decision_without_session")
    by_year: dict[str, Counter] = {}
    for record in laws:
        slot = by_year.setdefault(record["law"][4:8], Counter())
        slot["laws"] += 1
        for kind in {c["kind"] for c in record["citations"]}:
            slot[f"with_{kind}"] += 1
    outputs = {}
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("law_origin.jsonl", laws), ("law_decision_links.jsonl", links)):
        body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
        (out / name).write_bytes(body)
        outputs[name] = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "laws": len(laws), "law_decision_links": len(links),
        "citations_by_kind": dict(sorted(Counter(c["kind"] for r in laws for c in r["citations"]).items())),
        "laws_by_year": {year: dict(sorted(counts.items())) for year, counts in sorted(by_year.items())},
        "laws_with_more_than_one_law_decision": [r["id"] for r in laws if len(r["law_decisions"]) > 1],
        "law_decisions_with_an_inherited_session": [r["id"] for r in laws if any(d["session_inherited"] for d in r["law_decisions"])],
        "laws_without_origin_line": without_line, "laws_without_law_decision": without_decision,
        "law_decisions_without_session": without_session,
        "law_files_whose_header_id_says_regulation": [r["id"] for r in laws if r["header_says_regulation"]],
        "not_read": [{"law": r["id"], "text": text} for r in laws for text in r["not_read"]],
        "laws_without_a_named_proposer": sum(r["proposed_by"] is None for r in laws),
        "the_link_is": "asserted by Lovdata in the law's header (miscInformation)",
        "not_covered": NOT_COVERED, "licence": LICENCE, "outputs": outputs, "failures": failures, "ok": not failures,
    }
    (out / "law_origin.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_changes(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    rows, pack_facts, not_read, spaced, long = [], [], [], [], []
    by_year: dict[str, Counter] = {}
    attributes = items = 0
    for pack in packs:
        try:
            checksum = records.sha256_of(pack)
            law_files = 0
            for name, markup in changes.acts_in(pack):
                law_files += 1
                legacy = records._FIELDS["legacyID"].search(markup[: records.HEADER_BYTES])
                found = records._LEGACY_RE.match(records._text(legacy.group(1)) or "") if legacy else None
                if found is None:
                    raise records.PackError(f"{name} has no legacyID of the form LOV-YYYY-MM-DD-N")
                act = records.law_id(found.group(2), found.group(3))
                provenance = {"source": "lovdata", "source_url": records.SOURCE_URL.format(name=pack.name), "pack": pack.name,
                              "pack_sha256": checksum, "file": name, "licence": LICENCE["claimed"],
                              "attribution": LICENCE["attribution"], "retrieved_at": retrieved_at}
                built, facts = changes.read_act(act, name, markup, provenance)
                rows += built
                head = markup[: records.HEADER_BYTES]
                title, in_force = (records._text(m.group(1)) if (m := records._FIELDS[field].search(head)) else None for field in ("title", "dateInForce"))
                long.append({**lengths.read_act(act, title, in_force, markup), "provenance": provenance})
                not_read += facts["not_read"]
                spaced += [{"file": name, "value": value} for value in facts["values_with_surrounding_space"]]
                attributes += facts["attributes"]
                items += facts["items"]
                slot = by_year.setdefault(act[4:8], Counter())
                slot["laws"] += 1
                slot["laws_that_list_documents_they_change"] += bool(facts["listed_documents"])
                slot["laws_with_change_markings"] += bool(facts["attributes"])
                slot["changes_read"] += len(built)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        pack_facts.append({"file": pack.name, "source_url": records.SOURCE_URL.format(name=pack.name), "sha256": checksum,
                           "bytes": pack.stat().st_size, "law_files": law_files})
    rows.sort(key=lambda r: (r["act"], r["id"]))
    # A marking that names a document the act's own header does not list. It is in the source; the record is kept
    # and flagged, and the layer above writes no link for it.
    outside = [{"id": r["id"], "act": r["act"], "path": r["path"], "file": r["provenance"]["file"]}
               for r in rows if not r["document_in_the_acts_list"]]
    failures = []
    if len({r["id"] for r in rows}) != len(rows):
        failures.append("duplicate_ids")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    (out / "law_changes.jsonl").write_bytes(body)
    # How long the sections were and are made (lengths.py): from the same files, read in the same pass, so it stands beside the changes.
    long.sort(key=lambda r: r["law"])
    length_body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in long).encode()
    (out / "law_lengths.jsonl").write_bytes(length_body)
    marked = [year for year, counts in sorted(by_year.items()) if counts["laws_with_change_markings"]]
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "how_it_is_counted": "attributes are the data-…-part attributes in the files; items are the space-separated "
                             "entries in them; changes are the items that could be read, one record each. A move is "
                             "one item and one record with both ends.",
        "attributes": attributes, "items": items, "changes": len(rows),
        "changes_by_kind": dict(sorted(Counter(r["change"] for r in rows).items())),
        "changes_by_unit": dict(sorted(Counter(str(r["unit_kind"]) for r in rows).items())),
        "acts_with_changes": len({r["act"] for r in rows}), "documents_changed": len({r["document"] for r in rows}),
        "items_not_read": not_read, "items_not_read_count": len(not_read),
        "values_with_surrounding_space": spaced,
        "changes_to_a_document_the_act_does_not_list": outside,
        "by_year": {year: dict(sorted(counts.items())) for year, counts in sorted(by_year.items())},
        "first_year_with_markings": marked[0] if marked else None,
        "coverage_note": "An act without markings has not thereby changed nothing. Lovdata marks changes this way "
                         "from 2022 on, and for most acts only from 2024 on. The absence of a record is not the "
                         "absence of a change.",
        "format_note": "Lovdata does not document the format. Only the shapes named in lovtidend/changes.py are read.",
        "licence": LICENCE, "outputs": {"law_changes.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)},
                                          "law_lengths.jsonl": {"sha256": hashlib.sha256(length_body).hexdigest(), "bytes": len(length_body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "law_changes.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


LOCAL_NOT_COVERED = ("Local regulations announced before 2001 are not in the packs. The packs give no kommune number; the "
                     "kommune is named only as the header's \"Gjelder for\" names it. A regulation that is not in the "
                     "pack of this year is not thereby repealed: the packs hold regulations as they were announced.")


def run_local(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    rows, pack_facts = [], []
    for pack in packs:
        try:
            built, facts = local.build(pack, retrieved_at, LICENCE)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        rows += built
        pack_facts.append(facts)
    rows.sort(key=lambda r: r["id"])
    ids = Counter(r["id"] for r in rows)
    bases = [b for r in rows for b in r["legal_basis"]]
    failures = []
    if not rows:
        failures.append("no_regulations")
    if any(count > 1 for count in ids.values()):
        failures.append("duplicate_ids")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    (out / "local_regulations.jsonl").write_bytes(body)
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "regulations": len(rows), "duplicate_ids": sorted(i for i, n in ids.items() if n > 1),
        "regulations_by_year": dict(sorted(Counter(r["date"][:4] for r in rows).items())),
        "by_issuer_level": dict(sorted(Counter(str(r["issuer_level"]) for r in rows).items())),
        "with_an_issuer_read": sum(1 for r in rows if r["issued_by"]),
        "with_one_kommune_named": sum(1 for r in rows if r["kommune_name"]),
        "without_legal_basis_links": sum(1 for r in rows if not r["legal_basis"]),
        "legal_basis_links": len(bases), "legal_basis_links_to_a_section": sum(1 for b in bases if b["section_number"]),
        "legal_basis_links_not_read": sorted({b["href"] for b in bases if not b["read"]}),
        "how_the_issuer_is_read": "the words after \"Fastsatt av\" (or \"Fastsett av\", \"Vedtatt av\") up to the first date in the "
                                  "header's line; the level only when those words name a body of a kommune or fylkeskommune, and no body of the state before it",
        "not_covered": LOCAL_NOT_COVERED, "licence": LICENCE,
        "outputs": {"local_regulations.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "local_regulations.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_in_force(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    decrees, left_out, pack_facts = [], [], []
    for pack in packs:
        try:
            built, aside, facts = inforce.build(pack, retrieved_at)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        decrees += built
        left_out += aside
        pack_facts.append(facts)
    decrees.sort(key=lambda r: r["id"])
    failures = []
    if not decrees:
        failures.append("no_decrees")
    if len({r["id"] for r in decrees}) != len(decrees):
        failures.append("duplicate_ids")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in decrees).encode()
    (out / "in_force_decrees.jsonl").write_bytes(body)
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "decrees": len(decrees), "decrees_by_kind": dict(sorted(Counter(r["kind"] for r in decrees).items())),
        "decrees_in_part": sum(r["in_part"] for r in decrees), "laws": len({law for r in decrees for law in r["laws"]}),
        "decrees_without_a_date": [r["id"] for r in decrees if not r["dates"]],
        "left_out": left_out,
        "coverage_note": "Found by title. A decree that names its law without date and number is not found, and which sections a "
                         "decree sets in force is not read. A law without a record here is not thereby not in force.",
        "licence": LICENCE, "outputs": {"in_force_decrees.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "in_force_decrees.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def run_repeals(out: Path, packs: list[Path], retrieved_at: str | None = None) -> dict:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime(STAMP_FORMAT)
    rows, pack_facts, announced = [], [], []
    for pack in packs:
        try:
            built, facts = repeals.build(pack, retrieved_at, announced)
        except (tarfile.TarError, EOFError) as error:
            raise records.PackError(f"{pack} is not a readable pack: {type(error).__name__}: {error}") from error
        rows += built
        pack_facts.append(facts)
    rows.sort(key=lambda r: (r["act"], r["document"]))
    failures = []
    if not rows:
        failures.append("no_repeals")
    if len({r["id"] for r in rows}) != len(rows):
        failures.append("duplicate_ids")
    if any(f["files_without_a_readable_id"] for f in pack_facts):
        failures.append("file_without_a_readable_id")
    out.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    (out / "repeals.jsonl").write_bytes(body)
    # The same act can stand in two files. When they do not say the same, neither is used.
    acts: dict[str, dict] = {}
    for record in announced:
        if acts.setdefault(record["act"], record) != record:
            acts[record["act"]] = {**record, "announced": None, "at_once": []}
    announced_body = "".join(json.dumps(acts[act], ensure_ascii=False, sort_keys=True) + "\n" for act in sorted(acts)).encode()
    (out / "announcements.jsonl").write_bytes(announced_body)
    manifest = {
        "connector": "lovtidend", "connector_version": __version__, "retrieved_at": retrieved_at, "packs": pack_facts,
        "repeals": len(rows), "documents_repealed": len({r["document"] for r in rows}), "acts": len({r["act"] for r in rows}),
        "by_how": dict(sorted(Counter(r["how"] for r in rows).items())),
        "announcements": len(acts), "acts_that_say_at_once": sum(bool(r["at_once"]) for r in acts.values()),
        "coverage_note": "Read from Lovdata's markings and from the words of each act. A document without a record is not thereby in force, and a "
                         "record does not say that the repeal has taken effect. The packs begin in 2001.",
        "licence": LICENCE, "outputs": {"repeals.jsonl": {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)},
                                          "announcements.jsonl": {"sha256": hashlib.sha256(announced_body).hexdigest(), "bytes": len(announced_body)}},
        "failures": failures, "ok": not failures,
    }
    (out / "repeals.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lovtidend", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("origin", help="the origin line of every law in the packs")
    one.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. I pack; give it once per pack")
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--retrieved-at")
    two = commands.add_parser("changes", help="which parts of which laws each act changes, from Lovdata's markings")
    two.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. I pack; give it once per pack")
    two.add_argument("--out", type=Path, required=True)
    two.add_argument("--retrieved-at")
    three = commands.add_parser("local", help="the local regulations of Lovtidend avd. II, with the legal basis each header lists")
    three.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. II pack; give it once per pack")
    three.add_argument("--out", type=Path, required=True)
    three.add_argument("--retrieved-at")
    decrees = commands.add_parser("in-force", help="the regulations that set a law in force, with their dates")
    decrees.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. I pack; give it once per pack")
    decrees.add_argument("--out", type=Path, required=True)
    decrees.add_argument("--retrieved-at")
    whole = commands.add_parser("repeals", help="which laws and regulations each act says it repeals whole")
    whole.add_argument("--pack", type=Path, action="append", required=True, help="a Lovtidend avd. I pack; give it once per pack")
    whole.add_argument("--out", type=Path, required=True)
    whole.add_argument("--retrieved-at")
    args = parser.parse_args(argv)
    command = {"origin": run, "changes": run_changes, "in-force": run_in_force, "repeals": run_repeals, "local": run_local}[args.command]
    try:
        manifest = command(args.out, args.pack, args.retrieved_at)
    except (records.PackError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("licence", "laws_by_year", "by_year", "regulations_by_year", "legal_basis_links_not_read")},
                     ensure_ascii=False, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
