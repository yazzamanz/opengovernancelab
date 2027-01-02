"""Rebuild ``public_services/reference/no_current_laws.json`` and ``no_current_regulations.json`` from Lovdata's packs.

    python lab/build_law_reference.py gjeldende-lover.tar.bz2 2026-12-16T02:31:00Z OUT.json
    python lab/build_law_reference.py --regulations gjeldende-sentrale-forskrifter.tar.bz2 2026-12-19T02:31:00Z OUT.json

The pack is https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2;
its ``lastModified`` is in https://api.lovdata.no/v1/publicData/list. Only the
law id, the ELI, the title and the short title stated in each document header
are kept, no law text. The titles let ``ogl_ontology.ids.resolve_legal_ref``
read a citation by a law's name (issue #253). For the regulations only the id, the title and the short title are kept,
for the same use (issue #319).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

from ogl_ontology.ids.pack import SHORT_TITLE, TITLE, heads, laws_of_pack, text_of

PACK_URL = "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"
REGULATIONS_URL = "https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2"
# The folder differs: SF (central regulations), DEL (delegations), INS (instructions), STV (resolutions of Stortinget).
REGULATION_DOKID = re.compile(r'<dd class="dokid">[A-Z]{2,5}/forskrift/([^<]+)</dd>')


def _pack(pack: Path, url: str, last_modified: str, members: int) -> dict:
    return {
        "source": url,
        "licence": "NLOD-2.0",
        "pack_sha256": hashlib.sha256(pack.read_bytes()).hexdigest(),
        "pack_last_modified": last_modified,
        "member_count": members,
    }


def build(pack: Path, last_modified: str) -> dict:
    laws, names = laws_of_pack(pack)
    with tarfile.open(pack) as archive:
        members = sum(member.isfile() for member in archive)
    return {**_pack(pack, PACK_URL, last_modified, members), "law_count": len(laws),
            "laws": dict(sorted(laws.items())), "names": dict(sorted(names.items()))}


def build_regulations(pack: Path, last_modified: str) -> dict:
    """``names`` is ``lov_id -> [title, short_title]``, one regulation to a line in the file."""
    names: dict[str, list[str | None]] = {}
    members = 0
    for head in heads(pack):
        members += 1
        if dokid := REGULATION_DOKID.search(head):
            names[dokid.group(1)] = [text_of(TITLE.search(head)), text_of(SHORT_TITLE.search(head))]
    return {**_pack(pack, REGULATIONS_URL, last_modified, members), "regulation_count": len(names), "names": dict(sorted(names.items()))}


def write_regulations(record: dict, out: Path) -> None:
    head = json.dumps({k: v for k, v in record.items() if k != "names"}, ensure_ascii=False, indent=0, sort_keys=True)
    rows = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in record["names"].items())
    out.write_text(head.removesuffix("\n}") + ',\n"names": {\n' + rows + "\n}\n}\n", "utf-8")


if __name__ == "__main__":
    arguments = [a for a in sys.argv[1:] if a != "--regulations"]
    pack, last_modified, out = Path(arguments[0]), arguments[1], Path(arguments[2])
    if "--regulations" in sys.argv:
        write_regulations(build_regulations(pack, last_modified), out)
    else:
        out.write_text(json.dumps(build(pack, last_modified), ensure_ascii=False, indent=0, sort_keys=True), "utf-8")
    print(f"wrote {out}")
