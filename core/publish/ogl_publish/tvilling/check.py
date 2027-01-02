"""Before a folder is published: is every file that ``/tvilling/`` asks for there, or named as missing? ``scripts/check_export.py`` runs this."""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

from . import NEEDED, has_page, marks
from .common import MAX_FILE_BYTES
from .pack import FILES, PARTS

ASKED = re.compile(r"""["'`]([\w./-]+\.json)["'`]""")  # "data.json"
ASKED_WITH_A_PART = re.compile(r"""["'`]([\w./-]+[-/])["'`] ?\+[^;\n]{1,60}?\+ ?["'`]\.json["'`]""")  # "t-" + n + ".json"
NOT_OURS = {"tests.json", "e-data.json"}  # e-data.json comes with the drafts in English, and the page does without them
REAL_BUILD = 1000  # laws and regulations


def _behind(dist: Path, win: dict[str, Any]) -> dict[str, set[str]]:
    """What the file for a reader's own AI is made of (issue #1262): the document itself, and the two files the page asks for when the document says that it has them."""
    out: dict[str, set[str]] = {"doc": {re.sub("^l", "law-", re.sub("^f", "forskrift-", k)) for k in win["shard"]}, "legal_sources": set(), "outside_text": set()}
    for name in out["doc"]:
        path = dist / "data" / "doc" / f"{name}.json"
        document = json.loads(path.read_text("utf-8")) if path.is_file() else {}
        if "circular_requirements" in (document.get("legal_sources") or []):
            out["legal_sources"].add(name)
        if any(text["characters"] and not text["withheld"] for text in document.get("outside_texts") or []):
            out["outside_text"].add(name)
    return out


def _family(prefix: str, kommuner: set[str], win: dict[str, Any], kart: dict[str, Any], behind: dict[str, set[str]]) -> set[str] | None:
    """Every name the page can make from a prefix, with what the files themselves say. None: this check does not know the prefix."""
    counties = {code[:2] for code in kommuner}
    pictures = [n for n in [*(form["pv"] for form in win["forms"]), *(row[3] for service in win["tj"] for row in service["reg"])] if n is not None]
    parts = {
        "t-": lambda: set(win["shard"].values()), "skj-": lambda: {n // win["per"] for n in pictures}, "demo-": lambda: set(win["demo"]),
        "lok-": lambda: counties, "km-": lambda: counties, "krets-": lambda: counties, "lag-": lambda: {name[4:-5] for name in FILES if name.startswith("lag-")},
        "fare-": lambda: set(kart.get("files", ())), "../data/farekart/": lambda: set(kart.get("files", ())),
        "../data/kommune/": lambda: kommuner,  # the low and the high alternative of one kommune, under Analyser
        **{f"../data/{name}/": lambda name=name: behind[name] for name in behind},
    }
    return {f"{prefix}{part}.json" for part in parts[prefix]()} if prefix in parts else None


def _is_real(dist: Path) -> bool:
    """A build made for a test has a few laws; the real one has thousands."""
    documents = dist / "data" / "documents.json"
    return documents.is_file() and len(json.loads(documents.read_text("utf-8"))) >= REAL_BUILD


def unmarked_weights(site: Path) -> list[str]:
    """AI weighs the improvements in the page itself, so its marks stand there too (AGENTS.md rule 4)."""
    path = site / "src" / "forbedring-vekter.js"
    text = path.read_text("utf-8") if path.is_file() else ""
    if not text and not (site / "src" / "forbedring-sak.js").is_file():
        return []
    model = re.search(r'^  generated_by: \{ model: "[^"]+", version: "[^"]+" \},$', text, re.M)
    status = re.search(r'^  review_status: "unreviewed",$', text, re.M)
    return [] if model and status else ["the weights of the improvements (forbedring-vekter.js) do not say that AI chose them and that nobody has checked them"]


def faults(dist: Path, site: Path) -> list[str]:
    """``site`` is ``site/tvilling``: while the page is not in the repository, there is nothing to look at."""
    folder = dist / "tvilling"
    if not has_page(site) and not folder.exists():
        return []
    if absent := [name for name in NEEDED if not (dist / "data" / name).is_file()]:
        if _is_real(dist):
            return [f"/tvilling/ has no page, since the build lacks {', '.join(absent)}"]
        if not folder.exists():
            return []
    try:
        page = (folder / "index.html").read_text("utf-8")
        read = lambda name: json.loads((folder / name).read_text("utf-8"))  # noqa: E731
        said, win, data = read("om.json"), read("win.json"), read("data.json")
        kart = read("map.json") if (folder / "map.json").is_file() else {}
    except (OSError, ValueError) as error:
        return [f"tvilling/ is not whole: {type(error).__name__}: {error}"]
    wanted = {name for name in ASKED.findall(page) if name not in NOT_OURS}
    out = [f"tvilling/{path.name} is {path.stat().st_size} bytes; the limit is {MAX_FILE_BYTES}" for path in sorted(folder.iterdir()) if path.stat().st_size > MAX_FILE_BYTES]
    kommuner = {row[0] for row in data["kom"]["rows"]}
    prefixes = sorted(set(ASKED_WITH_A_PART.findall(page)))
    behind = _behind(dist, win) if "../data/doc/" in prefixes else {}
    for prefix in prefixes:
        names = _family(prefix, kommuner, win, kart, behind)
        if prefix == "e-":  # all or none: the laws in English lie beside the laws
            some = {path.name for path in folder.glob("e-*.json")} - {"e-data.json"}
            names = {f"e-{n}.json" for n in range(max(win["shard"].values(), default=-1) + 1)} if some else set()
        if prefix == "../data/search/s-":  # the search in the words of every section (sok.js): the index says how many files there are, and which hold the words
            path = dist / "data" / "search" / "index.json"
            index = json.loads(path.read_text("utf-8")) if path.is_file() else {"sections": 0, "sections_per_file": 1, "files": {}}
            names = {f"{prefix}{n}.json" for n in range(-(-index["sections"] // index["sections_per_file"]))} | {f"../data/search/{name}" for name in index["files"].values() if name}
        if names is None:
            out.append(f"the page of /tvilling/ asks for files called {prefix}….json, and this check does not know which there should be")
        else:
            wanted |= names
    if data.get("occ") == [] and PARTS["occupations"][0] not in [row.get("what") for row in said["missing"]]:
        out.append("tvilling/data.json has no occupations, and om.json does not say that they are missing")
    missing = [row["file"] for row in said["missing"] if row["file"]]
    for name in sorted(wanted):
        there, named = (folder / name).is_file(), any(fnmatch.fnmatch(name, pattern) for pattern in missing)
        if not there and not named:
            out.append(f"the page of /tvilling/ asks for {name}, which is not there, and om.json does not say so")
        if there and named:
            out.append(f"tvilling/om.json says that {name} is missing, and it is there")
    if (folder / "six.json").is_file():   # a suggestion's link opens its source in a new tab: an address of the portal's own would open /tvilling/ (issue #1312)
        out += [f"tvilling/six.json: {m['n']} links «{k[0]}» to {src[2]}, which is not a whole address" for m in read("six.json").get("dept", []) for k in m.get("k", []) for src in k[4:5] and k[4] if not src[2].startswith("https://")]
    return out + unmarked_weights(site) + marks.faults(dist / "data", said)
