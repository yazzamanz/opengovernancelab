"""Take what each KOSTRA function contains out of the ministry's guide to the accounts, word for word.

    python scripts/kostra_guide.py GUIDE.docx --edition 2025 --url ADDRESS --read-on 2026-12-26

writes ``core/publish/sources/kostra_guide.json``. The guide (``Veileder til kontoplanen i KOSTRA``) comes once a year as a Word file from
Kommunal- og distriktsdepartementet. Take the edition of the accounting year SSB's figures are for. Text that the ministry has struck out, or
deleted with tracked changes, is left out. Only the kommuner's functions (100 to 399) are read.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "core" / "publish" / "sources" / "kostra_guide.json"
HEADING, SECOND_LEVEL = "friliste", "alfaliste"   # the guide's own paragraph styles
FEWEST = 60


def paragraphs(document: str) -> list[tuple[str, str]]:
    """Each paragraph's style and text, without what is struck out or deleted."""
    document = re.sub(r"<w:del [^>]*>.*?</w:del>", "", document, flags=re.S)
    found = []
    for match in re.finditer(r"<w:p[ >].*?</w:p>", document, re.S):
        text = ""
        for run in re.findall(r"<w:r[ >].*?</w:r>", match[0], re.S):
            if "<w:strike/>" not in run:
                text += "".join(" " if tag.startswith("<w:tab") else html.unescape(words) for tag, words in re.findall(r"(<w:t(?: [^>]*)?>|<w:tab/>)([^<]*)", run))
        style = re.search(r'w:pStyle w:val="([^"]+)"', match[0])
        found.append((style[1] if style else "", " ".join(text.split())))
    return found


def functions(rows: list[tuple[str, str]]) -> list[dict]:
    """The chapter on the kommuner's functions: number, name and paragraphs, each with its level in the list."""
    start = max(i for i, (style, text) in enumerate(rows) if style == HEADING and re.match(r"100 ?Politisk", text))
    found: list[dict] = []
    for style, text in rows[start:]:
        head = re.match(r"(\d{3}) ?(\D.*)", text) if style == HEADING else None
        if head and head[1] >= "400":
            break
        if head:
            found.append({"function": head[1], "label": head[2].strip(), "paragraphs": []})
        elif text and text != "Illustrasjon:":
            found[-1]["paragraphs"].append({"level": 2 if style.startswith(SECOND_LEVEL) else 1, "text": text})
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("guide", type=Path)
    for name in ("--edition", "--url", "--read-on"):
        parser.add_argument(name, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    with zipfile.ZipFile(args.guide) as word:
        found = functions(paragraphs(word.read("word/document.xml").decode("utf-8")))
    if len(found) < FEWEST:
        print(f"only {len(found)} functions were found; the guide may be laid out in a new way", file=sys.stderr)
        return 1
    guide = {"edition": args.edition, "title": f"Veileder til kontoplanen i KOSTRA for {args.edition}", "publisher": "Kommunal- og distriktsdepartementet", "url": args.url, "read_on": args.read_on, "functions": found}
    args.out.write_text(json.dumps(guide, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{len(found)} functions, {sum(len(f['paragraphs']) for f in found)} paragraphs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
