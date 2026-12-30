"""The texts of /tvilling/ that have no English one, and how many (issue #1446).

A report, not a check: it ends well whatever the count is. It fails only when the list of English texts cannot be read.

    python scripts/english_gaps.py [site/tvilling]
"""

from __future__ import annotations

import sys
from pathlib import Path

from ogl_publish import english

SITE = Path(__file__).resolve().parents[1] / "site" / "tvilling"


def main(argv: list[str]) -> int:
    left = english.missing(Path(argv[0]) if argv else SITE)
    print(f"{len(left)} texts have no English one")
    for name, text in left:
        print(f"{name}: {text!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
