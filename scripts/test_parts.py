#!/usr/bin/env python3
"""Which tests a pull request has to run (issue #905). Used by .github/workflows/tests.yml.

    python scripts/test_parts.py [--base COMMIT]

Prints the arguments for pytest, one to a line, and says on standard error what it chose and why. With no --base, or when the change
cannot be read, it prints nothing, and pytest runs the whole suite. A push to main gives no --base: main always runs everything.

**Two parts.** About two thirds of the time of the suite goes to tests that read Lovdata's two pinned packs whole. The packs are the same
in every run, so the answers can only change when the code that reads law changes. A pull request that changed none of ``LAW_SIDE`` leaves
those tests out. All other tests run on every pull request, whatever it changed.

``tests/test_test_parts.py`` holds the line between the parts: every test that names a pack is listed here, and nothing on the law side
imports from the rest of the repository.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# What the tests of the law part read. A folder ends with "/".
LAW_SIDE = ("core/agents/law_graph_agent/", "core/ontology/", "core/connectors/public_services/",
            "pyproject.toml", "scripts/test_packs.sh", "scripts/test_parts.py", ".github/workflows/tests.yml")
LAW_TESTS = "core/agents/law_graph_agent/tests"  # the whole folder
# Tests elsewhere that read a pack whole, each with what it reads besides the law side.
PACK_TESTS: dict[str, tuple[str, ...]] = {
    "tests/test_ontology_groups.py::test_curated_references_resolve_in_the_lovdata_packs": (),
    "tests/test_ontology_ids.py::test_node_ids_match_what_the_law_graph_emits_for_every_law_in_the_pack": (),
    "tests/test_ontology_ids.py::test_the_reading_address_is_lovdatas_document_path_for_every_document_in_both_packs": (),
    "tests/test_ontology_links_asserted.py::test_pack_index_reads_section_ids_from_the_real_law_graph": (),
    # the rule that names a section, in the API and in the page
    "tests/test_portal_reader_words.py::test_no_section_in_lovdatas_two_packs_has_the_paragraph_sign_before_a_name_that_is_not_a_section_number":
        ("core/publish/ogl_publish/api.py", "site/portal/src/core.js"),
    # the quotes on the citizen's workbench and in the appeal rules, and how the build reads a section and an amending act
    "tests/test_citizen_deadlines.py::test_the_quoted_rules_and_coming_wordings_stand_in_the_pinned_pack":
        ("site/portal/src/workbench_citizen.js", "core/publish/drafts/appeal_rules.jsonl", "core/publish/ogl_publish/"),
}


def on(path: str, places: tuple[str, ...]) -> bool:
    return any(path.startswith(p) if p.endswith("/") else path == p for p in places)


def arguments(changed: list[str]) -> list[str]:
    """What pytest is given for these changed files. An empty list means the whole suite."""
    if not changed or any(on(path, LAW_SIDE) for path in changed):
        return []
    left_out = [test for test, also in PACK_TESTS.items() if not any(path in (*also, test.split("::")[0]) for path in changed)]
    return ["tests", *(f"--deselect={test}" for test in left_out)]


def changed_since(base: str, root: Path = ROOT) -> list[str]:
    """The files that differ from ``base``; a renamed file counts under both names."""
    listed = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", base, "HEAD"], cwd=root, capture_output=True, check=True).stdout
    return [name for name in listed.decode("utf-8").split("\0") if name]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="", help="the commit the pull request is compared with")
    args = parser.parse_args(argv)
    changed: list[str] = []
    if args.base:
        try:
            changed = changed_since(args.base)
        except (OSError, subprocess.CalledProcessError):
            print(f"[tests] the change since {args.base} could not be read", file=sys.stderr)
    chosen = arguments(changed)
    if chosen:
        print(f"[tests] {len(changed)} files changed and none of the code that reads law: {LAW_TESTS} and {len(chosen) - 1} tests of the whole packs are left out", file=sys.stderr)
    else:
        print("[tests] the whole suite", file=sys.stderr)
    sys.stdout.write("".join(f"{a}\n" for a in chosen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
