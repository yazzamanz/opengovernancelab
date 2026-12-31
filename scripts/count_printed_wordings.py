"""How many sections of the laws Lexifina has no history of can get an earlier wording that Norsk Lovtidend prints whole.

The figures in part 3 of docs/lab/2026-12-28-lexifina-whole-corpus.md (issue #1142). This is a count of what the acts print, before the days
are checked: what the portal takes is less (``lexifina.printed.build``).

    python scripts/count_printed_wordings.py --laws gjeldende-lover.tar.bz2 --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2

It reads Lovdata's open packs and asks no site for anything.

What is counted:

- **A section** is one in a law in force, outside ``history.LAWS``, that has words today. Repealed ones, ones with a table or a picture, and
  numbers that stand twice in a law are left out (``printed.laws_in``).
- **A change** is an act that Lovdata's note under the section names, from 2001 or later, other than the law's own act. A change the note says
  waits for the King is not counted.
- **An earlier wording** is what the law's first text or one of these acts prints whole under the section's number, with other words than
  today's. The same words printed twice count once.
- **No order read**: the act is in the packs, and the program finds neither the section printed whole nor an order that names it.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path

from lexifina import history, printed
from lexifina.wording import about, rules, run

SINCE = "2001"


def count(laws: Mapping[str, printed.Law], acts: Mapping[str, printed.Act], leave: frozenset[str] | set[str] = frozenset()) -> dict[str, int]:
    out = dict.fromkeys(("laws", "sections", "changed", "with_an_earlier_wording", "earlier_wordings", "laws_with_one", "changes", "no_order_read", "act_not_in_the_packs"), 0)
    for law, of in laws.items():
        if law in leave:
            continue
        born = law.split(":")[1]
        first = printed.printed(acts[born].lines, True) if born in acts else {}
        read: dict[str, tuple[list[str], dict]] = {}
        out["laws"] += 1
        out["sections"] += len(of.sections)
        found_here = 0
        for key, (number, today) in of.sections.items():
            named = list(dict.fromkeys(act for act, _, said in of.notes.get(key, ()) if act[:4] >= SINCE and act != born and "Kongen bestemmer" not in said))
            if not named:
                continue
            out["changed"] += 1
            got = [first.get(key)]
            for act in named:
                out["changes"] += 1
                if act not in acts:
                    out["act_not_in_the_packs"] += 1
                    continue
                if act not in read:
                    here = about(acts[act].lines, law)
                    read[act] = here, printed.printed(here)
                here, whole = read[act]
                got.append(whole.get(key))
                if key not in whole and not rules(here, printed.spaced(number)):
                    out["no_order_read"] += 1
            earlier = {run(f"{p.title} {p.text}") for p in got if p and run(p.text) != run(today.text)}
            if earlier:
                found_here += 1
                out["earlier_wordings"] += len(earlier)
        out["with_an_earlier_wording"] += found_here
        out["laws_with_one"] += bool(found_here)
    return out


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--laws", type=Path, required=True)
    parser.add_argument("--pack", type=Path, action="append", required=True)
    args = parser.parse_args(argv)
    for name, number in count(printed.laws_in(args.laws), printed.acts_in(args.pack), set(history.LAWS)).items():
        print(f"{name}: {number}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
