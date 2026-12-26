"""The counter of page views (issue #839): what is counted, what is never kept, and what is shown. Run in Node with a stand-in for the store."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.privacy import SMALLEST_CELL

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
PAGE, ROUTER = (SRC / "teller.js").read_text("utf-8"), (SRC / "share.js").read_text("utf-8")
LIB, FUNCTION = ((ROOT / "netlify" / part / "teller.mjs").read_text("utf-8") for part in ("lib", "functions"))
STATEMENT = (SRC / "privacy.js").read_text("utf-8")
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None and not os.environ.get("CI"), reason="node is needed to run the function")


def run(tmp_path: Path, *cases: dict) -> list:
    wanted = tmp_path / "cases.json"
    wanted.write_text(json.dumps(cases), "utf-8")
    done = subprocess.run([NODE, str(ROOT / "tests" / "teller_run.mjs"), str(wanted)], capture_output=True, text=True, check=True)
    return [json.loads(line) for line in done.stdout.splitlines()]


def test_a_view_is_counted_by_kind_and_kommune_apart_from_each_other(tmp_path):
    [r] = run(tmp_path, {"requests": [{"body": {"page": "kommune", "kommune": "4601"}}, {"body": {"page": "kommune", "kommune": "0301"}}, {"body": {"page": "search"}}]})
    assert [a["status"] for a in r["answers"]] == [204] * 3
    assert r["kept"] == {"uke/2026-W53": {"kommune": 2, "search": 1}, "maaned/2026-12": {"4601": 1, "0301": 1}}


@pytest.mark.parametrize("request_", [
    {"body": {"page": "search", "words": "barnevern"}}, {"body": {"page": "search/barnevern"}}, {"body": {"page": "kommune", "kommune": "Oslo"}},
    {"body": {"page": "kommune", "kommune": 4601}}, {"body": {"page": "__proto__"}}, {"body": ["kommune"]}, {"raw": "{"}, {"raw": json.dumps({"page": "front"}) + " " * 300},
    {"body": {"page": "front"}, "country": "US"}, {"body": {"page": "front"}, "country": None}, {"body": {"page": "front"}, "agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
    {"body": {"page": "front"}, "agent": "Mozilla/5.0 HeadlessChrome/140"}, {"body": {"page": "front"}, "agent": ""},
])
def test_what_is_not_a_plain_view_by_a_person_in_norway_is_not_counted(tmp_path, request_):
    [r] = run(tmp_path, {"requests": [{"ip": "192.0.2.7", "names": ["gw.oslo.kommune.no"], **request_}]})
    assert r["answers"][0]["status"] == 204 and r["kept"] == {} and r["asked"] == []   # and its address is not looked up


def test_only_the_portals_own_page_may_send(tmp_path):
    [r] = run(tmp_path, {"requests": [{"body": {"page": "front"}, "fetchSite": "cross-site"}, {"body": {"page": "front"}, "fetchSite": None}]})
    assert [a["status"] for a in r["answers"]] == [403, 403] and r["kept"] == {}


def test_a_kommunes_own_network_is_counted_by_its_domain_and_nothing_else_is_kept(tmp_path):
    names = [["gw1.oslo.kommune.no"], ["ULVIK.HERAD.NO."], ["host-192-0-2-7.customer.example.net"], ["oslo.kommune.no.evil.example"], ["kommune.no"], None]
    [r] = run(tmp_path, {"requests": [{"body": {"page": "kommune", "kommune": "4601"}, "ip": "192.0.2.7", "names": n} for n in names]})
    assert r["kept"]["nettverk/2026-12"] == {"oslo.kommune.no": 1, "ulvik.herad.no": 1}
    assert r["kept"]["maaned/2026-12"] == {"4601": 6} and len(r["asked"]) == 6
    assert "192.0.2.7" not in json.dumps(r["kept"]) and "gw1" not in json.dumps(r["kept"])


def test_views_at_the_same_time_are_all_counted(tmp_path):
    [r] = run(tmp_path, {"together": True, "requests": [{"body": {"page": "front"}}] * 4})
    assert r["kept"] == {"uke/2026-W53": {"front": 4}}


def test_only_finished_periods_and_counts_of_ten_or_more_are_shown_and_never_the_networks(tmp_path):
    kept = {"uke/2026-W52": {"front": 40, "kommune": 10, "lab": 9}, "uke/2026-W53": {"front": 99}, "maaned/2026-11": {"0301": 12, "4601": 3}, "maaned/2026-12": {"0301": 50},
            "nettverk/2026-11": {"oslo.kommune.no": 30}}
    [r] = run(tmp_path, {"kept": kept, "requests": [{"method": "GET", "fetchSite": None}, {"method": "DELETE"}]})
    assert r["answers"][0] == {"status": 200, "body": {"smallest_views": 10, "weeks": [{"period": "2026-W52", "views": {"front": 40, "kommune": 10}}], "months": [{"period": "2026-11", "views": {"0301": 12}}]}}
    assert "lab" not in json.dumps(r["answers"]) and r["answers"][1]["status"] == 405 and r["kept"] == kept
    assert int(re.search(r"SMALLEST_CELL = (\d+)", LIB).group(1)) == SMALLEST_CELL


def test_weeks_and_days_are_norways(tmp_path):
    weeks, days = run(tmp_path, {"days": ["2026-12-27", "2026-12-28", "2027-01-03", "2027-01-04", "2024-12-30"]}, {"at": ["2026-12-31T23:30:00Z", "2026-07-31T22:30:00Z"]})
    assert weeks == ["2026-W52", "2026-W53", "2026-W53", "2027-W01", "2025-W01"] and days == ["2027-01-01", "2026-08-01"]


def test_the_list_of_pages_is_the_routers_and_every_page_has_its_words(tmp_path):
    [pages] = run(tmp_path, {"pages": True})
    known = set(re.findall(r'name === "([a-z-]+)"', ROUTER[ROUTER.index("function route()"):])) - {"feedback", "for"} | {"front"}
    roles = set(re.findall(r'^  ([a-z]+): \{ letter:', (SRC / "front.js").read_text("utf-8"), re.M))
    benches = set(re.findall(r'if \(code === "([a-z]+)"\)', (SRC / "workbench.js").read_text("utf-8")))
    assert roles and benches and len(pages) == len(set(pages))
    assert set(pages) == known | {"for/" + r for r in roles} | {"arbeidsbenk/" + b for b in benches}
    words = PAGE[PAGE.index("const PAGE_WORDS = {"):PAGE.index("const pageWords")]
    assert {a or b for a, b in re.findall(r'(?:"([a-z/-]+)"|\b([a-z]+)): "', words)} == known | {"arbeidsbenk/" + b for b in benches}
    assert set(re.findall(r'"([a-z]+)"', re.search(r"arbeidsbenk: \[(.*?)\]", PAGE).group(1))) == benches


def test_the_page_says_no_more_than_the_statement_tells():
    body = re.search(r"JSON\.stringify\(view\)", PAGE) and re.search(r"return \{ page: part, \.\.\.\(kommune \? \{ kommune \} : \{\}\) \};", PAGE)
    assert body and PAGE.count("fetch(") == 2 and PAGE.count('fetch("/api/teller"') == 2
    for sign in ("navigator.webdriver", "navigator.doNotTrack", "navigator.globalPrivacyControl", "keep.get(NO_COUNT)", "location.hostname !== LIVE_SITE", "event.isTrusted"):
        assert sign in PAGE, sign
    assert not re.search(r"mineKommune|referrer|userAgent|screen\.|\blanguage\b", PAGE)   # what the reader has chosen, or what they use, is not read
    for told in ("bruker vi IP-adressen din til ett oppslag", "IP-adressen og resten av navnet lagrer vi ikke", "få personer", "Vi teller hvilke sider som åpnes", "sayNoToCounting()", "berettiget interesse"):
        assert told in STATEMENT, told
    assert "ikke noe verktøy som måler" not in STATEMENT and "ingen verktøy fra andre" not in STATEMENT
    # Netlify's own speed measurement is told of when its script is in the page, whatever the owner has chosen that day.
    assert 'document.getElementById("netlify-rum-container") ? part("Når Netlify måler farten"' in STATEMENT


def test_the_function_keeps_no_address_and_writes_no_log():
    assert "console." not in LIB + FUNCTION and 'region: "eu-central-1"' in FUNCTION and "fetch(" not in LIB + FUNCTION
