"""The portal's own address: the first one forwards to it, and only from a build made for the new one."""

import re
from pathlib import Path

import pytest

from ogl_publish.address import EARLIER, SITE, redirects
from ogl_publish.export import export
from ogl_publish.store import load
from test_publish import make_build


@pytest.fixture()
def database(tmp_path: Path) -> Path:
    return load(make_build(tmp_path).write(tmp_path / "builds"), tmp_path / "served")


def test_the_earlier_address_forwards_every_page_and_previews_are_left_alone(database, tmp_path):
    export(database, tmp_path / "dist", site_url=SITE)
    rules = [line.split() for line in (tmp_path / "dist/_redirects").read_text("utf-8").splitlines()]
    assert [f"{EARLIER}/", f"{SITE}/", "301!"] in rules and [f"{EARLIER}/*", f"{SITE}/:splat", "301!"] in rules
    assert {re.match(r"https?://([^/]+)", rule[0])[1] for rule in rules} == {EARLIER.removeprefix("https://")}


def first_match(url: str) -> tuple[str, str]:
    """What the first rule that matches ``url`` does, as Netlify reads the file: ``(target, status)``."""
    for source, target, status in (line.split() for line in redirects(SITE).splitlines()):
        if found := re.fullmatch(re.escape(source).replace(r"\*", "(.*)"), url):
            return target.replace(":splat", found[1] if found.groups() else ""), status
    raise AssertionError(f"no rule for {url}")


@pytest.mark.parametrize("path", ["/api/feedback", "/api/varsel"])
def test_the_function_answers_at_the_earlier_address_too(path):
    """A «Si fra» post to the old address keeps its method, its body and its origin: it is not forwarded (issue #735)."""
    for scheme in ("https", "http"):
        assert first_match(f"{scheme}://{EARLIER.removeprefix('https://')}{path}") == (path, "200!")
    assert first_match(f"{EARLIER}/kommune/4032") == (f"{SITE}/kommune/4032", "301!")


@pytest.mark.parametrize("site_url", [None, EARLIER, "https://example.no"])
def test_no_page_forwards_before_the_build_is_made_for_the_new_address(database, tmp_path, site_url):
    export(database, tmp_path / "dist", site_url=site_url)
    assert not (tmp_path / "dist/_redirects").exists() and redirects(site_url) is None


def test_the_map_and_the_links_move_and_the_id_of_the_feed_stays(database, tmp_path):
    export(database, tmp_path / "dist", site_url=SITE)
    feed = (tmp_path / "dist/feed/changes.xml").read_text("utf-8")
    assert f"<id>{EARLIER}/feed/changes.xml</id>" in feed
    assert f'href="{SITE}/feed/changes.xml"' in feed and feed.count(EARLIER) == 1
    assert EARLIER not in (tmp_path / "dist/sitemap.xml").read_text("utf-8")
    assert f"Sitemap: {SITE}/sitemap.xml" in (tmp_path / "dist/robots.txt").read_text("utf-8")
