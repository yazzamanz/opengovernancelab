"""Every package folder named in pyproject.toml is installed by `pip install -e .`, as the Netlify build runs it. No network."""

from __future__ import annotations

import fnmatch
import re
import tomllib
from importlib.metadata import PackageNotFoundError, requires
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
FIND = CONFIG["tool"]["setuptools"]["packages"]["find"]


def packages_in(folder: str) -> list[str]:
    return sorted(p.name for p in (ROOT / folder).iterdir() if (p / "__init__.py").is_file())


def bare(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def test_every_package_the_build_and_the_tests_install_has_one_exact_version():
    """Also those the named ones bring with them: otherwise a new version of one of them would be run by the next build, read by nobody."""
    from packaging.requirements import Requirement

    project = CONFIG["project"]
    for extra in ("conformance", "dev"):
        named = [Requirement(line) for line in project["dependencies"] + project["optional-dependencies"][extra]]
        assert [str(one) for one in named if [s.operator for s in one.specifier] != ["=="]] == []
        pinned, todo, unnamed = {bare(one.name) for one in named}, [(one.name, one.extras) for one in named], set()
        while todo:
            name, extras = todo.pop()
            try:
                wanted = [Requirement(line) for line in requires(name) or []]
            except PackageNotFoundError:   # of an extra that is not installed here
                continue
            unnamed |= {bare(one.name) for one in wanted if (not one.marker or any(one.marker.evaluate({"extra": e}) for e in ("", *extras)))} - pinned
        assert unnamed == set(), extra
    assert all("==" in line for line in CONFIG["build-system"]["requires"])


def test_every_package_in_a_where_folder_is_included():
    left_out = [name for folder in FIND["where"] for name in packages_in(folder)
                if not any(fnmatch.fnmatch(name, pattern) for pattern in FIND["include"])]
    assert left_out == []


def test_every_where_folder_holds_a_package_and_is_on_the_tests_path():
    assert [folder for folder in FIND["where"] if not packages_in(folder)] == []
    assert sorted(FIND["where"]) == sorted(CONFIG["tool"]["pytest"]["ini_options"]["pythonpath"])


def test_only_the_whole_suite_has_the_name_main_waits_for():
    """A merge to main needs a check named pytest. A second, shorter job with that name would let a merge through while the suite runs."""
    import yaml

    jobs = [(path.name, key) for path in sorted((ROOT / ".github/workflows").glob("*.yml"))
            for key, job in yaml.safe_load(path.read_text("utf-8"))["jobs"].items() if "pytest" in (key, job.get("name"))]
    assert jobs == [("tests.yml", "pytest")]
