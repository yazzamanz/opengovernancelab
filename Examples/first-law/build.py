"""A build of the shared tables from one law graph, with no Norwegian source in it.

    python Examples/first-law/build.py GRAPH.json --source NAME --licence LICENCE --attribution TEXT --out builds/

``python -m ogl_publish build`` asks for Lovdata's two packs. This runs the one step that needs the graph alone, with the
same tables and the same hard checks, so that a new country sees its own law in the database and the read API first.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ogl_publish.build import Build, BuildFailed, Input
from ogl_publish.steps import lawgraph
from ogl_publish.store import load


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("graph", type=Path)
    parser.add_argument("--source", required=True, help="who publishes the law, such as legislation.gov.uk")
    parser.add_argument("--licence", required=True, help="the licence the publisher itself states")
    parser.add_argument("--attribution", required=True, help="the words the publisher asks to be named with")
    parser.add_argument("--retrieved-at", help="the day the law was fetched, YYYY-MM-DD")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build = Build([Input(name=lawgraph.INPUT, path=str(args.graph), source=args.source, licence=args.licence, licence_verified=True,
                         attribution=args.attribution, retrieved_at=args.retrieved_at)])
    lawgraph.run(build, {})
    try:
        folder = build.write(args.out)
    except BuildFailed as error:
        print(error, file=sys.stderr)
        return 1
    print(load(folder, args.out / "served"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
