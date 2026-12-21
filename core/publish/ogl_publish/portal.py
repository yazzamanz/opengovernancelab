"""The portal page, joined from its parts (issue #179).

The portal's source is a few files under ``site/portal/src/``: ``page.html`` holds the page itself, and each line
``<!-- include: NAME -->`` in it stands for the whole of ``src/NAME``. Joining them gives the one page that is served
and published, ``index.html``, with no script or style from another site. The parts exist only so that a change
touches one smaller file; the joined page is what every reader, test and export sees.
"""

from __future__ import annotations

import re
from pathlib import Path

INCLUDE = re.compile(r"^<!-- include: ([A-Za-z0-9_-]+\.(?:css|js)) -->\n", re.M)


def join(src: Path) -> str:
    """The page made from ``src/page.html`` and the parts it names. A part named twice, or missing, is an error."""
    page = (src / "page.html").read_text("utf-8")
    seen: set[str] = set()

    def part(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in seen:
            raise ValueError(f"portal part {name} is included twice")
        seen.add(name)
        text = (src / name).read_text("utf-8")
        return text if text.endswith("\n") else text + "\n"

    joined = INCLUDE.sub(part, page)
    unused = sorted(p.name for p in src.iterdir() if p.is_file() and p.name != "page.html")
    unused = [name for name in unused if name not in seen]
    if unused:
        raise ValueError(f"portal parts not included in page.html: {', '.join(unused)}")
    return joined


def page(site: Path) -> str:
    """The portal page for a site folder: joined from ``site/src`` when it is there, else ``site/index.html`` as it stands."""
    src = site / "src"
    if (src / "page.html").is_file():
        return join(src)
    return (site / "index.html").read_text("utf-8")
