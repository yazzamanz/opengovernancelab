"""Rebuild ``public_services/reference/no_current_laws.json`` from Lovdata's pack.

    python lab/build_law_reference.py gjeldende-lover.tar.bz2 2026-12-16T02:31:00Z OUT.json

The pack is https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2;
its ``lastModified`` is in https://api.lovdata.no/v1/publicData/list. Only the
law id, the ELI, the title and the short title stated in each document header
are kept, no law text. The titles let ``ogl_ontology.ids.resolve_legal_ref``
read a citation by a law's name (issue #253).
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import tarfile
from pathlib import Path

PACK_URL = "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"
DOKID = re.compile(r'<dd class="dokid">NL/lov/([^<]+)</dd>')
ELI = re.compile(r'<dd class="eli">([^<]+)</dd>')
TITLE = re.compile(r'<dd class="title">(.*?)</dd>', re.DOTALL)
SHORT_TITLE = re.compile(r'<dd class="titleShort">(.*?)</dd>', re.DOTALL)


def _text(match: re.Match[str] | None) -> str | None:
    """The header field as plain text: tags dropped, entities read, one space between words."""
    if not match:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", "", match.group(1)))
    return re.sub(r"\s+", " ", text).strip() or None


def build(pack: Path, last_modified: str) -> dict:
    laws: dict[str, str | None] = {}
    names: dict[str, dict[str, str | None]] = {}
    members = 0
    with tarfile.open(pack) as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            members += 1
            head = archive.extractfile(member).read(8000).decode("utf-8", "replace")
            dokid, eli = DOKID.search(head), ELI.search(head)
            if dokid:
                laws[dokid.group(1)] = "https://lovdata.no" + eli.group(1) if eli else None
                names[dokid.group(1)] = {"title": _text(TITLE.search(head)), "short_title": _text(SHORT_TITLE.search(head))}
    return {
        "source": PACK_URL,
        "licence": "NLOD-2.0",
        "pack_sha256": hashlib.sha256(pack.read_bytes()).hexdigest(),
        "pack_last_modified": last_modified,
        "member_count": members,
        "law_count": len(laws),
        "laws": dict(sorted(laws.items())),
        "names": dict(sorted(names.items())),
    }


if __name__ == "__main__":
    pack, last_modified, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    out.write_text(json.dumps(build(pack, last_modified), ensure_ascii=False, indent=0, sort_keys=True), "utf-8")
    print(f"wrote {out}")
