"""A plan published with Framsikt (pub.framsikt.net), chapter by chapter as text, each headed by its own address.

Many kommuner publish their budget there. The page is drawn by a script, and the files the script reads are plain JSON.
"""
from __future__ import annotations

import concurrent.futures
import gzip
import html
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

AGENT = "Mozilla/5.0 (compatible; research-fetch/1.0)"


def _get(url: str) -> str:
    try:
        with urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(url, safe=":/?=&%#"), headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"}), timeout=40) as answer:
            body = answer.read()
    except OSError:
        return ""
    return (gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body).decode("utf-8-sig", "replace")


def _json(url: str) -> Any:
    try:
        return json.loads(_get(url))
    except ValueError:
        return None


def plain(page: Any) -> str:
    """The words of a piece of HTML, with a line for each block and a bar after each cell."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", "", str(page or ""))
    text = re.sub(r"(?i)</t[dh]>", " | ", re.sub(r"(?i)<(/p|br|/li|/h\d|/tr|/div)[^>]*>", "\n", text))
    text = html.unescape(re.sub("<[^>]+>", "", text)).replace("\xa0", " ")
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t]+", " ", text)).strip()


def _table(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    columns: list[tuple[str, str]] = []

    def heads(cells: Any, above: str = "") -> None:
        for c in cells or []:
            title = f"{above} {plain(c.get('title'))}".strip()
            if c.get("columns"):
                heads(c["columns"], title)
            elif c.get("field"):
                columns.append((c["field"], title))

    heads(data.get("column") or data.get("columns"))
    rows = data.get("data")
    if not columns or not isinstance(rows, list):
        return ""
    out = [" | ".join(title for _, title in columns)]

    def lines(items: list[Any], depth: int = 0) -> None:
        for item in items:
            if isinstance(item, dict):
                cells = [plain(item.get(field)).replace("\n", " ") for field, _ in columns]
                if any(cells):
                    out.append("  " * depth + " | ".join(cells))
                for key in ("items", "children"):
                    if isinstance(item.get(key), list):
                        lines(item[key], depth + 1)

    lines(rows[:120])
    return "\n".join(out)


def _chapter(base: str, path: str) -> str:
    page, out = _get(f"{base}/content/html/{path}/content.html"), []
    for name in ("description", "abstract"):
        found = _json(f"{base}/content/text/{path}/{name}.json")
        if isinstance(found, dict):
            out.append(plain(found.get("description") or found.get("abstractText")))
    at = 0
    for m in re.finditer(r'<div[^>]*?type\s*=\s*"(paragraph|table)"[^>]*?dataId\s*=\s*"([^"]+)"[^>]*>', page):
        out.append(plain(page[at:m.start()]))
        at, name = m.end(), m[2].strip("/").split("/")[-1]
        if m[1] == "paragraph":
            found = _json(f"{base}/content/text/{path}/{name}/description.json")
            if isinstance(found, dict):
                out.append(f"{plain(found.get('title'))}\n{plain(found.get('description'))}".strip())
        else:
            out.append(_table(_json(f"{base}/content/data/{path}/{name}.json")))
    out.append(plain(page[at:]))
    return "\n".join(x for x in out if x)


def _chapters(tree: Any) -> dict[str, tuple[str, str]]:
    seen: dict[str, tuple[str, str]] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            path, url = node.get("path"), node.get("pageUrl")
            if path and url and node.get("hasPage") and path not in seen and re.match("summary|orgstructure", path) and not re.search("feesman|appdx|psqa", path):
                seen[path] = (node.get("name") or "", url)
        for value in node.values() if isinstance(node, dict) else node:
            if isinstance(value, (dict, list)):
                walk(value)

    walk(tree)
    return seen


def dump(url: str, out: Path, most: int = 70) -> int:
    """How many chapters were written to ``out``. None is written when the address is no publication."""
    base = url.split("#")[0].rstrip("/")
    tree = _json(base + "/content/data/tree.json")
    if not tree:
        return 0
    title = _json(base + "/content/data/title.json") or {}
    chapters = sorted(_chapters(tree).items(), key=lambda x: x[0].count("/") > 1 and x[0].startswith("org"))[:most]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        texts = list(pool.map(lambda c: _chapter(base, c[0]), chapters))
    out.mkdir(parents=True, exist_ok=True)
    index, number = [f"# {title.get('documentTitle1', '')} {title.get('documentTitle2', '')}", f"# {base}#/"], 0
    for (_, (name, page)), text in zip(chapters, texts, strict=True):
        if len(text) < 80:
            continue
        number += 1
        file = f"{number:02d}-{re.sub(r'[^a-zæøå0-9]+', '-', name.lower())[:50]}.txt"
        (out / file).write_text(f"KAPITTEL: {name}\nADRESSE: {base}#{page}\n\n{text}\n", "utf-8")
        index.append(f"{file}\t{len(text)} letters\t{name}")
    (out / "INDEX.txt").write_text("\n".join(index) + "\n", "utf-8")
    return number
