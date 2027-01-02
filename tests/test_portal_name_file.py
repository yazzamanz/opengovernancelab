"""The portal's name and addresses stand in one file (issue #1629): ``ogl_publish/address.json``. No network."""

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import ogl_publish
from ogl_publish.address import EARLIER, NAME, REPOSITORY, SITE

PACKAGE = Path(ogl_publish.__file__).parent
TESTS = Path(__file__).parent
OURS = (NAME, SITE.partition("://")[2], REPOSITORY.partition("github.com/")[2], EARLIER.partition("://")[2])
THEIRS = {"name": "Tvilling & Test", "address": "https://tvilling.example", "repository": "https://git.example/annet/portal"}


def written(path: Path) -> list[str]:
    """The text a Python file itself writes: its strings, without docstrings. Comments are not in the tree."""
    tree = ast.parse(path.read_text("utf-8"))
    docs = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
    return [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs]


def test_no_python_file_of_the_build_writes_the_name_or_an_address_itself():
    found = [(str(path.relative_to(PACKAGE)), own) for path in sorted(PACKAGE.rglob("*.py")) for text in written(path) for own in OURS if own in text]
    assert found == []


BUILD = """
import sys
from pathlib import Path
import ogl_publish
from ogl_publish import countrybrief, ministrybrief, plainpages
from ogl_publish.export import export
from ogl_publish.steps.outdatedreferences import _REPORT
from ogl_publish.store import load
from ogl_publish.tvilling import texts
from test_publish import make_build

tmp = Path(sys.argv[1])
assert Path(ogl_publish.__file__).is_relative_to(tmp)
export(load(make_build(tmp).write(tmp / "builds"), tmp / "served"), tmp / "dist", site_url="https://tvilling.example")
assert countrybrief.OWN == ministrybrief.OWN == "Tvilling & Test"
assert texts.PORTAL == "https://tvilling.example/"
assert _REPORT.fullmatch("https://git.example/annet/portal/issues/1")
(tmp / "dist/front.txt").write_text(plainpages.front_of_twin("<title>x</title>\\n<body>\\n"), "utf-8")
"""


def test_a_build_with_another_file_writes_that_name_and_none_of_ours(tmp_path):
    shutil.copytree(PACKAGE.parent, tmp_path / "copy",  # with the lists of sources the build reads beside the package
                    ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "copy/ogl_publish/address.json").write_text(json.dumps(THEIRS), "utf-8")
    path = os.pathsep.join([str(tmp_path / "copy"), str(TESTS), *sys.path])
    run = subprocess.run([sys.executable, "-c", BUILD, str(tmp_path)], env={**os.environ, "PYTHONPATH": path}, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    files = {str(f.relative_to(tmp_path / "dist")): f.read_text("utf-8", errors="replace") for f in (tmp_path / "dist").rglob("*") if f.is_file()}
    assert [(name, own) for name, text in files.items() for own in OURS if own in text] == []
    assert "<author><name>Tvilling &amp; Test</name></author>" in files["feed/changes.xml"]
    assert "<id>https://tvilling.example/feed/changes.xml</id>" in files["feed/changes.xml"]
    assert "tag:git.example,2026-12-20:annet/portal" in files["feed/changes.xml"]
    assert "Sitemap: https://tvilling.example/sitemap.xml" in files["robots.txt"]
    assert "– Tvilling &amp; Test</title>" in files["404.html"] and "&amp;amp;" not in "".join(files.values())
    assert 'href="https://git.example/annet/portal"' in files["les/om-prosjektet.html"]
    assert "<h1>Tvilling &amp; Test</h1>" in files["front.txt"]
    assert "_redirects" not in files  # it has not moved from another address
