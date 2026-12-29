"""The portal page, joined from its parts (issue #179).

The portal's source is a few files under ``site/portal/src/``: ``page.html`` holds the page itself, and each line
``<!-- include: NAME -->`` in it stands for the whole of ``src/NAME``. Joining them gives the one page that is served
and published, ``index.html``, with no script or style from another site. The parts exist only so that a change
touches one smaller file. The page in ``site/tvilling/src/`` is joined the same way. There ``<!-- include: portal/NAME -->`` stands for a
part of the portal, so that what both pages use is one file (issue #1153).

Some parts are large and few readers open them: the Twin, SIM Norge, the bench in Lovlab and the workbenches. They stand between
``<!-- later: NAME -->`` and ``<!-- later ends -->`` in ``page.html`` (issue #1072). ``split`` gives the page without them and each as a
file under ``parts/``, which the page fetches when it is opened (``fetchPart`` in ``core.js``); this is what is served and published.
``join`` and ``page`` give the page whole, in one file that needs no other but ``reader.js``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path

PARTS = "parts"  # the folder of the parts that come later
INCLUDE = re.compile(r"^<!-- include: ((?:portal/)?[A-Za-z0-9_-]+\.(?:css|js)) -->\n", re.M)
LATER = re.compile(r"^<!-- later: ([a-z]+) -->\n(.*?)^<!-- later ends -->\n", re.M | re.S)
LATER_MARK = re.compile(r"^<!-- later(?:: [a-z]+| ends) -->\n", re.M)
Change = Callable[[str, str], str]  # (the name of a part, its text) -> its text, for a page in another language
LATER_LIST = "const LATER = {};\n"  # in core.js: where the page keeps the names of the files


def join(src: Path, change: Change | None = None) -> str:
    """The page made from ``src/page.html`` and the parts it names. A part named twice, or missing, is an error."""
    return LATER_MARK.sub("", _included(src, change))


def split(src: Path, change: Change | None = None) -> tuple[str, dict[str, str]]:
    """The page without the parts that come later, and those parts as files: ``{"parts/sim-1a2b3c4d5e.js": text}``."""
    joined, texts = _included(src, change), {}
    names: dict[str, list[str]] = {}
    # A line of its own begins the style of the page, and another the script: what stands before the script is style.
    script = joined.index("<script>") if "<script>" in joined else len(joined)
    for block in LATER.finditer(joined):
        texts.setdefault((block[1], "css" if block.start() < script else "js"), []).append(block[2])
    files: dict[str, str] = {}
    for (name, kind), some in texts.items():
        text = ('"use strict";\n' if kind == "js" else "") + "".join(some)
        path = f"{PARTS}/{name}-{hashlib.sha256(text.encode()).hexdigest()[:10]}.{kind}"
        files[path] = text
        names.setdefault(name, []).append(path)
    page = LATER.sub("", joined)
    if LATER_MARK.search(page):
        raise ValueError("a line that says what comes later is without its other half in page.html")
    if files:
        if page.count(LATER_LIST) != 1:
            raise ValueError("the page has no single place for the names of the parts that come later")
        page = page.replace(LATER_LIST, LATER_LIST.replace("{}", json.dumps(names)))
    return page, files


def _included(src: Path, change: Change | None = None) -> str:
    """``src/page.html`` with each part in the place of its line."""
    page = (src / "page.html").read_text("utf-8")
    if change:
        page = change("page.html", page)
    seen: set[str] = set()

    def part(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in seen:
            raise ValueError(f"portal part {name} is included twice")
        seen.add(name)
        text = (src.parents[1] / "portal" / "src" / name[7:] if name.startswith("portal/") else src / name).read_text("utf-8")
        if change:
            text = change(name, text)
        return text if text.endswith("\n") else text + "\n"

    joined = INCLUDE.sub(part, page)
    unused = sorted(p.name for p in src.iterdir() if p.is_file() and p.name != "page.html")
    unused = [name for name in unused if name not in seen]
    if unused:
        raise ValueError(f"portal parts not included in page.html: {', '.join(unused)}")
    return joined


def served(site: Path) -> tuple[str, dict[str, str]]:
    """What is served and published: the page, and the files it fetches when they are needed. A site without ``src`` has only its page."""
    return split(site / "src") if (site / "src" / "page.html").is_file() else (page(site), {})


def page(site: Path) -> str:
    """The whole portal page for a site folder: joined from ``site/src`` when it is there, else ``site/index.html`` as it stands."""
    src = site / "src"
    if (src / "page.html").is_file():
        return join(src)
    return (site / "index.html").read_text("utf-8")
