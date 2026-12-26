"""One Act of the United Kingdom, read from legislation.gov.uk's own XML, as a law graph.

    python Examples/first-law/uk_act.py ACT.xml --out GRAPH.json

This is a worked example for someone who starts the project in another country: the smallest reader that turns law from
another publisher into the graph the rest of the code reads (``law_graph_agent/schema.yaml``). It is not part of the
Norwegian portal and nothing there uses it.

What it reads: the title, the parts, chapters and headings of the Act's body, and each section with all its words. What it
does not read, and says in ``meta.not_read``: schedules, references from one section to another, and editorial notes.
It compares the words of every section with the file, and stops when one is missing or out of order.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from law_graph_agent.validate import load_schema, validate_graph
from lxml import etree

NS = "{http://www.legislation.gov.uk/namespaces/legislation}"
DC = "{http://purl.org/dc/elements/1.1/}"
GROUPS = {f"{NS}Part", f"{NS}Chapter", f"{NS}Pblock"}  # what sections stand under; they become the graph's chapters
QUOTED = f"{NS}BlockAmendment"  # the words of another Act, quoted: a section in there is not a section of this Act
WORDS = {f"{NS}{name}" for name in ("Text", "AppendText", "Title", "Number")} | {
    f"{space}{name}" for space in (NS, "{http://www.w3.org/1999/xhtml}") for name in ("td", "th")}
LEVELS = {f"{NS}P1", f"{NS}P2", f"{NS}P3", f"{NS}P4", f"{NS}P5"}
# The one rule of the shared schema that no law outside Norway can meet today: the address must be Lovdata's.
ONLY_IN_NORWAY = "eli must be an ELI path/URL"


def words(element: etree._Element) -> str:
    return " ".join("".join(element.itertext()).split())


def child_words(element: etree._Element, name: str) -> str:
    found = element.find(f"{NS}{name}")
    return "" if found is None else words(found)


def lines(section: etree._Element) -> list[tuple[str, str]]:
    """The words of a section as (kind, text), one per block of text in the file, in its order.

    A subsection is ``ledd``, the schema's word for it; a lettered point below it is ``punkt`` with its letter.
    """
    found: list[tuple[str, str]] = []
    label: list[str] = []
    level = 1

    def walk(element: etree._Element) -> None:
        nonlocal level
        if not isinstance(element.tag, str):
            return
        if element.tag in LEVELS:
            level = int(element.tag[-1])
        if element.tag == f"{NS}Pnumber":
            if level > 1 or any(a.tag == QUOTED for a in element.iterancestors()):
                label.append(f"({words(element)})")
            return
        if element.tag in WORDS:
            if text := words(element):
                if level > 2 and label:
                    found.append((f"punkt:{' '.join(label)}", text))
                else:
                    found.append(("ledd" if level <= 2 else "punkt", " ".join([*label, text])))
                label.clear()
            return
        for child in element:
            walk(child)

    walk(section)
    return found


def same_words(section: etree._Element, found: list[tuple[str, str]]) -> bool:
    """Whether the lines hold every letter and digit of the section in the file, in the same order."""
    own_number = section.find(f"{NS}Pnumber")
    in_file = "".join(section.itertext())[len("".join(own_number.itertext())):]
    in_lines = "".join(kind.partition(":")[2] + text for kind, text in found)
    return re.sub(r"\W", "", in_file) == re.sub(r"\W", "", in_lines)


def graph_of(xml: bytes) -> dict[str, Any]:
    act = etree.fromstring(xml, etree.XMLParser(resolve_entities=False, no_network=True))
    address = act.get("DocumentURI")
    body = act.find(f".//{NS}Body")
    if not address or body is None:
        raise SystemExit("this is not an Act as legislation.gov.uk publishes it: no address or no body")
    # Ids come from the publisher's own identifier, never from a title. "ukpga/2014/23" becomes "ukpga-2014-23".
    number = "-".join(address.split("legislation.gov.uk/")[1].split("/")[:3])
    law = f"law:{number}"
    nodes: list[dict[str, Any]] = [{"id": law, "type": "law", "title": act.findtext(f".//{DC}title"), "eli": address, "lov_id": number}]
    edges: list[dict[str, Any]] = []

    def add(node: dict[str, Any], under: str) -> str:
        nodes.append(node)
        edges.append({"id": f"edge:CONTAINS:{under}:{node['id']}:1", "type": "CONTAINS", "from": under, "to": node["id"]})
        return node["id"]

    def anchor(element: etree._Element) -> str:
        return (element.get("DocumentURI") or "").removeprefix(address).strip("/").replace("/", "-")

    def walk(element: etree._Element, chapter: str | None) -> None:
        for child in element:
            if child.tag in GROUPS:
                node = {"id": f"chapter:{number}:{anchor(child)}", "type": "chapter", "law_id": law, "number": child_words(child, "Number") or "-",
                        "title": child_words(child, "Title") or "-", "source_anchor": anchor(child)}
                walk(child, add(node | ({"parent_chapter_id": chapter} if chapter else {}), chapter or law))
            elif child.tag == f"{NS}P1group":
                for section in child.findall(f"{NS}P1"):
                    if chapter is None:
                        raise SystemExit("a section stands under no heading: the schema asks for one, so this Act needs a rule of its own")
                    name = child_words(section, "Pnumber")
                    key = add({"id": f"section:{number}:{name}", "type": "section", "law_id": law, "chapter_id": chapter, "number": name,
                               "title": child_words(child, "Title") or "-", "source_anchor": anchor(section)}, chapter)
                    text = lines(section)
                    if not same_words(section, text):
                        raise SystemExit(f"section {name}: the words in the graph are not the words in the file")
                    for ordinal, (kind, line) in enumerate(text, 1):
                        add({"id": f"paragraph:{key}:{ordinal}", "type": "paragraph", "section_id": key, "ordinal": ordinal, "kind": kind, "text": line}, key)

    walk(body, None)
    in_file = sum(1 for p in body.iter(f"{NS}P1") if not any(a.tag == QUOTED for a in p.iterancestors()))
    read = sum(1 for n in nodes if n["type"] == "section")
    if read != in_file:
        raise SystemExit(f"{read} sections read, {in_file} in the file")
    return {"meta": {"schema_version": load_schema()["version"], "source": address, "agent": "Examples/first-law/uk_act.py",
                     "not_read": {"schedules": len(act.findall(f".//{NS}Schedule")), "references": "none are read", "editorial_notes": "none are read"}},
            "nodes": nodes, "edges": edges}


def problems(graph: dict[str, Any]) -> tuple[list[str], list[str]]:
    """What the shared schema says is wrong, and apart from it what is wrong only because the law is not Norwegian."""
    errors = validate_graph(graph)
    return [e for e in errors if ONLY_IN_NORWAY not in e], [e for e in errors if ONLY_IN_NORWAY in e]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("act", type=Path, help="the file at https://www.legislation.gov.uk/<type>/<year>/<number>/data.xml")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    graph = graph_of(args.act.read_bytes())
    wrong, norway = problems(graph)
    for error in wrong + norway:
        print(error, file=sys.stderr)
    if wrong:
        return 1
    args.out.write_text(json.dumps(graph, ensure_ascii=False, indent=1) + "\n", "utf-8")
    kinds = {kind: sum(1 for n in graph["nodes"] if n["type"] == kind) for kind in ("chapter", "section", "paragraph")}
    print(json.dumps({"title": graph["nodes"][0]["title"], **kinds, "not_read": graph["meta"]["not_read"], "known_exceptions": len(norway)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
