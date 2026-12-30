#!/usr/bin/env bash
# bash scripts/qa/page_side.sh REF : lists the files REF changes against origin/main that are NOT page-side, by main's own scripts/portal_data.py.
# Prints "page-side" when every file is, so REF can publish without changing the data key (LESSONS.md, 28 Dec 2026).
set -euo pipefail
# One argument only: "page_side.sh origin/main REF" checked origin/main against itself and printed page-side for any PR (QA, 30 Dec 2026)
[ $# -eq 1 ] || { echo "usage: page_side.sh REF (one argument)" >&2; exit 2; }
ref=$1
tmp=$(mktemp -d); trap 'rm -rf "${tmp:?}"' EXIT
git show origin/main:scripts/portal_data.py > "$tmp/portal_data.py"
git diff --name-only origin/main..."$ref" | python3 -I -c "
import sys, importlib.util
spec = importlib.util.spec_from_file_location('pd', sys.argv[1]); pd = importlib.util.module_from_spec(spec); spec.loader.exec_module(pd)
bad = [f for f in sys.stdin.read().split() if not pd.page_side(f)]
print('\n'.join(bad) if bad else 'page-side'); sys.exit(1 if bad else 0)" "$tmp/portal_data.py"
