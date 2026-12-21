"""Every package folder named in pyproject.toml is installed by `pip install -e .`, as the Netlify build runs it. No network."""

from __future__ import annotations

import fnmatch
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
FIND = CONFIG["tool"]["setuptools"]["packages"]["find"]


def packages_in(folder: str) -> list[str]:
    return sorted(p.name for p in (ROOT / folder).iterdir() if (p / "__init__.py").is_file())


def test_every_package_in_a_where_folder_is_included():
    left_out = [name for folder in FIND["where"] for name in packages_in(folder)
                if not any(fnmatch.fnmatch(name, pattern) for pattern in FIND["include"])]
    assert left_out == []


def test_every_where_folder_holds_a_package_and_is_on_the_tests_path():
    assert [folder for folder in FIND["where"] if not packages_in(folder)] == []
    assert sorted(FIND["where"]) == sorted(CONFIG["tool"]["pytest"]["ini_options"]["pythonpath"])
