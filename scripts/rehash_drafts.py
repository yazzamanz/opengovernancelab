#!/usr/bin/env python3
"""Record the drafts' hashes anew after a change that only took spaces out of the law's text (issue #1530).

    python scripts/rehash_drafts.py --old BUILD --new BUILD

``--old`` is the folder of a build made by ``main`` and ``--new`` one made by the branch, from the same packs and the same
inputs: ``<builds>/<build id>``, the folder that holds ``build.json`` and ``tables/``. The drafts are rewritten where they stand.

Some drafts in ``core/publish/drafts`` are kept under a hash of the words they were written from, and are left out of a build when
those words are others. A hash is recorded anew only when both hold:

* it is the hash of the words as the old build has them, so ``main`` accepts it; and
* the words of the new build differ from those only by spaces taken out before ``.``, ``,``, ``;`` or ``:``.

Nothing else in a line is changed: no text a model wrote, no ``generated_by`` and no ``review_status``. The hashes are
``text_version`` in a proposal, ``sections_sha256`` of a decision sheet, ``rests_on`` of a brief of a coming change, and the
``norwegian`` mark of a law in English, with the ``id`` that is made from the mark. A text beside the laws in English is kept
under the Norwegian words themselves, and follows them on the same terms. Running it again changes nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ogl_publish.decisionsheet import cited_sections, sections_fingerprint
from ogl_publish.english import mark_of
from ogl_publish.modeltext import Sources, fingerprint
from ogl_publish.steps.changetexts import basis_of, checksum, group_of

DRAFTS = Path(__file__).resolve().parents[1] / "core/publish/drafts"
FILES = ("model_drafts.jsonl", "laws_in_english.jsonl")
_MARKS = ".,;:"


def only_spaces_out(old: str, new: str) -> bool:
    """Whether ``new`` is ``old`` with nothing done to it but spaces before a mark taken out."""
    at = 0
    for place, sign in enumerate(old):
        if at < len(new) and new[at] == sign:
            at += 1
        elif not (sign == " " and old[place + 1:place + 2] and old[place + 1] in _MARKS):
            return False
    return at == len(new)


def _same_but_spaces(old: Iterable[str], new: Iterable[str]) -> bool:
    old, new = list(old), list(new)
    return len(old) == len(new) and all(map(only_spaces_out, old, new))


class Words:
    """What the drafts are held against, out of one build folder."""

    def __init__(self, build: Path) -> None:
        self.build = Path(build)
        self.sections = {r["id"]: r for r in self.table("section")}
        self.sources = Sources.of(self.table("document"), self.sections.values())
        self.changes: dict[Any, list[Mapping[str, Any]]] = defaultdict(list)
        for row in self.table("coming_change"):
            self.changes[group_of(row)].append(row)

    def table(self, name: str) -> list[dict[str, Any]]:
        path = self.build / "tables" / f"{name}.jsonl"
        return [json.loads(line) for line in path.read_text("utf-8").split("\n") if line] if path.exists() else []

    def basis(self, group: Any) -> tuple[str, list[str]]:
        """The words a brief rests on, as the step makes them, and the same words apart, one by one."""
        rows = self.changes[group]
        section_text = {r["section_id"]: f"{s['title']}\n{s['text'] or ''}" for r in rows if (s := self.sections.get(r["section_id"] or ""))}
        document_text: dict[str, str] = {}
        if any(r["stands_under"] == "header" for r in rows):
            document_text[group[0]] = "\n".join(f"{s['number']} {s['title']}\n{s['text'] or ''}" for s in sorted(self.sections.values(), key=lambda s: s["ordinal"]) if s["document_id"] == group[0])
        basis = basis_of(rows, section_text, document_text)
        return basis, [word or "" for piece in json.loads(basis) for word in piece]

    def strings(self) -> set[str]:
        """Every text the build shows: each string of each table but the drafts in English themselves."""
        found: set[str] = set()

        def walk(value: Any) -> None:
            if isinstance(value, str):
                found.add(value)
            elif isinstance(value, dict):
                walk(list(value.values()))
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        for path in sorted((self.build / "tables").glob("*.jsonl")):
            if path.stem != "law_in_english":
                walk(self.table(path.stem))
        return found


def recorded(old: Words, new: Words, lines: Mapping[str, list[str]]) -> tuple[dict[str, list[str]], Counter]:
    """The lines of each file with the hashes of the new build, and how many of each kind changed."""
    counts: Counter = Counter()
    versions = {}
    for key, section in old.sections.items():
        now = new.sections.get(key)
        before, after = section["text"] or "", (now or {}).get("text") or ""
        if now and before != after and only_spaces_out(before, after):
            versions[fingerprint(before)] = fingerprint(after)
    marks = {}
    for key, section in old.sections.items():
        if now := new.sections.get(key):
            before, after = mark_of(section["title"], section["text"]), mark_of(now["title"], now["text"])
            if before != after and all(only_spaces_out(section[k] or "", now[k] or "") for k in ("title", "text")):
                marks[before] = after
    shown_before, shown_now = old.strings(), new.strings()
    close = lambda words: re.sub(r" (?=[.,;:])", "", words)
    closed = {close(words): words for words in sorted(shown_now)}

    def replace(line: str, field: str, before: str, after: str) -> str:
        written = f'"{field}": {json.dumps(before, ensure_ascii=False)}'
        if written not in line:
            raise ValueError(f"{field} is not written as this script expects: {line[:120]}")
        return line.replace(written, f'"{field}": {json.dumps(after, ensure_ascii=False)}')

    def proposal(line: str) -> str:
        found = re.sub(r'("text_version": ")([0-9a-f]+)(")', lambda m: m[1] + versions.get(m[2], m[2]) + m[3], line)
        counts["text_version"] += found != line
        return found

    out: dict[str, list[str]] = {}
    for name, held in lines.items():
        taken = {(r.get("about"), r.get("norwegian")) for r in map(json.loads, filter(None, held)) if r.get("kind") == "law_in_english"}
        out[name] = []
        for line in held:
            if not line:
                out[name].append(line)
                continue
            row = json.loads(line)
            kind = row.get("kind")
            if kind == "decision_sheet":
                cited, _ = cited_sections(row, old.sources)
                cited_now, _ = cited_sections(row, new.sources)
                if (row["sections_sha256"] == sections_fingerprint(cited) and cited.keys() == cited_now.keys()
                        and (after := sections_fingerprint(cited_now)) != row["sections_sha256"]
                        and _same_but_spaces((cited[k]["text"] or "" for k in sorted(cited)), (cited_now[k]["text"] or "" for k in sorted(cited)))):
                    line = replace(line, "sections_sha256", row["sections_sha256"], after)
                    counts["sections_sha256"] += 1
            elif kind == "change_brief":
                group = group_of({"document_id": None, **row})
                if group in old.changes and group in new.changes:
                    (basis, words), (basis_now, words_now) = old.basis(group), new.basis(group)
                    if row.get("rests_on") == checksum(basis) and basis != basis_now and _same_but_spaces(words, words_now):
                        line = replace(line, "rests_on", row["rests_on"], checksum(basis_now))
                        counts["rests_on"] += 1
            elif kind == "law_in_english":
                key, after = row["norwegian"], None
                if row["about"] == "law":
                    after = marks.get(key)
                elif key in shown_before and key not in shown_now and (found := closed.get(close(key))) and only_spaces_out(key, found):
                    after = found
                if after and (row["about"], after) not in taken:
                    taken.add((row["about"], after))
                    start = "law-en-" if row["about"] == "law" else "beside-en-"
                    short = (lambda words: words) if row["about"] == "law" else (lambda words: hashlib.sha256(words.encode()).hexdigest()[:12])
                    if row["id"] == start + short(key):
                        line = replace(line, "id", row["id"], start + short(after))
                    line = replace(line, "norwegian", key, after)
                    counts[f"english_{row['about']}"] += 1
            else:
                line = proposal(line)
            out[name].append(line)
    return out, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--old", type=Path, required=True, help="the folder of a build made by main")
    parser.add_argument("--new", type=Path, required=True, help="the folder of a build made by the branch")
    parser.add_argument("--drafts", type=Path, default=DRAFTS, help="the folder of the two files to rewrite")
    args = parser.parse_args(argv)
    lines = {name: (args.drafts / name).read_bytes().decode("utf-8").split("\n") for name in FILES}
    out, counts = recorded(Words(args.old), Words(args.new), lines)
    for name in FILES:
        (args.drafts / name).write_bytes("\n".join(out[name]).encode("utf-8"))
        print(f"{name}: {sum(a != b for a, b in zip(lines[name], out[name], strict=True))} rows changed")
    print(json.dumps(dict(sorted(counts.items()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
