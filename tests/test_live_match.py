"""scripts/live_match.py: the live site held against what its commit gives. No network."""

from __future__ import annotations

import importlib.util
import json
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("live_match", ROOT / "scripts" / "live_match.py")
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)

PAGE = b'<a href="../les/lover.html">Lover</a> <a href="/les/index.html#x">Alt</a> <a href="https://lovdata.no/a.html">L</a>\n<script>\nrun();\n</script>\n'
NETLIFY = b"<a href='/les/lover'>Lover</a> <a href='/les/#x'>Alt</a> <a href=\"https://lovdata.no/a.html\">L</a>\n<script>\nrun();\n</script>\n"
TAG = b'<script async id="netlify-rum-container" src="/.netlify/scripts/rum" data-netlify-rum-site-id="6645-a" data-netlify-cwv-token="e.J_9-x"></script>'


def test_what_netlify_itself_changes_is_no_alert():
    assert live.differs("tvilling/index.html", PAGE, PAGE) is None
    assert live.differs("tvilling/index.html", PAGE, NETLIFY + TAG) is None


@pytest.mark.parametrize("changed", [
    NETLIFY.replace(b"run();", b"run();steal();"),
    NETLIFY + b'<script src="https://evil.example/x.js"></script>',
    NETLIFY + TAG + TAG,                                                                  # a second tag is not Netlify's
    NETLIFY + TAG.replace(b"/.netlify/scripts/rum", b"https://evil.example/rum"),
    NETLIFY + TAG.replace(b"></script>", b">steal()</script>"),
    NETLIFY.replace(b"/les/lover'", b"/les/andre'"),
    NETLIFY.replace(b"https://lovdata.no", b"https://1ovdata.no"),
    NETLIFY.replace(b"'/les/lover'", b"'//evil.example/les/lover'"),
    NETLIFY.replace(b"Lover<", b"Lov<"),
])
def test_anything_else_is(changed):
    assert "is not what was published" in live.differs("tvilling/index.html", PAGE, changed)


def test_a_script_file_is_compared_as_it_stands():
    assert live.differs("reader.js", b"a", b"a") is None and live.differs("reader.js", b"a", b"a" + TAG)


def test_a_file_that_is_gone_is_an_alert_and_one_that_does_not_answer_is_not_a_pass():
    def read(address):
        if address.endswith("/gone.js"):
            raise urllib.error.HTTPError(address, 404, "", None, None)
        if address.endswith("/slow.js"):
            raise TimeoutError("slow")
        assert address == "https://site.example/"                                         # index.html is asked for as the folder
        return b"x"
    assert live.compare({"index.html": b"x", "gone.js": b"x", "slow.js": b"x"}, "https://site.example", read) == (["gone.js is gone from the site"], ["slow.js: slow"])


@pytest.mark.parametrize(("status", "pulls", "words"), [
    ("ahead", [{"merged_at": "2027-01-01", "base": {"ref": "main"}}], None),
    ("identical", [{"merged_at": "2027-01-01", "base": {"ref": "main"}}], None),
    ("diverged", [], "not on main"),
    ("ahead", [], "merged pull request"),
    ("ahead", [{"merged_at": None, "base": {"ref": "main"}}], "merged pull request"),
])
def test_the_commit_must_have_come_in_through_a_pull_request(status, pulls, words):
    said = live.commit_alerts("a" * 40, lambda path: {"status": status} if "/compare/" in path else pulls)
    assert (said == []) if words is None else (words in said[0])


def test_the_domain_must_lead_to_netlify():
    def answer(*found):
        return lambda _address: json.dumps({"Answer": [{"type": 1, "data": one} for one in found]}).encode()
    assert live.address_alerts(live.SITE, answer("75.2.60.5")) == []
    assert live.address_alerts(live.SITE, answer("75.2.60.5", "192.0.2.1")) and live.address_alerts(live.SITE, answer())


def test_the_pages_can_be_made_again_from_a_commit(tmp_path):
    pages = live.made_from("HEAD", tmp_path)
    assert {"index.html", "tvilling/index.html", "tvilling/en.html", "velkommen/index.html", "reader.js", "demo/byggesak/index.html"} <= set(pages)
    assert any(name.startswith("parts/") for name in pages) and any(name.startswith("tvilling/parts/") for name in pages)
