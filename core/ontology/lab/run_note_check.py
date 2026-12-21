"""Do the notes under sections name every act that, by its own marking, changed the section?

    python core/ontology/lab/run_note_check.py --notes DIR --lovtidend DIR --change-links DIR

``--notes`` is the folder ``python -m law_graph_agent.section_notes`` wrote to, ``--lovtidend`` the folder
``python -m lovtidend changes`` wrote to, and ``--change-links`` the folder ``run_change_links.py`` wrote to. Prints
the counts per year of the act and the act and section of each change the note does not name. A manifest that
says ``ok: false`` stops the run.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ogl_ontology.lawchain import notes_against_markings


def _jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--notes", type=Path, required=True)
    parser.add_argument("--lovtidend", type=Path, required=True)
    parser.add_argument("--change-links", type=Path, required=True)
    args = parser.parse_args(argv)
    manifests = (args.notes / "section_notes.manifest.json", args.lovtidend / "law_changes.manifest.json")
    for manifest in manifests:
        if not manifest.exists() or json.loads(manifest.read_text(encoding="utf-8")).get("ok") is not True:
            print(f"error: {manifest} is missing or does not say the run passed its checks (ok: true).", file=sys.stderr)
            return 1
    by_year = json.loads(manifests[1].read_text(encoding="utf-8"))["by_year"]
    record = notes_against_markings(_jsonl(args.notes / "section_amendment_links.jsonl"),
                                    _jsonl(args.change_links / "law_change_links.jsonl"), by_year)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
