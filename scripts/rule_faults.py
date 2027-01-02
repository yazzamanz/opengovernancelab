#!/usr/bin/env python3
"""The list of possible faults in the rules (``core/publish/drafts/rule_faults.jsonl``): add one, read the sources again, close one.

    python scripts/rule_faults.py template                                 an empty finding to fill in, with what each field is
    python scripts/rule_faults.py add finding.json --packs FOLDER          check its proof and put it on the list
    python scripts/rule_faults.py check --packs FOLDER                     which findings have had their words changed, and which sources must be opened by hand
    python scripts/rule_faults.py close ID --how fixed --now "…" --source https://… --why "…" --packs FOLDER
    python scripts/rule_faults.py close ID … --now-in forskrift:2026-12-18-3069   the whole text is repealed or has run out: the words are in the act that says so
    python scripts/rule_faults.py read-again ID [ID …] [--on 2027-01-04]   a source outside Lovdata was opened that day, and the words still stand

FOLDER holds Lovdata's two open packs of current law, ``gjeldende-lover.tar.bz2`` and ``gjeldende-sentrale-forskrifter.tar.bz2``, from
https://api.lovdata.no/v1/publicData/get/. ``--now-in`` also looks in the packs of Norsk Lovtidend (``lovtidend-avd1-*.tar.bz2``) when
they lie there, because an act that only repeals another is not in the packs of current law. Nothing is fetched here and no page of lovdata.no is asked for. The same rules as the
build's are used (``ogl_publish.rulefaults``), so a line that is let in here does not stop the build.

The weekly run is ``check``, then a person or an AI session reads every text that has changed and either closes the finding with the
new words or leaves it. A finding is never closed because its words are gone: the text may have moved, or changed in another way.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tarfile
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from lxml import html

from ogl_publish.rulefaults import BASES, CLOSED, HARMS, KIND, TYPES, line_id, place_key, shape_faults, stands_in

LIST = Path(__file__).resolve().parents[1] / "core/publish/drafts/rule_faults.jsonl"
PACKS = {"law": "gjeldende-lover.tar.bz2", "forskrift": "gjeldende-sentrale-forskrifter.tar.bz2"}
NOT_THE_TEXT = {"changesToParent", "document-change", "futureLegalArticle", "footnotereference", "footnote", "footnotes"}  # notes on changes, wording not in force yet, and Lovdata's footnotes
TEMPLATE = {
    "type": " | ".join(TYPES), "weight": "1 (can lead to a wrong answer or act), 2 (sends the reader wrong or leaves a doubt) or 3 (tidying)", "basis": " | ".join(BASES),
    "harm": {"kind": " | ".join(HARMS) + " (only with weight 1; leave harm out when you do not know)", "sorted_on": "YYYY-MM-DD", "generated_by": {"model": "Claude Opus", "version": "5.6"}},
    "mentions_kommune": False,
    "where": {"document_id": "law:2008-06-27-71 or forskrift:2010-03-26-488", "place": "§ 4-3"},
    "where, for any other source": {"title": "", "publisher": "", "responsible": "", "url": "https://… to the exact place", "place": "chapter and page", "read_on": "YYYY-MM-DD"},
    "quote": "the source's own words, copied", "wrong_nb": "what is wrong, one or two sentences in bokmål", "why_nb": "what it can lead to",
    "against": [{"document_id": "law:…", "place": "§ …", "quote": "the words it does not fit with, copied"}], "against_note_nb": None,
    "fix": {"from": "words that stand in the quote", "to": "the words that should stand there"}, "fix_nb": "the correction in words, or the choice the body has to make when fix is null", "coming_nb": None,
    "generated_by": {"model": "Claude Opus", "version": "5.6"}, "checked_by": {"model": "a second reader that did not see the first one's reasons, or null", "version": ""},
}


def lines_of(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def write(path: Path, lines: Iterable[Mapping[str, Any]]) -> None:
    path.write_text("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines), "utf-8")


def document_of(file: str) -> str | None:
    """The document a file in the packs is: nl-20080627-071.xml is "law:2008-06-27-71", and sf-20060609-0602.xml "forskrift:2006-06-09-602"."""
    match = re.fullmatch(r"(nl|sf)-(\d{4})(\d\d)(\d\d)-(\d+)\.xml", file)
    return f"{'law' if match[1] == 'nl' else 'forskrift'}:{match[2]}-{match[3]}-{match[4]}-{int(match[5])}" if match else None


def words_of(element: Any) -> str:
    if set((element.get("class") or "").split()) & NOT_THE_TEXT:
        return ""
    return " ".join(filter(None, [element.text or "", *(words_of(child) + " " + (child.tail or "") for child in element if isinstance(child.tag, str))]))


def words_in(packs: Path, document: str) -> str:
    """The words of one act, from the packs of current law or, when it is not there, from those of Norsk Lovtidend."""
    for files in (PACKS, *({document.split(":")[0]: pack.name} for pack in sorted(packs.glob("lovtidend-avd1-*.tar.bz2")))):
        if found := texts(packs, {document}, files):
            return found[document][""]
    return ""


def texts(packs: Path, documents: set[str], files: Mapping[str, str] = PACKS) -> dict[str, dict[str, str]]:
    """The words of each document by place, and the whole of it under "". A document that is not in the packs is not in the answer."""
    found: dict[str, dict[str, str]] = {}
    for kind, pack in files.items():
        wanted = {d for d in documents if d.startswith(kind + ":")}
        if not wanted:
            continue
        with tarfile.open(packs / pack, "r|bz2") as archive:
            for member in archive:
                document = document_of(member.name.rsplit("/", 1)[-1])
                if document not in wanted or not member.isfile():
                    continue
                root = html.document_fromstring(archive.extractfile(member).read(), parser=html.HTMLParser(encoding="utf-8"))  # type: ignore[union-attr]
                places: dict[str, str] = defaultdict(str)
                for article in root.iter("article"):
                    classes = set((article.get("class") or "").split())
                    if "legalArticle" in classes and not classes & NOT_THE_TEXT:
                        places[place_key((article.get("data-lovdata-url") or "").rsplit("/", 1)[-1])] += "\n" + words_of(article)
                found[document] = {**places, "": words_of(root.find(".//main") if root.find(".//main") is not None else root)}
    return found


def stands(found: Mapping[str, Mapping[str, str]], document_id: str, place: str | None, quote: str | None) -> bool:
    """Words in an annex are looked for in the whole document, as the build does: an annex has no address of its own in the packs."""
    document = found.get(document_id)
    return document is not None and (quote is None or stands_in(quote, document.get(place_key(place or "") if (place or "").startswith("§") else "", "")))


def documents_of(lines: Iterable[Mapping[str, Any]]) -> set[str]:
    return {d for line in lines for d in (line["where"].get("document_id"), *(a["document_id"] for a in line["against"])) if d}


def proof_faults(line: Mapping[str, Any], found: Mapping[str, Mapping[str, str]]) -> list[str]:
    """What in the proof does not stand where the line says it does."""
    where, faults = line["where"], []
    if "document_id" in where and not stands(found, where["document_id"], where["place"], line["quote"]):
        faults.append(f"the quote does not stand in {where['document_id']} {where['place']}")
    return faults + [f"the words against it do not stand in {a['document_id']} {a['place'] or ''}".rstrip() for a in line["against"] if not stands(found, a["document_id"], a["place"], a["quote"])]


def add(args: argparse.Namespace) -> int:
    given = json.loads(args.finding.read_text("utf-8"))
    line = {"id": "", "kind": KIND, "against": [], "against_note_nb": None, "fix": None, "coming_nb": None, "written_on": date.today().isoformat(), "checked_by": None, **given,
            "review_status": "unreviewed", "closed": None}
    try:
        line["id"] = line_id(line)
    except (KeyError, TypeError, AttributeError):
        print("where (document_id and place, or title and place), quote and type are needed", file=sys.stderr)
        return 1
    if faults := shape_faults(line):
        print("these fields are missing or not as the template has them: " + ", ".join(faults), file=sys.stderr)
        return 1
    lines, documents = lines_of(args.list), documents_of([line])
    if any(old["id"] == line["id"] for old in lines):
        print("already on the list: " + line["id"], file=sys.stderr)
        return 1
    if documents and not args.packs:
        print("--packs is needed: the words are looked up in Lovdata's packs before the finding is let in", file=sys.stderr)
        return 1
    if faults := proof_faults(line, texts(args.packs, documents)) if documents else []:
        print("\n".join(faults), file=sys.stderr)
        return 1
    order = ("id", "kind", "type", "weight", "basis", "mentions_kommune", "where", "quote", "wrong_nb", "why_nb", "against", "against_note_nb", "fix", "fix_nb", "coming_nb", "written_on", "generated_by", "checked_by", "review_status", "closed")
    write(args.list, [*lines, {**{k: line[k] for k in order}, **({"harm": line["harm"]} if line.get("harm") else {})}])
    print(line["id"] + (" is on the list" if "document_id" in line["where"] else f" is on the list. No program has read {line['where']['url']}: whoever adds it stands for the words"))
    return 0


def report(lines: list[dict[str, Any]], found: Mapping[str, Mapping[str, str]], today: date) -> dict[str, Any]:
    """What the weekly run has to look at. Nothing is changed here."""
    changed, unlike, by_hand = [], [], defaultdict(list)
    for line in lines:
        where = line["where"]
        if "document_id" not in where:
            if not line["closed"]:
                by_hand[urlsplit(where["url"]).hostname].append({"id": line["id"], "url": where["url"], "place": where["place"], "quote": line["quote"], "last_read": where["read_on"], "days_since": (today - date.fromisoformat(where["read_on"])).days})
            continue
        document = found.get(where["document_id"])
        there = stands(found, where["document_id"], where["place"], line["quote"])
        if not there and not line["closed"]:
            changed.append({"id": line["id"], "where": f"{where['document_id']} {where['place']}", "quote": line["quote"], "wrong_nb": line["wrong_nb"], "fix": line["fix"],
                            "text_now": None if document is None else document.get(place_key(where["place"])) and " ".join(document[place_key(where["place"])].split()),
                            "corrected_as_proposed": bool(line["fix"]) and stands(found, where["document_id"], where["place"], line["quote"].replace(line["fix"]["from"], line["fix"]["to"], 1))})
        elif there and line["closed"] and line["closed"]["how"] == "fixed":
            changed.append({"id": line["id"], "where": f"{where['document_id']} {where['place']}", "quote": line["quote"], "note": "closed as fixed, but the words stand again"})
        gone = [f"{a['document_id']} {a['place']}" for a in line["against"] if not stands(found, a["document_id"], a["place"], a["quote"])]
        if gone and not line["closed"]:
            unlike.append({"id": line["id"], "where": f"{where['document_id']} {where['place']}", "changed_counterparts": gone})
    return {"day": today.isoformat(), "findings": len(lines), "closed": sum(bool(line["closed"]) for line in lines), "read_in_the_packs": sum("document_id" in line["where"] for line in lines),
            "words_changed": changed, "counterpart_changed": unlike, "to_open_by_hand": dict(sorted(by_hand.items()))}


def check(args: argparse.Namespace) -> int:
    lines = lines_of(args.list)
    if faults := [(line.get("id"), found) for line in lines if (found := shape_faults(line))]:
        print(f"{len(faults)} line(s) are not as the contract has them, first: {faults[:3]}", file=sys.stderr)
        return 1
    said = report(lines, texts(args.packs, documents_of(lines)), date.today())
    text = json.dumps(said, ensure_ascii=False, indent=1)
    if args.out:
        args.out.write_text(text + "\n", "utf-8")
    else:
        print(text)
    print(f"{len(said['words_changed'])} finding(s) to read again, {len(said['counterpart_changed'])} whose counterpart changed, "
          + ", ".join(f"{len(rows)} to open at {host}" for host, rows in said["to_open_by_hand"].items()), file=sys.stderr)
    return 0


def close(args: argparse.Namespace) -> int:
    lines = lines_of(args.list)
    line = next((x for x in lines if x["id"] == args.id), None)
    if line is None:
        print("no such finding: " + args.id, file=sys.stderr)
        return 1
    if args.how == "fixed" and "document_id" in line["where"]:
        if not args.packs:
            print("--packs is needed: a finding in a law or a regulation is closed as fixed only when the packs have the new words", file=sys.stderr)
            return 1
        where, found = line["where"], texts(args.packs, {line["where"]["document_id"]})
        if stands(found, where["document_id"], where["place"], line["quote"]):
            print("the words of the finding still stand, so it is not fixed", file=sys.stderr)
            return 1
        if args.now_in:
            if where["document_id"] in found:
                print("the document is still in the packs, so its own new words are needed", file=sys.stderr)
                return 1
            if not stands_in(args.now, words_in(args.packs, args.now_in)):
                print("the words do not stand in " + args.now_in, file=sys.stderr)
                return 1
        elif not stands_in(args.now, found.get(where["document_id"], {}).get("", "")):
            print("the new words do not stand in the document", file=sys.stderr)
            return 1
    line["closed"] = {"how": args.how, "on": args.on, "now": args.now, "source": args.source, "why_nb": args.why}
    if faults := shape_faults(line):
        print("not as the contract has it: " + ", ".join(faults), file=sys.stderr)
        return 1
    write(args.list, lines)
    print(f"{args.id} is closed: {args.how}")
    return 0


def read_again(args: argparse.Namespace) -> int:
    lines, wanted = lines_of(args.list), set(args.ids)
    own = [line for line in lines if line["id"] in wanted and "read_on" in line["where"]]
    if missing := wanted - {line["id"] for line in own}:
        print("not a finding in a source outside Lovdata: " + ", ".join(sorted(missing)), file=sys.stderr)
        return 1
    for line in own:
        line["where"]["read_on"] = args.on
    if any(shape_faults(line) for line in own):
        print("the day has to be written YYYY-MM-DD", file=sys.stderr)
        return 1
    write(args.list, lines)
    print(f"{len(own)} finding(s) read {args.on}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--list", type=Path, default=LIST, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("template")
    adding = commands.add_parser("add")
    adding.add_argument("finding", type=Path)
    checking = commands.add_parser("check")
    checking.add_argument("--out", type=Path)
    closing = commands.add_parser("close")
    closing.add_argument("id")
    closing.add_argument("--how", choices=CLOSED, required=True)
    closing.add_argument("--now", required=True, help="the source's words today, copied")
    closing.add_argument("--now-in", help="the act that repeals the finding's document, when that is gone from the packs: forskrift:2026-12-18-3069")
    closing.add_argument("--source", required=True)
    closing.add_argument("--why", required=True, help="one sentence in bokmål")
    again = commands.add_parser("read-again")
    again.add_argument("ids", nargs="+")
    for command in (adding, checking, closing):
        command.add_argument("--packs", type=Path, required=command is checking)
    for command in (closing, again):
        command.add_argument("--on", default=date.today().isoformat())
    args = parser.parse_args(argv)
    if args.command == "template":
        print(json.dumps(TEMPLATE, ensure_ascii=False, indent=2))
        return 0
    return {"add": add, "check": check, "close": close, "read-again": read_again}[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
