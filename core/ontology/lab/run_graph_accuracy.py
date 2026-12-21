"""Measure what the graph gets right: draw the sample, write the reading sheets, compare (issues #198 and #116).

    python core/ontology/lab/run_graph_accuracy.py draw LAWS_PACK REGULATIONS_PACK FORM_LINKS.json
    python core/ontology/lab/run_graph_accuracy.py sheet LAWS_PACK REGULATIONS_PACK FORM_LINKS.json --out DIR

``draw`` writes ``graph_accuracy_test/sample.json``. ``sheet`` writes the places to read into ``DIR``, which is
outside the repository. Neither opens the law graph, and neither uses the graph's parser: the packs are read here, on
their own, so that a fault in the parser is not also a fault in the count.

The questions, the draw and the rules are in ``graph_accuracy_test/README.md``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import re
import tarfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from lxml import html

HERE = Path(__file__).with_name("graph_accuracy_test")
SALT = "graph-accuracy-1|"
GROUPS = {"few": (1, 9, 5), "some": (10, 39, 4), "many": (40, 150, 3)}  # fewest places, most places, sections to draw
LINKS = 80
CHANGES_OTHERS = re.compile(r"^lov om (?:midlertidige? )?(?:endring(?:er|ar)? i|opphev|ikraft)", re.IGNORECASE)
MONTHS = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
PLAIN_NUMBER = re.compile(r"^\d+(?:-\d+)*[a-zæøå]?$")


def order(key: str) -> str:
    return hashlib.sha256((SALT + key).encode("utf-8")).hexdigest()


# --- the packs, read as text -------------------------------------------------------------------------------------

@dataclass
class Place:
    """A section, the header, or what stands outside the sections: its paragraphs, each with the links in it."""
    anchor: str | None
    number: str | None
    blocks: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)


@dataclass
class Document:
    id: str
    title: str
    short: str
    places: list[Place]
    basis: list[str]


SKIP = {"changesToParent", "footnote", "footnotereference"}


def _classes(element) -> set[str]:
    return set((element.get("class") or "").split())


def _text(element) -> str:
    """The words of an element, without amendment notes and footnotes, with a space where a block ends."""
    parts: list[str] = []

    def walk(node) -> None:
        if not isinstance(node.tag, str) or _classes(node) & SKIP:
            return
        parts.append(node.text or "")
        for child in node:
            walk(child)
            if child.tag in ("article", "li", "p", "td", "tr", "br", "div", "h1", "h2", "h3", "h4", "h5", "section"):
                parts.append(" ")
            parts.append(child.tail or "")

    walk(element)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _block(element) -> tuple[str, tuple[str, ...]]:
    links = tuple(a.get("href") for a in element.iter("a") if a.get("href") and not any(_classes(up) & SKIP for up in a.iterancestors()))
    return _text(element), links


def document_id(name: str) -> str | None:
    found = re.search(r"/(nl|sf)-(\d{4})(\d{2})(\d{2})-(\d+)(-nn)?\.xml$", name)
    if not found or found.group(6):
        return None
    kind, year, month, day, number = found.groups()[:5]
    return f"{'law' if kind == 'nl' else 'forskrift'}:{year}-{month}-{day}-{int(number)}"


def read_document(item: tuple[str, bytes]) -> Document | None:
    name, raw = item
    key = document_id(name)
    if key is None:
        return None
    tree = html.fromstring(raw.decode("utf-8", "replace").encode("utf-8"), parser=html.HTMLParser(encoding="utf-8"))

    def header(cls: str) -> str:
        found = tree.xpath(f"//dd[contains(concat(' ', @class, ' '), ' {cls} ')]")
        return re.sub(r"\s+", " ", found[0].text_content()).strip() if found else ""

    basis = tree.xpath("//dd[contains(concat(' ', @class, ' '), ' basedOn ')]//a/@href")
    mains = tree.xpath("//main") or tree.xpath("//body")
    places, outside = [], Place(None, None)

    def walk(node) -> None:
        if not isinstance(node.tag, str) or _classes(node) & SKIP or node.tag in ("header", "dl", "nav"):
            return
        if "legalArticle" in _classes(node):
            number = re.sub(r"[§\s]", "", node.get("data-name") or "").lower()
            place = Place(node.get("id"), number)
            for child in node:
                block = _block(child)
                if block[0] and "legalArticleHeader" not in _classes(child):
                    place.blocks.append(block)
            places.append(place)
            return
        if node.tag in ("p", "td", "li", "h1", "h2", "h3", "h4", "h5", "h6") or _classes(node) & {"legalP", "defaultP", "marginIdArticle", "listArticle", "numberedLegalP"}:
            block = _block(node)
            if block[0]:
                outside.blocks.append(block)
            return
        for child in node:
            walk(child)

    for main in mains:
        walk(main)
    if outside.blocks:
        places.append(outside)
    return Document(key, header("title"), header("titleShort"), places, list(basis))


def read_packs(*packs: Path) -> list[Document]:
    items = []
    for pack in packs:
        with tarfile.open(pack) as archive:
            items += [(m.name, archive.extractfile(m).read()) for m in archive if m.isfile() and m.name.endswith(".xml")]
    with ProcessPoolExecutor(os.cpu_count() or 2) as pool:
        return [d for d in pool.map(read_document, items, chunksize=50) if d]


# --- the net -----------------------------------------------------------------------------------------------------

def number_key(number: str) -> tuple:
    return tuple((int(d), letters) for d, letters in re.findall(r"(\d+)\s*([a-zæøå]?)", number.lower()))


NUMBER = r"\d+(?:-\d+)*(?:\s?[a-zæøå](?![a-zæøå]))?"
RANGE = re.compile(rf"({NUMBER})\s*(?:til(?: og med)?|–|—|\s-\s|t\.o\.m\.?)\s*(?:§+\s*)?({NUMBER})", re.IGNORECASE)


def number_pattern(number: str) -> re.Pattern[str]:
    spaced = re.sub(r"([a-zæøå])$", r"\\s?\1(?![a-zæøå])", number)
    return re.compile(rf"(?<![\d\-–.,]){spaced}(?![\d]|[-–]\d)", re.IGNORECASE)


def hits(text: str, number: str, pattern: re.Pattern[str]) -> list[tuple[int, bool]]:
    """Where the number stands after a section sign, and whether it stands inside a range."""
    found = [(m.start(), False) for m in pattern.finditer(text) if "§" in text[max(0, m.start() - 150): m.start()]]
    key = number_key(number)
    for m in RANGE.finditer(text):
        first, last = number_key(m.group(1)), number_key(m.group(2))
        if "§" in text[max(0, m.start() - 60): m.start()] and len(first) == len(last) == len(key) and first < key < last:
            found.append((m.start(), True))
    return sorted(found)


def names_of(law: Document) -> list[re.Pattern[str]]:
    """What a document can call the law: its short title, its date and number, its address."""
    year, month, day, number = law.id.split(":")[1].split("-")
    out = [re.compile(rf"{int(day)}\.?\s*{MONTHS[int(month) - 1]}\s*{year}(?:\s*(?:nr\.?|nummer)\s*{number}\b)?", re.IGNORECASE),
           re.compile(rf"lov/{year}-{month}-{day}-{number}\b")]
    bracket = re.findall(r"\(([^()]*)\)", law.title)
    for name in [*re.split(r"\s+[–-]\s+", law.short), *bracket]:
        name = re.sub(r"\s*\[.*?\]", "", name).strip().lower()
        if len(name) >= 6 and re.search(r"lov(?:en|a)?$|bok(?:en|a)?$|grunnlov", name):
            out.append(re.compile(re.escape(re.sub(r"(?:en|a)$", "", name)), re.IGNORECASE))
    return out


def everything(document: Document) -> str:
    return " ".join([document.title, *document.basis, *(b[0] + " " + " ".join(b[1]) for p in document.places for b in p.blocks)])


def cast(law: Document, target: Place, documents: list[Document], whole: dict[str, str]) -> list[dict]:
    pattern, names = number_pattern(target.number), names_of(law)
    address = law.id.replace("law:", "lov/") + "/§" + target.number
    found = []
    for document in documents:
        own = document.id == law.id
        if not own and not any(n.search(whole[document.id]) for n in names):
            continue
        links_here = lambda links: any(re.sub(r"\s", "", h).lower() == address or re.sub(r"\s", "", h).lower().startswith(address + "/") for h in links)  # noqa: E731
        if not own and links_here(document.basis):
            found.append({"document": document.id, "place": "header", "number": None, "passages": ["Hjemmel: " + ", ".join(h for h in document.basis if links_here([h]))], "range": False})
        amends = bool(CHANGES_OTHERS.match(document.title))
        for place in document.places:
            if own and place.anchor == target.anchor:
                continue
            passages, ranged = [], False
            for text, links in place.blocks:
                linked, named = links_here(links), any(n.search(text) for n in names)
                for at, in_range in hits(text, target.number, pattern):
                    near = text[max(0, at - 80): at + 60]
                    if own or linked or named or amends or re.search(r"\blov(?:en|a|ens|as)?\b", near, re.IGNORECASE):
                        passages.append("…" + text[max(0, at - 170): at + 90] + "…")
                        ranged = ranged or in_range
                if linked and not passages:
                    passages.append("[lenke] …" + text[:260] + "…")
            if passages:
                found.append({"document": document.id, "place": place.anchor or "outside", "number": place.number,
                              "passages": passages[:4], "more": max(0, len(passages) - 4), "range": ranged})
    return found


def frame(documents: list[Document]) -> list[tuple[Document, Place]]:
    out = []
    for law in documents:
        if not law.id.startswith("law:") or CHANGES_OTHERS.match(law.title):
            continue
        times = Counter(p.number for p in law.places)
        out += [(law, p) for p in law.places if p.anchor and p.number and PLAIN_NUMBER.match(p.number) and times[p.number] == 1
                and len(" ".join(b[0] for b in p.blocks)) > 40]
    return sorted(out, key=lambda pair: order(pair[0].id.split(":")[1] + "|" + pair[1].anchor))


_SHARED: tuple = ()


def _cast_shared(at: int) -> list[dict]:
    pairs, documents, whole = _SHARED
    return cast(*pairs[at], documents, whole)


def nets(pairs: list[tuple[Document, Place]], documents: list[Document], whole: dict[str, str]):
    """The net of each section in the order of the draw, some at a time, spread over the processors."""
    global _SHARED
    _SHARED = (pairs, documents, whole)
    with multiprocessing.get_context("fork").Pool(os.cpu_count() or 2) as pool:
        yield from zip(pairs, pool.imap(_cast_shared, range(len(pairs))))


def draw(documents: list[Document], links: list[dict]) -> dict:
    whole = {d.id: everything(d) for d in documents}
    pairs, laws, passed = frame(documents), set(), Counter()
    groups: dict[str, list[dict]] = {g: [] for g in GROUPS}
    for (law, place), net in nets(pairs, documents, whole):
        if all(len(groups[g]) == GROUPS[g][2] for g in GROUPS):
            break
        if law.id in laws:
            continue
        group = next((g for g, (low, high, _) in GROUPS.items() if low <= len(net) <= high), None)
        if group is None or len(groups[group]) == GROUPS[group][2]:
            passed["no place in the net" if not net else "more than 150 places" if group is None else f"group {group} was full"] += 1
            continue
        laws.add(law.id)
        section = f"section:{law.id.split(':')[1]}:{place.anchor}"
        groups[group].append({"section": section, "law": law.id, "number": place.number, "places": len(net)})
    drawn = sorted(links, key=lambda r: order(r["id"]))[:LINKS]
    sample = {"sections": groups, "sections_in_the_frame": len(pairs), "passed_over": dict(sorted(passed.items())),
              "links": [r["id"] for r in drawn], "links_in_the_frame": len(links)}
    return sample


def section_sheet(documents: list[Document], sample: dict) -> list[dict]:
    """The places to read for each drawn section."""
    whole = {d.id: everything(d) for d in documents}
    laws = {d.id: d for d in documents}
    chosen = [s for group in sample["sections"].values() for s in group]
    pairs = [(laws[s["law"]], next(p for p in laws[s["law"]].places if p.anchor == s["section"].split(":", 2)[2])) for s in chosen]
    return [{"section": s["section"], "law": law.short or law.title, "number": place.number, "text": " ".join(b[0] for b in place.blocks)[:400],
             "places": net} for s, ((law, place), net) in zip(chosen, nets(pairs, documents, whole))]


def link_sheet(links: list[dict], chosen: list[str]) -> list[dict]:
    """What the register wrote, and nothing the graph or the connector made of it."""
    by_id = {r["id"]: r for r in links}
    return [{"id": i, "form": by_id[i]["form_title"], "owner": by_id[i]["owner_name"], "reference": by_id[i]["reference_as_written"],
             "title": by_id[i]["title_as_written"], "code": (by_id[i]["target_url"] or "").split("/§")[0].replace("https://lovdata.no/", "")} for i in chosen]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("draw", "sheet"))
    parser.add_argument("laws", type=Path)
    parser.add_argument("regulations", type=Path)
    parser.add_argument("form_links", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    links = json.loads(args.form_links.read_text("utf-8"))
    documents = read_packs(args.laws, args.regulations)
    if args.command == "draw":
        sample = draw(documents, links)
        sample["sha256"] = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in
                            (("laws_pack", args.laws), ("regulations_pack", args.regulations), ("form_links", args.form_links))}
        (HERE / "sample.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(json.dumps({k: v for k, v in sample.items() if k != "links"}, ensure_ascii=False, indent=1))
        return 0
    if args.out is None:
        parser.error("sheet needs --out")
    sample = json.loads((HERE / "sample.json").read_text("utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "sections.json").write_text(json.dumps(section_sheet(documents, sample), ensure_ascii=False, indent=1), "utf-8")
    (args.out / "links.json").write_text(json.dumps(link_sheet(links, sample["links"]), ensure_ascii=False, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
