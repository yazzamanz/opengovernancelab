"""Count how many of the sections a delegation register calls a duty are on our two lists of kommune duties (issue #594).

    python core/ontology/lab/run_delegation_register_check.py REGISTER.json SERVED.sqlite

REGISTER.json is what one kommune's public page of KF Delegeringsreglement shows, saved by the person who runs this.
SERVED.sqlite is a loaded build. The register is a commercial product: this prints counts and nothing else, and neither
the notes nor the list of sections may be stored in this repository or on the portal. It makes no request.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

SECTION = re.compile(r"§+\s*(\d+(?:\s*-\s*\d+)?(?:\s*[a-zæøå](?![a-zæøå]))?)")
DOCUMENT = re.compile(r"\d{4}-\d{2}-\d{2}(?:-\d+)?")
READ = Path(__file__).with_name("duty_other_words_test") / "ai_reading.json"


def key(number: str) -> str:
    return re.sub(r"\s", "", number).lower()


def says(note: str) -> str:
    """What an editor's note says of a section, by its words. A rough sort: "hjemmel for å delegere plikter" is sorted as a duty."""
    if re.search("plikt", note, re.I):
        return "duty"
    return "power" if re.search(r"myndighet|kompetanse|adgang|kan ", note, re.I) else "other"


def entries(nodes: list[Mapping[str, Any]], address: str = "") -> Iterator[tuple[str, str, str, str]]:
    """Kind, document number, section number and what the note says, for each section shown for a kommune."""
    for node in nodes:
        here = node.get("url") or address
        section, document = SECTION.match(str(node.get("title") or "").strip()), DOCUMENT.search(here)
        if section and document and node.get("showForMunicipality"):
            yield "regulations" if "forskrift" in here else "laws", document[0], key(section[1]), says(re.sub("<[^>]+>", " ", node.get("note") or ""))
        yield from entries(node.get("children") or [], here)


def compare(laws: list[Mapping[str, Any]], sections: Mapping[tuple[str, str], list[str]], listed: set[str], read: set[str]) -> dict[str, dict[str, int]]:
    """Counts per kind and note. A section is on a list, read by the models and left out, never read, or not in the build."""
    found = {(kind, document, number): said for kind, document, number, said in entries(laws)}
    counts: dict[str, Counter[str]] = {}
    for (kind, document, number), said in found.items():
        ids = sections.get((document, number)) or sections.get((document + "-0", number)) or []
        where = ("not_in_build" if not ids else "on_a_list" if listed.intersection(ids) else "read_and_left_out" if read.intersection(ids) else "never_read")
        counts.setdefault(f"{kind}: {said}", Counter())[where] += 1
    return {name: dict(sorted(c.items())) for name, c in sorted(counts.items())}


def main(register: str, served: str) -> None:
    db = sqlite3.connect(f"file:{served}?mode=ro", uri=True)
    sections: dict[tuple[str, str], list[str]] = {}
    for id_, document, number in db.execute("SELECT id, document_id, number FROM section"):
        sections.setdefault((document.partition(":")[2], key(number or "")), []).append(id_)
    listed = {r[0] for table in ("duty_candidate", "more_duty") for r in db.execute(f"SELECT section_id FROM {table}")}
    laws = json.loads(Path(register).read_text("utf-8"))["laws"]
    print(json.dumps(compare(laws, sections, listed, set(json.loads(READ.read_text("utf-8"))["sections"])), indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:3])
