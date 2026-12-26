"""Where a kommune publishes its own meetings: the file in the repository, the step, and what the kommune's page gets (issue #605). No network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ogl_publish import api
from ogl_publish.steps import kommunesources as step
from ogl_publish.store import load

from test_publish import make_build

LINES = [json.loads(line) for line in step.FILE.read_text("utf-8").splitlines()]
GOOD = {"region_code": "0301", "kind": "meetings", "url": "https://www.oslo.kommune.no/innsyn/", "found_on": "https://www.oslo.kommune.no/politikk/", "read_on": "2026-12-24"}


def test_the_file_holds_addresses_and_nothing_from_the_pages():
    assert [step.fault(line) for line in LINES] == [None] * len(LINES)
    assert len({(line["region_code"], line["kind"]) for line in LINES}) == len(LINES) > 200


@pytest.mark.parametrize(("change", "why"), [
    ({"url": "http://www.oslo.kommune.no/innsyn/"}, "address"), ({"url": "javascript:alert(1)"}, "address"), ({"found_on": None}, "address"),
    ({"url": "https://a:b@oslo.kommune.no/"}, "address"), ({"region_code": "301"}, "kommune or kind"), ({"kind": "people"}, "kommune or kind"),
    ({"read_on": "i dag"}, "day"), ({"title": "Sak om en person"}, "fields"), ({"stopped_by": "noe annet"}, "fields"),
])
def test_a_line_that_is_not_two_public_addresses_and_a_day_is_refused(change, why):
    assert step.fault(GOOD) is None and step.fault({**GOOD, **change}) == why


def test_the_kommune_gets_its_own_link_and_one_without_a_line_gets_none(tmp_path: Path, monkeypatch):
    path = tmp_path / "sources.jsonl"
    path.write_text("".join(json.dumps(line) + "\n" for line in (
        {**GOOD, "url": "https://prod01.elementscloud.no/publikum/1/Dmb"}, {**GOOD, "region_code": "9998"})), "utf-8")
    monkeypatch.setattr(step, "FILE", path)
    build = make_build(tmp_path / "build")
    assert build.notes["kommune_sources"]["lines_for_no_kommune_in_the_build"] == ["9998"]
    found = api.kommuner_of(api.open_readonly(load(build.write(tmp_path / "builds"), tmp_path / "served")))
    (own,) = found["0301"]["own_sources"]
    assert own == {"kind": "meetings", "url": "https://prod01.elementscloud.no/publikum/1/Dmb", "found_on": GOOD["found_on"], "read_on": "2026-12-24",
                   "review_status": "unreviewed", "stopped_by": "system"}
    assert all(whole["own_sources"] == [] for code, whole in found.items() if code != "0301") and len(found) > 1


def test_the_page_shows_the_link_or_says_that_none_was_found_and_asks_for_a_tip():
    page = (Path(__file__).resolve().parents[1] / "site" / "portal" / "src" / "kommune.js").read_text("utf-8")
    part = page.split("function ownSources")[1].split("const notKnown")[0]
    for words in ("Politiske møter og sakspapirer i ", "Et program fant lenken", "notReviewed()", "Det betyr ikke at de mangler", 'input[value="kilde"]'):
        assert words in part, words


def test_the_ordinary_page_for_visiting_ais_has_the_link(tmp_path: Path):
    from ogl_publish.export import export

    root = Path(__file__).resolve().parents[1]
    export(load(make_build(tmp_path / "build").write(tmp_path / "builds"), tmp_path / "served"), tmp_path / "dist", root / "site" / "portal")
    line = next(line for line in LINES if line["region_code"] == "0301")
    assert f'<a href="{line["url"]}" target="_blank" rel="noopener">Politiske møter og sakspapirer i Oslo</a>' in (tmp_path / "dist" / "les" / "kommune" / "0301.html").read_text("utf-8")
    found = {line["region_code"] for line in LINES}
    pages = {page.stem: "Vi har ikke funnet hvor" in page.read_text("utf-8") for page in (tmp_path / "dist" / "les" / "kommune").glob("*.html")}
    assert pages == {code: code not in found for code in pages} and len(pages) > 1
