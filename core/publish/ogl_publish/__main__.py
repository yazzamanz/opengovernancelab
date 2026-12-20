"""Command line: build, load, publish, serve. See the package docstring."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .build import Build, BuildFailed, Input, publish
from .steps import lawgraph
from .store import load, open_readonly

STEPS = (lawgraph.run,)
LOVDATA = "Inneholder data under Norsk lisens for offentlige data (NLOD 2.0) tilgjengeliggjort av Stiftelsen Lovdata."


def _build(args: argparse.Namespace) -> int:
    inputs = [Input(name=lawgraph.INPUT, path=str(args.corpus_graph), source="lovdata", licence="NLOD-2.0", licence_verified=True,
                    attribution=LOVDATA, as_of=args.law_data_as_of, retrieved_at=args.retrieved_at)]
    build = Build(inputs)
    for step in STEPS:
        step(build, vars(args))
    try:
        folder = build.write(args.out)
    except BuildFailed as error:
        print(str(error), file=sys.stderr)
        return 1
    result = {"build": folder.name, "folder": str(folder), "tables": {name: len(build.rows(name)) for name in sorted(build.tables)}}
    if args.publish:
        result["published"] = publish(args.out, folder)
    print(json.dumps(result, indent=2))
    return 0


def _load(args: argparse.Namespace) -> int:
    print(load(args.build, args.out))
    return 0


def _serve(args: argparse.Namespace) -> int:
    from wsgiref.simple_server import make_server

    from .api import Api

    app = Api(open_readonly(args.database))
    with make_server(args.host, args.port, app) as server:  # for a person at a desk; production runs the same app under a WSGI server
        print(f"build {app.manifest['build_id']} on http://{args.host}:{args.port}/v1/openapi.json", file=sys.stderr)
        server.serve_forever()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ogl_publish", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="make a build from pinned inputs")
    build.add_argument("--corpus-graph", type=Path, required=True, help="the combined law graph (build_corpus_graph.py)")
    build.add_argument("--law-data-as-of", help="when Lovdata last changed the packs, if known")
    build.add_argument("--retrieved-at", help="when the packs were fetched")
    build.add_argument("--out", type=Path, required=True, help="the folder that holds builds")
    build.add_argument("--publish", action="store_true", help="point current.json at the build when it passes")
    build.set_defaults(run=_build)
    loader = commands.add_parser("load", help="make the database file of a build")
    loader.add_argument("build", type=Path)
    loader.add_argument("--out", type=Path, required=True)
    loader.set_defaults(run=_load)
    serve = commands.add_parser("serve", help="answer from a database file on this machine")
    serve.add_argument("database", type=Path)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(run=_serve)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
