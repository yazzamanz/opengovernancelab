"""The portal page is joined from its parts in site/portal/src (issue #179)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ogl_publish.portal import INCLUDE, join, page

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"


def test_every_part_is_included_once_and_nothing_is_left_unjoined():
    names = INCLUDE.findall((SRC / "page.html").read_text("utf-8"))
    parts = sorted(p.name for p in SRC.iterdir() if p.is_file() and p.name != "page.html")
    assert sorted(names) == parts and len(names) == len(set(names))
    joined = join(SRC)
    assert "<!-- include:" not in joined
    assert joined.lower().startswith("<!doctype html>")
    assert joined.count("<script>") == 1 and joined.count("<style>") == 1


def test_the_page_is_not_committed_as_a_whole():
    """The joined page is made, not kept: two copies would drift apart."""
    ignored = (ROOT / ".gitignore").read_text("utf-8")
    assert "/site/portal/index.html" in ignored


def _site(tmp_path: Path, page_html: str, parts: dict[str, str]) -> Path:
    site = tmp_path / "site"
    (site / "src").mkdir(parents=True)
    (site / "src" / "page.html").write_text(page_html, "utf-8")
    for name, text in parts.items():
        (site / "src" / name).write_text(text, "utf-8")
    return site


def test_a_part_stands_where_its_line_stood(tmp_path: Path):
    site = _site(tmp_path, "<style>\n<!-- include: a.css -->\n</style><script>\n<!-- include: b.js -->\n</script>\n", {"a.css": "p{}\n", "b.js": "x()"})
    assert page(site) == "<style>\np{}\n</style><script>\nx()\n</script>\n"


@pytest.mark.parametrize("page_html, parts, error", [
    ("<!-- include: a.js -->\n<!-- include: a.js -->\n", {"a.js": "1\n"}, "twice"),
    ("<!-- include: a.js -->\n", {"a.js": "1\n", "b.js": "2\n"}, "not included"),
])
def test_a_part_named_twice_or_left_out_stops_the_join(tmp_path: Path, page_html, parts, error):
    with pytest.raises(ValueError, match=error):
        page(_site(tmp_path, page_html, parts))


def test_a_missing_part_stops_the_join(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        page(_site(tmp_path, "<!-- include: gone.js -->\n", {}))


def test_a_site_without_parts_is_served_as_it_stands(tmp_path: Path):
    (tmp_path / "index.html").write_text("<!doctype html><title>t</title>", "utf-8")
    assert page(tmp_path) == "<!doctype html><title>t</title>"


def test_the_export_writes_the_joined_page_and_not_the_parts(tmp_path: Path):
    from ogl_publish.export import export
    from ogl_publish.store import load
    from test_publish import make_build

    database = load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")
    site = _site(tmp_path, "<!doctype html><title>t</title>\n<script>\n<!-- include: v.js -->\n</script>\n", {"v.js": "go()\n"})
    (site / "reader.js").write_text("// reader\n", "utf-8")
    export(database, tmp_path / "dist", site)
    assert (tmp_path / "dist" / "index.html").read_text("utf-8") == "<!doctype html><title>t</title>\n<script>\ngo()\n</script>\n"
    assert (tmp_path / "dist" / "reader.js").is_file() and not (tmp_path / "dist" / "src").exists()


def test_the_command_writes_the_page(tmp_path: Path):
    from ogl_publish.__main__ import main

    assert main(["page", "--site", str(ROOT / "site" / "portal"), "--out", str(tmp_path / "index.html")]) == 0
    assert (tmp_path / "index.html").read_text("utf-8") == join(SRC)
