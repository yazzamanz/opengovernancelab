"""python3 -m pytest test_read.py : a robots.txt that begins with a byte order mark must close the site (issue #635, 25 December 2026)."""
import urllib.robotparser
from pathlib import Path

import pytest


def rules(text):
    held = {}
    with pytest.raises(SystemExit):   # read.py stops here when it is not run as a program
        exec(compile((Path(__file__).parent / "read.py").read_text("utf-8"), "read.py", "exec"), held | {"__name__": "read"}, held)
    parser = urllib.robotparser.RobotFileParser()
    parser.parse(held["rules"](text))
    return parser


@pytest.mark.parametrize("mark", ["", "\ufeff"])
def test_a_site_that_closes_itself_is_closed_with_and_without_the_mark(mark):
    assert not rules(mark + "User-agent: *\nDisallow: /").can_fetch("*", "https://example.org/a")
    assert rules(mark + "User-agent: *\nDisallow: /b").can_fetch("*", "https://example.org/a")
